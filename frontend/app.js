const form = document.querySelector("#trip-form");
const submitButton = document.querySelector("#submit-button");
const formError = document.querySelector("#form-error");
const results = document.querySelector("#results");
const startDateInput = document.querySelector("#start-date");
const endDateInput = document.querySelector("#end-date");
let latestTrip = null;

function formatLocalDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function setDefaultDates() {
  const today = new Date();
  const departure = new Date(today);
  const returning = new Date(today);
  departure.setDate(today.getDate() + 14);
  returning.setDate(today.getDate() + 18);

  const minimum = formatLocalDate(today);
  startDateInput.min = minimum;
  startDateInput.value = formatLocalDate(departure);
  endDateInput.min = startDateInput.value;
  endDateInput.value = formatLocalDate(returning);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(`${value}T12:00:00`);
  if (Number.isNaN(date.getTime())) return escapeHtml(value);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function formatRupees(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "";
  return `₹${new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0,
  }).format(amount)}`;
}

function setLoading(isLoading) {
  submitButton.disabled = isLoading;
  submitButton.classList.toggle("is-loading", isLoading);
  submitButton.querySelector(".button-label").textContent = isLoading
    ? "Thoughtfully putting it together…"
    : "Create my trip";
  formError.hidden = true;
  formError.textContent = "";
}

function showError(message) {
  formError.textContent = message;
  formError.hidden = false;
}

function getErrorMessage(payload, status) {
  if (typeof payload?.detail === "string") return payload.detail;
  if (Array.isArray(payload?.detail) && payload.detail.length) {
    const firstError = payload.detail[0];
    if (firstError?.msg) {
      const field = firstError.loc?.at(-1);
      return field
        ? `${String(field).replaceAll("_", " ")}: ${firstError.msg}`
        : firstError.msg;
    }
  }
  return status
    ? `We couldn't create your trip (error ${status}). Please try again.`
    : "We couldn't reach the trip planner. Check your connection and try again.";
}

function renderItinerary(days) {
  if (!days.length) {
    return '<p class="empty-list">Your day-by-day plan will appear here.</p>';
  }

  return days.map((day, index) => {
    const number = escapeHtml(day.day || index + 1);
    const title = day.title && day.title !== `Day ${day.day}`
      ? `<span>${escapeHtml(day.title)}</span>`
      : "";
    const date = day.date
      ? `<span>${formatDate(day.date)}</span>`
      : "";
    const stops = Array.isArray(day.stops) ? day.stops : [];
    const stopMarkup = stops.length
      ? stops.map((stop) => `
          <div class="day-stop">
            <time>${escapeHtml(stop.time || "")}</time>
            <div>
              <strong>${escapeHtml(stop.title || "A moment to explore")}</strong>
              ${stop.description ? `<p>${escapeHtml(stop.description)}</p>` : ""}
              ${stop.area ? `<p>${escapeHtml(stop.area)}${stop.duration ? ` · ${escapeHtml(stop.duration)}` : ""}</p>` : ""}
            </div>
          </div>
        `).join("")
      : '<p class="card-description">Take the day at your own pace.</p>';

    return `
      <article class="day-card">
        <div class="day-heading">
          <strong>Day ${number}</strong>
          ${title}
          ${date}
        </div>
        <div class="day-stops">${stopMarkup}</div>
      </article>
    `;
  }).join("");
}

function renderRecommendations(items, type) {
  if (!items.length) {
    return '<p class="empty-list">We couldn’t find recommendations for this section.</p>';
  }

  return items.slice(0, 9).map((item) => {
    const meta = [
      item.category,
      item.accommodation_type,
      item.area,
      item.estimated_duration,
      item.rating ? `★ ${item.rating}` : "",
    ].filter(Boolean).map(escapeHtml).join(" <span aria-hidden=\"true\">·</span> ");

    let cost = "";
    if (type === "stay" && item.price_per_night != null) {
      const nightly = formatRupees(item.price_per_night);
      const total = formatRupees(item.estimated_total_cost);
      cost = `<span class="card-cost">${nightly ? `${nightly} / night` : ""}${total ? ` · ${total} est. total` : ""}</span>`;
    } else if (type === "activity" && item.estimated_cost != null) {
      const amount = Number(item.estimated_cost);
      cost = `<span class="card-cost">${amount === 0 ? "Free" : `${formatRupees(amount)} / person`}</span>`;
    }

    return `
      <article class="recommendation-card">
        <h4>${escapeHtml(item.name || "A place to discover")}</h4>
        ${meta ? `<p class="card-meta">${meta}</p>` : ""}
        ${item.description ? `<p class="card-description">${escapeHtml(item.description)}</p>` : ""}
        ${cost}
      </article>
    `;
  }).join("");
}

function renderTrip(trip) {
  const destination = trip.destination || "your destination";
  const itinerary = Array.isArray(trip.itinerary) ? trip.itinerary : [];
  const places = Array.isArray(trip.destination_data) ? trip.destination_data : [];
  const stays = Array.isArray(trip.accommodation_data) ? trip.accommodation_data : [];
  const activities = Array.isArray(trip.activities) ? trip.activities : [];
  const travelers = Number(trip.travelers) || 1;
  const start = formatDate(trip.start_date);
  const end = formatDate(trip.end_date);

  document.querySelector("#results-title").textContent = `A little closer to ${destination}.`;
  document.querySelector("#results-subtitle").textContent =
    `${start}${end ? ` – ${end}` : ""} · ${travelers} ${travelers === 1 ? "traveler" : "travelers"}`;
  document.querySelector("#stat-row").innerHTML = [
    ["Days planned", itinerary.length],
    ["Travelers", travelers],
    ["Places to explore", places.length],
    ["Stay options", stays.length],
  ].map(([label, value]) => `
    <div class="stat-item"><span>${label}</span><strong>${value}</strong></div>
  `).join("");

  document.querySelector("#itinerary-list").innerHTML = renderItinerary(itinerary);
  document.querySelector("#places-list").innerHTML = renderRecommendations(places, "place");
  document.querySelector("#stays-list").innerHTML = renderRecommendations(stays, "stay");
  document.querySelector("#activities-list").innerHTML = renderRecommendations(activities, "activity");

  const warnings = Array.isArray(trip.errors) ? trip.errors : [];
  document.querySelector("#result-errors").textContent = warnings.join(" ");
  results.hidden = false;
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;

  const data = new FormData(form);
  const payload = {
    source: String(data.get("source") || "").trim() || null,
    destination: String(data.get("destination") || "").trim(),
    start_date: data.get("start_date"),
    end_date: data.get("end_date"),
    travelers: Number(data.get("travelers")),
    budget: data.get("budget") ? Number(data.get("budget")) : null,
    interests: data.getAll("interests"),
  };

  if (payload.end_date < payload.start_date) {
    showError("Your return date needs to be on or after your departure.");
    return;
  }

  setLoading(true);
  try {
    const response = await fetch("/api/trips", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const trip = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(getErrorMessage(trip, response.status));
    }
    latestTrip = trip;
    renderTrip(trip);
  } catch (error) {
    showError(error instanceof Error ? error.message : getErrorMessage(null));
  } finally {
    setLoading(false);
  }
});

startDateInput.addEventListener("change", () => {
  endDateInput.min = startDateInput.value;
  if (endDateInput.value < startDateInput.value) {
    endDateInput.value = startDateInput.value;
  }
});

document.querySelector("#download-button").addEventListener("click", () => {
  if (!latestTrip) return;
  const destination = String(latestTrip.destination || "trip")
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  const blob = new Blob([JSON.stringify(latestTrip, null, 2)], {
    type: "application/json",
  });
  const link = document.createElement("a");
  const url = URL.createObjectURL(blob);
  link.href = url;
  link.download = `${destination || "trip"}-plan.json`;
  link.click();
  URL.revokeObjectURL(url);
});

setDefaultDates();