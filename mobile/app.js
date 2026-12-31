"use strict";

const CHECK_EVERY = 5000;
const SEND_EVERY = 5000;
const RESEND_AFTER = 60000;
const REFRESH_LOGIN_EVERY = 20 * 60000;

// For each status, the next one and its icon
const NEXT_STEP = {
    "Assigned": ["En Route", "icons/siren.svg"],
    "En Route": ["On Scene", "icons/location.svg"]
};

const $ = id => document.getElementById(id);

let token = localStorage.getItem("token");
let assignment = null;
let announced = null;
let busy = false;

// Requests

class RequestError extends Error {
    constructor(message, status) {
        super(message);
        this.status = status;
    }
}

async function request(method, path, body) {
    const sentWith = token;
    let response;

    try {
        response = await fetch(path, {
            method,
            headers: {
                "Content-Type": "application/json",
                ...(token && { "Authorization": `Bearer ${token}` })
            },
            body: body && JSON.stringify(body),
            signal: AbortSignal.timeout(15000)
        });
    } catch {
        throw new RequestError("No connection to the server. Trying again…", 0);
    }

    if (response.status === 401 && sentWith) {
        // Ignore answers to requests made before logging in again
        if (sentWith === token) {
            logOut("Please log in again.");
        }

        throw new RequestError("Please log in again.", 401);
    }

    const data = response.status === 204
        ? null
        : await response.json().catch(() => null);

    if (!response.ok) {
        const detail = data && data.detail;

        throw new RequestError(
            typeof detail === "string" ? detail : "The server reported an error.",
            response.status
        );
    }

    return data;
}

function notice(text) {
    $("notice").textContent = text;
    $("notice").hidden = !text;
}

// Logging in and out

function setToken(value) {
    token = value;

    if (value) {
        localStorage.setItem("token", value);
    } else {
        localStorage.removeItem("token");
    }

    $("login").hidden = Boolean(value);
    $("home").hidden = !value;
}

function logOut(message = "") {
    stopSharing();
    setToken(null);
    assignment = null;
    announced = null;
    notice(message);
}

$("login").addEventListener("submit", async event => {
    event.preventDefault();
    prepareSound();

    try {
        const data = await request("POST", "/auth/login", {
            username: $("username").value.trim(),
            password: $("password").value
        });

        setToken(data.access_token);
        notice("");
        await check();
    } catch (error) {
        notice(error.status ? error.message : "No connection to the server.");
    } finally {
        $("password").value = "";
    }
});

$("logout").addEventListener("click", () => logOut());

async function refreshLogin() {
    if (!token) {
        return;
    }

    const before = token;

    try {
        const data = await request("POST", "/auth/refresh");

        // Unless someone logged out, or in again, in the meantime
        if (token === before) {
            setToken(data.access_token);
        }
    } catch {
        // Tried again later. An expired login is handled by request()
    }
}

// The current incident

async function check() {
    if (!token || busy) {
        return;
    }

    const before = token;

    try {
        const status = await request("GET", "/me/assignment");

        if (token && before === token && !busy) {
            show(status);
            notice("");
        }
    } catch (error) {
        if (error.status !== 401) {
            notice(error.message);
        }
    }
}

function show(status) {
    assignment = status.assignment;

    $("name").textContent = status.full_name || "";
    $("vehicle").textContent = status.vehicle || "";
    $("waiting").hidden = Boolean(assignment);
    $("incident").hidden = !assignment;

    if (!assignment) {
        announced = null;
        $("waiting-text").textContent =
            !status.full_name ? "Your login is not linked to a responder yet. Ask a dispatcher to do this."
            : !status.on_duty ? "You are off duty."
            : !status.vehicle ? "You are not assigned to a vehicle yet."
            : "Available. Waiting for an incident.";
        return;
    }

    const incident = assignment.incident;

    $("priority").textContent = incident.priority;
    $("priority").className = incident.priority;
    $("number").textContent = incident.incident_number;
    $("type").textContent = incident.incident_type;
    $("address").textContent = incident.address;
    $("description").textContent = incident.description || "";
    $("caller").textContent = incident.caller_name
        ? `Caller: ${incident.caller_name}` : "";
    $("status").textContent = assignment.status;

    const located = incident.latitude !== null;
    $("navigate").hidden = !located;

    if (located) {
        $("navigate").href = "https://www.google.com/maps/dir/?api=1&destination="
            + `${incident.latitude},${incident.longitude}`;
    }

    // Only what can be dialled, so other text cannot change the link
    const phone = (incident.caller_phone || "").replace(/[^\d+]/g, "");
    $("call").hidden = !phone;
    $("call").href = `tel:${phone}`;

    const next = NEXT_STEP[assignment.status];
    $("next").hidden = !next;

    if (next) {
        $("next-text").textContent = next[0];
        $("next-icon").src = next[1];
    }

    if (announced !== assignment.id) {
        announced = assignment.id;
        alertCrew();
    }
}

async function setStatus(status) {
    const id = assignment.id;

    busy = true;
    $("next").disabled = $("clear").disabled = true;
    let problem = "";

    try {
        await request("PUT", `/me/assignments/${id}/status`, { status });
    } catch (error) {
        problem = error.status
            ? error.message
            : "No connection. Your status was not confirmed, so check it and try again.";
    }

    busy = false;
    $("next").disabled = $("clear").disabled = false;

    // Show what the server has now, whether or not the change worked
    await check();

    if (problem && token) {
        notice(problem);
    }
}

$("next").addEventListener("click", () => {
    setStatus(NEXT_STEP[assignment.status][0]);
});

$("clear").addEventListener("click", () => {
    if (confirm("Clear your vehicle from this incident?")) {
        setStatus("Cleared");
    }
});

// Alerts

let audio = null;

// Browsers only allow sound after a tap
function prepareSound() {
    audio = audio || new AudioContext();
    audio.resume();
}

document.addEventListener("click", prepareSound);

function alertCrew() {
    if (navigator.vibrate) {
        navigator.vibrate([400, 200, 400, 200, 400]);
    }

    if (!audio || audio.state !== "running") {
        return;
    }

    for (const start of [0, 0.4, 0.8]) {
        const tone = audio.createOscillator();
        tone.frequency.value = 880;
        tone.connect(audio.destination);
        tone.start(audio.currentTime + start);
        tone.stop(audio.currentTime + start + 0.25);
    }
}

// Sharing the location

let watch = null;
let position = null;
let sentPosition = null;
let sentAt = 0;
let sending = false;
let wakeLock = null;

function shareText(text) {
    $("share-text").textContent = text;
}

function startSharing() {
    if (!window.isSecureContext || !navigator.geolocation) {
        shareText("Sharing your location needs a secure (https) address.");
        return;
    }

    $("share").setAttribute("aria-pressed", "true");
    $("share-label").textContent = "Sharing my location. Tap to stop";
    shareText("Finding your location…");

    watch = navigator.geolocation.watchPosition(
        found => {
            position = found;
            sendPosition();
        },
        error => {
            position = null;

            if (error.code === error.PERMISSION_DENIED) {
                stopSharing();
                shareText("Allow location access in your browser to share it.");
            } else {
                shareText("Your location cannot be found right now. Still trying…");
            }
        },
        { enableHighAccuracy: true, maximumAge: 10000, timeout: 30000 }
    );

    keepScreenOn();
}

function stopSharing() {
    if (watch !== null) {
        navigator.geolocation.clearWatch(watch);
    }

    watch = position = sentPosition = null;

    if (wakeLock) {
        wakeLock.release();
        wakeLock = null;
    }

    $("share").setAttribute("aria-pressed", "false");
    $("share-label").textContent = "Share my location";
    shareText("");
}

async function sendPosition() {
    const now = Date.now();
    const due = position !== sentPosition
        ? now - sentAt >= SEND_EVERY
        : now - sentAt >= RESEND_AFTER;

    if (!token || !position || sending || !due) {
        return;
    }

    const current = position;
    sending = true;

    try {
        await request("POST", "/tracker/location", {
            latitude: current.coords.latitude,
            longitude: current.coords.longitude
        });

        sentPosition = current;

        if (watch !== null) {
            shareText(`Sent at ${new Date().toLocaleTimeString()}. Keep this screen open.`);
        }
    } catch (error) {
        if (watch !== null) {
            shareText(error.message);
        }
    } finally {
        sentAt = Date.now();
        sending = false;
    }
}

// Phones stop sharing when the screen locks
async function keepScreenOn() {
    try {
        wakeLock = await navigator.wakeLock.request("screen");

        if (watch === null) {
            wakeLock.release();
            wakeLock = null;
        }
    } catch {
        // Not supported, or the battery is low
    }
}

$("share").addEventListener("click", () => {
    if (watch === null) {
        startSharing();
    } else {
        stopSharing();
    }
});

// Start

document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
        check();

        if (watch !== null) {
            keepScreenOn();
        }
    }
});

if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
}

setInterval(check, CHECK_EVERY);
setInterval(sendPosition, 1000);
setInterval(refreshLogin, REFRESH_LOGIN_EVERY);

setToken(token);
refreshLogin().finally(check);
