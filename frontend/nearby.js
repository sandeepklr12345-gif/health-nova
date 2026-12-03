function nearbyFinder(root, request) {
  const section = root.querySelector("#nearby-care");
  const findButton = section.querySelector("#find-nearby");
  const notice = section.querySelector("#nearby-notice");
  const list = section.querySelector("#nearby-results");
  const attribution = section.querySelector("#nearby-attribution");
  const widerSearch = root.querySelector("#result-maps");
  const labels = {
    emergency: "Find emergency departments near me",
    orthopedics: "Find orthopedics near me",
    orthopedics_hospital: "Find orthopedic hospitals near me",
    hospital: "Find hospitals near me",
  };
  let kind;
  let revision = 0;

  function reset(nextKind) {
    revision += 1;
    kind = Object.hasOwn(labels, nextKind) ? nextKind : undefined;
    section.hidden = !kind;
    findButton.textContent = kind ? labels[kind] : "";
    findButton.disabled = false;
    notice.textContent = "";
    list.replaceChildren();
    attribution.hidden = true;
  }

  function showFacilities(data) {
    if (!data.facilities.length) {
      notice.textContent = data.directory === "local_only"
        ? "The built-in directory has no nearby match. Try Google Maps below or log in to search the online directory."
        : "No matching facilities were found in the nearby map data. Try the wider Google Maps search below.";
      widerSearch.open = true;
      attribution.hidden = false;
      return;
    }
    const entries = data.facilities.map((facility) => {
      const entry = document.createElement("li");
      const name = document.createElement("strong");
      const details = document.createElement("p");
      const link = document.createElement("a");
      const url = new URL("https://www.google.com/maps/dir/");
      url.searchParams.set("api", "1");
      url.searchParams.set("destination", facility.address
        ? facility.name + ", " + facility.address
        : facility.latitude + "," + facility.longitude);
      name.textContent = facility.name;
      details.textContent = facility.kind + " � " + facility.distance_km.toFixed(2) + " km straight line";
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Directions to " + facility.name;
      entry.append(name, details, link);
      if (facility.info_url) {
        const info = document.createElement("p");
        const source = document.createElement("a");
        source.href = facility.info_url;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        source.textContent = "Hospital information";
        info.append(source);
        entry.append(info);
      }
      return entry;
    });
    list.replaceChildren(...entries);
    notice.textContent = data.directory === "bengaluru"
      ? "Selected Bengaluru listings, sorted by distance. Check with the hospital about availability."
      : "Sorted by distance. Availability and services may change.";
    attribution.hidden = false;
  }

  findButton.addEventListener("click", async () => {
    if (!kind) return;
    if (!navigator.geolocation) {
      notice.textContent = "Location is unavailable in this browser. Try the wider Google Maps search below.";
      return;
    }

    const current = ++revision;
    const requestedKind = kind;
    findButton.disabled = true;
    list.replaceChildren();
    attribution.hidden = true;
    notice.textContent = "Getting your location.";
    let position;
    try {
      position = await new Promise((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(resolve, reject, {timeout: 8000, maximumAge: 60000});
      });
    } catch {
      if (current === revision) {
        notice.textContent = "Location was unavailable or blocked. Try the wider Google Maps search below.";
        findButton.disabled = false;
      }
      return;
    }

    if (current !== revision) return;
    notice.textContent = "Searching nearby.";
    try {
      const {latitude, longitude} = position.coords;
      const data = await request("/care/nearby", {latitude, longitude, kind: requestedKind});
      if (current === revision) showFacilities(data);
    } catch (error) {
      if (current === revision) {
        if (error.status === 401) window.location.replace("/login.html");
        else {
          notice.textContent = error.status === 503
            ? error.message + " Try the Google Maps search below."
            : "Could not load nearby listings. Try the Google Maps search below.";
          widerSearch.open = true;
        }
      }
    } finally {
      if (current === revision) findButton.disabled = false;
    }
  });

  return {reset};
}
