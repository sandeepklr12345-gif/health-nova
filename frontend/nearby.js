function nearbyFinder(root, request) {
  const section = root.querySelector("#nearby-care");
  const findButton = section.querySelector("#find-nearby");
  const notice = section.querySelector("#nearby-notice");
  const list = section.querySelector("#nearby-results");
  const attribution = section.querySelector("#nearby-attribution");
  const widerSearch = root.querySelector("#result-maps");
  const roadOption = section.querySelector("#road-eta-option");
  const roadInput = section.querySelector("#road-eta");
  const roadCredit = section.querySelector("#road-eta-credit");
  const labels = {
    emergency: "Find emergency departments near me",
    orthopedics: "Find orthopedics near me",
    orthopedics_hospital: "Find orthopedic hospitals near me",
    hospital: "Find hospitals near me",
  };
  let kind;
  let revision = 0;
  let roadEtaAvailable = false;

  function setRoadEtaAvailable(available) {
    roadEtaAvailable = available;
    roadOption.hidden = !available || !kind || kind === "emergency";
  }

  function reset(nextKind) {
    revision += 1;
    kind = Object.hasOwn(labels, nextKind) ? nextKind : undefined;
    section.hidden = !kind;
    findButton.textContent = kind ? labels[kind] : "";
    findButton.disabled = false;
    notice.textContent = "";
    list.replaceChildren();
    attribution.hidden = true;
    roadCredit.hidden = true;
    roadInput.checked = false;
    setRoadEtaAvailable(roadEtaAvailable);
  }

  function showFacilities(data, requestedRoadEta) {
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
      entry.append(name, details);
      if (typeof facility.drive_seconds === "number") {
        const duration = document.createElement("p");
        duration.className = "drive-estimate";
        duration.textContent = "About " + Math.max(1, Math.ceil(facility.drive_seconds / 60)) + " min by car";
        entry.append(duration);
      }
      if (facility.address) {
        const address = document.createElement("p");
        address.textContent = facility.address;
        entry.append(address);
      }
      entry.append(link);
      if (facility.phone) {
        const contact = document.createElement("p");
        const tel = document.createElement("a");
        tel.href = "tel:" + facility.phone;
        tel.textContent = "Hospital contact: " + facility.phone;
        contact.append(tel);
        if (facility.phone_source_url) {
          const source = document.createElement("a");
          source.href = facility.phone_source_url;
          source.target = "_blank";
          source.rel = "noopener noreferrer";
          source.textContent = "Phone source";
          contact.append(document.createTextNode(" � "), source);
        }
        entry.append(contact);
      }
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
      if (facility.source_checked_on) {
        const date = document.createElement("p");
        date.textContent = "Published sources checked " + facility.source_checked_on;
        entry.append(date);
      }
      return entry;
    });
    list.replaceChildren(...entries);
    const source = data.directory === "bengaluru" ? "Selected Bengaluru listings. " : "";
    roadCredit.hidden = data.ranking !== "road_eta";
    if (data.ranking === "road_eta") {
      notice.textContent = source + "Sorted by estimated driving time. Confirm service availability with the hospital.";
    } else if (requestedRoadEta) {
      notice.textContent = source + "Driving estimates were unavailable. Sorted by straight-line distance.";
    } else {
      notice.textContent = source + "Sorted by straight-line distance. Service availability may change.";
    }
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
    const requestedRoadEta = roadEtaAvailable && kind !== "emergency" && roadInput.checked;
    findButton.disabled = true;
    list.replaceChildren();
    attribution.hidden = true;
    roadCredit.hidden = true;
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
      const data = await request("/care/nearby", {
        latitude, longitude, kind: requestedKind, include_road_eta: requestedRoadEta,
      });
      if (current === revision) showFacilities(data, requestedRoadEta);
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

  return {reset, setRoadEtaAvailable};
}
