const notice = document.querySelector("#notice");

async function request(path, data) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  const options = data === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  };
  try {
    const response = await fetch(path, {...options, signal: controller.signal});
    if (response.status === 204) return null;
    const payload = await response.json();
    if (!response.ok) {
      const message = typeof payload.detail === "string"
        ? payload.detail : "Check the form fields and try again.";
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return payload;
  } finally {
    clearTimeout(timeout);
  }
}

function reportError(error) {
  notice.textContent = error.status ? error.message : "Could not reach Health Nova. Try again.";
}

function showMedicineInformation(reply) {
  const section = document.querySelector("#medicine-information");
  section.hidden = !reply.medicine_note;
  document.querySelector("#medicine-note").textContent = reply.medicine_note || "";
  const cards = (reply.medicine_information || []).map((medicine) => {
    const item = document.createElement("li");
    const title = document.createElement("strong");
    title.textContent = medicine.title;
    const description = document.createElement("p");
    description.textContent = medicine.information;
    const caution = document.createElement("p");
    caution.textContent = medicine.caution;
    const source = document.createElement("a");
    source.href = medicine.source_url;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    source.textContent = "Read the medicine guidance";
    item.append(title, description, caution, source);
    return item;
  });
  document.querySelector("#medicine-cards").replaceChildren(...cards);
  const source = document.querySelector("#recommendation-source");
  source.hidden = !reply.recommendation_source;
  source.textContent = reply.recommendation_source === "groq"
    ? "Groq assisted the ordering of source-backed options. Suitability checks are applied locally."
    : reply.recommendation_source === "local"
      ? "Showing source-backed local options. AI ordering was not used for this response." : "";
}

function careDiscovery(reply) {
  const optional = reply.status === "self_care" || reply.status === "summary";
  return {
    kind: reply.care_kind || (optional ? "hospital" : undefined),
    query: reply.status === "urgent" ? "hospital emergency department"
      : reply.maps_query || (optional ? "medical clinic" : ""),
    label: reply.status === "urgent" ? "Emergency departments"
      : reply.care_label || "Nearby clinics",
    optional: optional && !reply.care_kind,
  };
}

const account = document.querySelector("#account-form");
account?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = account.querySelector("button");
  button.disabled = true;
  notice.textContent = "Please wait.";
  try {
    const mode = account.dataset.mode;
    await request("/" + mode, Object.fromEntries(new FormData(account)));
    window.location.assign(mode === "signup" ? "/login.html" : "/chatbot.html");
  } catch (error) {
    reportError(error);
  } finally {
    button.disabled = false;
  }
});

const intake = document.querySelector("#intake-form");
if (intake) {
  const fields = intake.querySelector("fieldset");
  const logout = document.querySelector("#logout");
  const guestLogin = document.querySelector("#guest-login");
  const result = document.querySelector("#result");
  const button = intake.querySelector("button");
  const recommendations = document.querySelector("#result-recommendations");
  const maps = document.querySelector("#result-maps");
  const mapsLocality = document.querySelector("#maps-locality");
  const mapsLink = document.querySelector("#maps-link");
  const nearby = nearbyFinder(result, request);
  const followUp = document.querySelector("#follow-up");
  const followUpQuestion = document.querySelector("#follow-up-question");
  const followUpAnswer = document.querySelector("#follow-up-answer");
  const resultReason = document.querySelector("#result-reason");
  const resultTitles = {
    urgent: "Get emergency help",
    seek_care: "Find care",
    self_care: "Home care options",
    summary: "Your symptom summary",
    needs_clarification: "One more question",
  };
  let mapsQuery = "";
  let currentQuestion;
  let answers = {};
  let intakeRevision = 0;

  function showFollowUp(question) {
    currentQuestion = question;
    followUp.hidden = !question;
    followUpQuestion.textContent = question?.prompt || "";
    followUpAnswer.value = "";
    followUpAnswer.disabled = !question;
    followUpAnswer.required = Boolean(question);
    button.textContent = question ? "Submit answer" : "See care options";
  }

  function updateMapsLink() {
    if (!mapsQuery) {
      mapsLink.removeAttribute("href");
      return;
    }
    const locality = mapsLocality.value.trim();
    const url = new URL("https://www.google.com/maps/search/");
    url.searchParams.set("api", "1");
    url.searchParams.set("query", locality ? mapsQuery + " in " + locality : mapsQuery + " near me");
    mapsLink.href = url.href;
  }

  mapsLocality.addEventListener("input", updateMapsLink);
  fields.disabled = false;
  request("/session").then((session) => {
    logout.hidden = false;
    guestLogin.hidden = true;
    nearby.setRoadEtaAvailable(session.road_eta_available === true);
  }).catch(() => {});

  intake.addEventListener("input", (event) => {
    if (event.target !== followUpAnswer) {
      intakeRevision += 1;
      answers = {};
      showFollowUp(null);
      result.hidden = true;
      nearby.reset();
    }
  });

  intake.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submittedRevision = intakeRevision;
    result.hidden = true;
    nearby.reset();
    maps.open = false;
    notice.textContent = "Preparing your summary.";
    button.disabled = true;
    try {
      const inputs = new FormData(intake);
      const data = Object.fromEntries(inputs);
      data.warning_sign = inputs.has("warning_sign");
      if (currentQuestion) answers[currentQuestion.id] = followUpAnswer.value;
      data.answers = answers;
      const reply = await request("/chat", data);
      if (submittedRevision !== intakeRevision) return;
      const urgent = reply.status === "urgent";
      result.classList.toggle("urgent", urgent);
      document.querySelector("#emergency-map").hidden = !urgent;
      const discovery = careDiscovery(reply);
      nearby.reset(discovery.kind);
      document.querySelector("#location-panel").hidden = !discovery.kind && !discovery.query;
      document.querySelector("#optional-care-note").hidden = !discovery.optional;
      document.querySelector("#result-title").textContent = resultTitles[reply.status];
      document.querySelector("#result-reply").textContent = reply.reply;
      resultReason.textContent = reply.reason ? "Why this next step: " + reply.reason : "";
      resultReason.hidden = !reply.reason;
      showFollowUp(reply.follow_up);
      const cards = (reply.recommendations || []).map((text) => {
        const item = document.createElement("li");
        item.textContent = text;
        return item;
      });
      recommendations.replaceChildren(...cards);
      recommendations.hidden = cards.length === 0;
      showMedicineInformation(reply);
      document.querySelector("#home-information").hidden = cards.length === 0;
      document.querySelector("#recommendation-grid").hidden = cards.length === 0 && !reply.medicine_note;
      mapsQuery = discovery.query;
      maps.hidden = !mapsQuery;
      mapsLink.textContent = discovery.label + " on Google Maps";
      updateMapsLink();
      document.querySelector("#result-limitation").textContent = reply.limitation;
      const summary = document.querySelector("#result-summary");
      summary.textContent = reply.summary || "";
      summary.hidden = !reply.summary;
      const source = document.querySelector("#result-source");
      source.hidden = !reply.source_url;
      if (reply.source_url) source.href = reply.source_url;
      result.hidden = false;
      if (reply.follow_up) followUpAnswer.focus();
      notice.textContent = "";
    } catch (error) {
      if (submittedRevision === intakeRevision) reportError(error);
    } finally {
      button.disabled = false;
    }
  });

  logout.addEventListener("click", async () => {
    logout.disabled = true;
    try {
      await request("/logout", {});
      window.location.replace("/");
    } catch (error) {
      reportError(error);
      logout.disabled = false;
    }
  });
}
