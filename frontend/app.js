const notice = document.querySelector("#notice");

async function request(path, data) {
  const options = data === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  };
  const response = await fetch(path, options);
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
}

function reportError(error) {
  notice.textContent = error.status ? error.message : "Could not reach Health Nova. Try again.";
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
  const result = document.querySelector("#result");
  const button = intake.querySelector("button");
  const recommendations = document.querySelector("#result-recommendations");
  const maps = document.querySelector("#result-maps");
  const mapsLocality = document.querySelector("#maps-locality");
  const mapsLink = document.querySelector("#maps-link");
  const nearby = nearbyFinder(result, request);
  const resultTitles = {
    urgent: "Get emergency help",
    seek_care: "Find care",
    self_care: "Home care options",
    summary: "Your symptom summary",
  };
  let mapsQuery = "";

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
  request("/session").then(() => {
    fields.disabled = false;
    logout.disabled = false;
  }).catch((error) => {
    if (error.status === 401) window.location.replace("/login.html");
    else reportError(error);
  });

  intake.addEventListener("submit", async (event) => {
    event.preventDefault();
    result.hidden = true;
    nearby.reset();
    maps.open = false;
    notice.textContent = "Preparing your summary.";
    button.disabled = true;
    try {
      const inputs = new FormData(intake);
      const data = Object.fromEntries(inputs);
      data.warning_sign = inputs.has("warning_sign");
      const reply = await request("/chat", data);
      const urgent = reply.status === "urgent";
      result.classList.toggle("urgent", urgent);
      document.querySelector("#emergency-map").hidden = !urgent;
      nearby.reset(reply.care_kind);
      document.querySelector("#result-title").textContent = resultTitles[reply.status];
      document.querySelector("#result-reply").textContent = reply.reply;
      const cards = (reply.recommendations || []).map((text) => {
        const item = document.createElement("li");
        item.textContent = text;
        return item;
      });
      recommendations.replaceChildren(...cards);
      recommendations.hidden = cards.length === 0;
      mapsQuery = urgent ? "hospital emergency department" : reply.maps_query || "";
      maps.hidden = !mapsQuery;
      mapsLink.textContent = urgent ? "Emergency departments on Google Maps"
        : (reply.care_label ? reply.care_label + " on Google Maps" : "");
      updateMapsLink();
      document.querySelector("#result-limitation").textContent = reply.limitation;
      const summary = document.querySelector("#result-summary");
      summary.textContent = reply.summary || "";
      summary.hidden = !reply.summary;
      const source = document.querySelector("#result-source");
      source.hidden = !reply.source_url;
      if (reply.source_url) source.href = reply.source_url;
      result.hidden = false;
      notice.textContent = "";
    } catch (error) {
      if (error.status === 401) window.location.replace("/login.html");
      else reportError(error);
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
