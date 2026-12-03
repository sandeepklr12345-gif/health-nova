const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function element() {
  return {
    hidden: false, disabled: false, open: false, checked: false, textContent: '',
    children: [], handlers: {},
    addEventListener(name, handler) { this.handlers[name] = handler; },
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
  };
}

function finder(geolocation, request) {
  const elements = new Map();
  const get = (id) => {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  };
  get('#nearby-care').querySelector = get;
  const context = vm.createContext({
    navigator: {geolocation}, URL,
    document: {createElement: element, createTextNode: (text) => ({textContent: text})},
    window: {location: {replace() { throw new Error('Unexpected redirect'); }}},
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'nearby.js'), 'utf8'), context);
  const api = context.nearbyFinder({querySelector: get}, request);
  api.reset('orthopedics');
  return {api, get, click: () => get('#find-nearby').handlers.click()};
}

test('location missing and permission denied open Maps fallback', async () => {
  for (const geo of [undefined, {getCurrentPosition(ok, fail) { fail(new Error('denied')); }}]) {
    const ui = finder(geo, () => assert.fail('Must not request nearby care'));
    await ui.click();
    assert.equal(ui.get('#result-maps').open, true);
    assert.equal(ui.get('#find-nearby').disabled, false);
  }
});

const location = {getCurrentPosition(ok) { ok({coords: {latitude: 0, longitude: 0}}); }};

test('provider failure opens Maps and restores search button', async () => {
  const ui = finder(location, async () => { throw Object.assign(new Error('Unavailable'), {status: 503}); });
  await ui.click();
  assert.equal(ui.get('#result-maps').open, true);
  assert.equal(ui.get('#find-nearby').disabled, false);
});

test('directions preserve selected coordinates instead of ambiguous hospital name', async () => {
  const ui = finder(location, async () => ({directory: 'bengaluru', facilities: [{
    name: 'Same name', address: 'Ambiguous address', kind: 'Orthopedics',
    latitude: 0.01, longitude: 0.02, distance_km: 1.2,
  }]}));
  await ui.click();
  const link = ui.get('#nearby-results').children[0].children.find((child) => child.href);
  assert.equal(new URL(link.href).searchParams.get('destination'), '0.01,0.02');
});

test('stale nearby reply cannot populate a changed care result', async () => {
  let finish;
  const ui = finder(location, () => new Promise((resolve) => { finish = resolve; }));
  const pending = ui.click();
  await Promise.resolve();
  ui.api.reset('emergency');
  finish({directory: 'local_only', facilities: []});
  await pending;
  assert.equal(ui.get('#nearby-notice').textContent, '');
  assert.equal(ui.get('#find-nearby').disabled, false);
});

test('API request timeout aborts fetch and clears timer', async () => {
  let abort;
  let cleared = false;
  const context = vm.createContext({
    document: {querySelector() { return null; }}, AbortController,
    setTimeout(callback) { abort = callback; return 1; },
    clearTimeout() { cleared = true; },
    fetch(url, options) {
      return new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new Error('aborted'))));
    },
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8'), context);
  const pending = context.request('/chat', {message: 'fixture'});
  abort();
  await assert.rejects(pending, /aborted/);
  assert.equal(cleared, true);
});

test('medicine information is rendered as text and cleared on emergency result', () => {
  const nodes = new Map();
  const context = vm.createContext({document: {
    querySelector(id) {
      if (['#notice', '#account-form', '#intake-form'].includes(id)) return null;
      if (!nodes.has(id)) nodes.set(id, element());
      return nodes.get(id);
    },
    createElement: element,
  }});
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8'), context);
  context.showMedicineInformation({
    medicine_note: 'Ask a pharmacist', recommendation_source: 'groq',
    medicine_information: [{title: '<script>untrusted</script>', information: 'Information',
      caution: 'Caution', source_url: 'https://www.nhs.uk/'}],
  });
  assert.equal(nodes.get('#medicine-information').hidden, false);
  assert.equal(nodes.get('#medicine-cards').children[0].children[0].textContent, '<script>untrusted</script>');
  assert.match(nodes.get('#recommendation-source').textContent, /Groq/);
  context.showMedicineInformation({status: 'urgent'});
  assert.equal(nodes.get('#medicine-information').hidden, true);
  assert.equal(nodes.get('#medicine-cards').children.length, 0);
  assert.equal(nodes.get('#recommendation-source').hidden, true);
});

test('care discovery adds optional clinics without overriding urgent or specialist routes', () => {
  const context = vm.createContext({document: {querySelector() { return null; }}});
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8'), context);
  const optional = context.careDiscovery({status: 'self_care'});
  assert.equal(optional.kind, 'hospital');
  assert.equal(optional.query, 'medical clinic');
  assert.equal(optional.optional, true);
  const urgent = context.careDiscovery({status: 'urgent', care_kind: 'emergency'});
  assert.equal(urgent.kind, 'emergency');
  assert.equal(urgent.query, 'hospital emergency department');
  assert.equal(urgent.optional, false);
  const specialist = context.careDiscovery({status: 'seek_care', care_kind: 'orthopedics', maps_query: 'orthopedic clinic'});
  assert.equal(specialist.kind, 'orthopedics');
  assert.equal(specialist.query, 'orthopedic clinic');
  assert.equal(context.careDiscovery({status: 'needs_clarification'}).kind, undefined);
});
