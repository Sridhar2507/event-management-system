// ------------------------------------------------------------
// U-Vent — Enhanced frontend JS
// City-aware cards, staggered animations, city-filter support
// ------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    initializeEventListing();
    initializeFormValidation();
    initializeAsyncRegistration();
});


// ------------------------------------------------------------
// City → CSS class mapping
// ------------------------------------------------------------
const CITY_CLASSES = {
    "coimbatore":      "city-coimbatore",
    "chennai":         "city-chennai",
    "madurai":         "city-madurai",
    "tiruchirappalli": "city-tiruchirappalli",
    "trichy":          "city-tiruchirappalli",
    "salem":           "city-salem",
    "vellore":         "city-vellore",
    "tirunelveli":     "city-tirunelveli",
    "erode":           "city-erode",
};

function getCityClass(venue) {
    const lower = (venue || "").toLowerCase();
    for (const [key, cls] of Object.entries(CITY_CLASSES)) {
        if (lower.includes(key)) return cls;
    }
    return null;
}

function extractCity(venue) {
    const lower = (venue || "").toLowerCase();
    if (lower.includes("coimbatore"))      return "Coimbatore";
    if (lower.includes("chennai"))         return "Chennai";
    if (lower.includes("madurai"))         return "Madurai";
    if (lower.includes("trichy") || lower.includes("tiruchirappalli")) return "Trichy";
    if (lower.includes("salem"))           return "Salem";
    if (lower.includes("vellore"))         return "Vellore";
    if (lower.includes("tirunelveli"))     return "Tirunelveli";
    if (lower.includes("erode"))           return "Erode";
    if (lower.includes("thanjavur"))       return "Thanjavur";
    if (lower.includes("dindigul"))        return "Dindigul";
    return null;
}

function getCategoryClass(category) {
    const c = (category || "").toLowerCase();
    if (c === "technical")     return "event-card-technical";
    if (c === "non-technical") return "event-card-nontechnical";
    if (c === "sports")        return "event-card-sports";
    return "";
}


// ------------------------------------------------------------
// Event listing / landing page fetch
// ------------------------------------------------------------
function initializeEventListing() {
    const eventsGrid = document.getElementById("eventsGrid");
    if (!eventsGrid) return;

    const controls = {
        search:    document.getElementById("searchInput"),
        category:  document.getElementById("categoryFilter"),
        eventType: document.getElementById("eventTypeFilter"),
        date:      document.getElementById("dateFilter"),
        city:      document.getElementById("cityFilter"),
    };

    const triggerFetch = () => fetchAndRenderEvents(eventsGrid, controls);

    Object.values(controls).forEach((c) => {
        if (c) {
            c.addEventListener("input", triggerFetch);
            c.addEventListener("change", triggerFetch);
        }
    });

    triggerFetch();
}


async function fetchAndRenderEvents(eventsGrid, controls) {
    const params = new URLSearchParams({
        search:     controls.search     ? controls.search.value.trim() : "",
        category:   controls.category  ? controls.category.value      : "",
        event_type: controls.eventType ? controls.eventType.value     : "",
        date:       controls.date      ? controls.date.value           : "",
    });

    // city filter is client-side only (venue string contains city name)
    const cityFilter = controls.city ? controls.city.value.toLowerCase() : "";

    try {
        eventsGrid.innerHTML = `<div class="col-12 text-center py-5 text-muted" style="font-size:.9rem;">Loading events…</div>`;
        const response = await fetch(`/api/events?${params.toString()}`);
        let events = await response.json();

        // Apply city filter client-side
        if (cityFilter) {
            events = events.filter(e =>
                (e.venue || "").toLowerCase().includes(cityFilter)
            );
        }

        renderEvents(eventsGrid, events);
    } catch (error) {
        eventsGrid.innerHTML = '<div class="col-12"><div class="empty-results">Unable to load events right now. Please try again.</div></div>';
    }
}


function renderEvents(eventsGrid, events) {
    if (!Array.isArray(events) || events.length === 0) {
        const msg = eventsGrid.dataset.emptyMessage || "No events available.";
        eventsGrid.innerHTML = `
            <div class="col-12">
                <div class="empty-results">
                    <div style="font-size:2rem;margin-bottom:.75rem;">🗓</div>
                    <p class="fw-semibold mb-1">No events found</p>
                    <p class="small mb-0">${msg}</p>
                </div>
            </div>`;
        return;
    }

    eventsGrid.innerHTML = events.map((event, idx) => {
        const city      = extractCity(event.venue);
        const cityClass = getCityClass(event.venue);
        const catClass  = getCategoryClass(event.category);
        const regCount  = event.registration_count || 0;

        const cityTag = city && cityClass
            ? `<span class="city-tag ${cityClass}">${escapeHtml(city)}</span>`
            : "";

        return `
        <div class="col-md-6 col-xl-4" style="animation-delay:${idx * 0.05}s">
            <div class="card event-card ${catClass}">
                <div class="card-body">
                    <div class="d-flex gap-2 flex-wrap mb-3">
                        <span class="badge text-bg-primary">${escapeHtml(event.category)}</span>
                        <span class="badge text-bg-dark">${escapeHtml(event.event_type)}</span>
                        ${cityTag}
                    </div>
                    <h5 class="card-title">${escapeHtml(event.title)}</h5>
                    <p class="card-text mb-3">${escapeHtml(truncateText(event.description, 110))}</p>
                    <div class="event-meta mb-1">
                        <span class="meta-icon">📅</span>
                        <strong>Date:</strong> ${escapeHtml(event.date)} at ${escapeHtml(event.time)}
                    </div>
                    <div class="event-meta mb-1">
                        <span class="meta-icon">📍</span>
                        <strong>Venue:</strong> ${escapeHtml(event.venue)}
                    </div>
                    <div class="event-meta mb-3">
                        <span class="meta-icon">👥</span>
                        <strong>Registered:</strong> ${escapeHtml(String(regCount))} students
                    </div>
                    <div class="mt-auto d-flex gap-2">
                        <a href="/events/${event.id}" class="btn btn-outline-primary btn-sm">Details</a>
                        <button class="btn btn-primary btn-sm register-event-btn" data-event-id="${event.id}">Register</button>
                    </div>
                </div>
            </div>
        </div>`;
    }).join("");
}


// ------------------------------------------------------------
// Form validation
// ------------------------------------------------------------
function initializeFormValidation() {
    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        registerForm.addEventListener("submit", (event) => {
            const password        = document.getElementById("password").value;
            const confirmPassword = document.getElementById("confirmPassword").value;
            if (password !== confirmPassword) {
                event.preventDefault();
                alert("Passwords do not match.");
            }
        });
    }

    ["loginForm", "eventForm"].forEach((formId) => {
        const form = document.getElementById(formId);
        if (!form) return;
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                event.preventDefault();
                form.reportValidity();
            }
        });
    });
}


// ------------------------------------------------------------
// Quick registration via fetch
// ------------------------------------------------------------
function initializeAsyncRegistration() {
    document.body.addEventListener("click", async (event) => {
        const button = event.target.closest(".register-event-btn");
        if (!button) return;

        event.preventDefault();
        const eventId = button.dataset.eventId;
        if (!eventId) return;

        const originalText = button.textContent;
        button.disabled    = true;
        button.textContent = "Registering…";

        try {
            const response = await fetch(`/api/events/${eventId}/register`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
            });

            const data = await response.json();

            if (response.status === 401 && data.redirect) {
                window.location.href = data.redirect;
                return;
            }

            alert(data.message || "Request completed.");

            if (response.ok) {
                button.textContent = "✓ Registered";
                button.classList.remove("btn-primary");
                button.classList.add("btn-success");
            } else {
                button.disabled    = false;
                button.textContent = originalText;
            }
        } catch (error) {
            alert("Unable to complete registration right now.");
            button.disabled    = false;
            button.textContent = originalText;
        }
    });
}


// ------------------------------------------------------------
// Helpers
// ------------------------------------------------------------
function truncateText(text, maxLength) {
    if (!text || text.length <= maxLength) return text || "";
    return `${text.slice(0, maxLength).trim()}…`;
}

function escapeHtml(value) {
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}
