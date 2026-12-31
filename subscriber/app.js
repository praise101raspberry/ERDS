"use strict";

const HOLD_FOR = 2000;
const CHECK_EVERY = 4000;
const RETRY_EVERY = 3000;
const REFRESH_LOGIN_EVERY = 12 * 60 * 60000;

// An alert that could not be sent is dropped after this, in case it is found later
const GIVE_UP_AFTER = 10 * 60000;

// A position older than this may be somewhere else
const POSITION_IS_OLD = 60000;

const STEPS = {
    "New": ["The control room has your alert", "They are choosing a vehicle to send. Keep this open."],
    "Assigned": ["Help has been sent", "A vehicle has been given your alert."],
    "En Route": ["Siyeza! We are coming", "A vehicle is on its way to you."],
    "On Scene": ["Help has arrived", "A vehicle is at the scene."]
};

const $ = id => document.getElementById(id);

// The guards' app is on the same address, so the names must differ
const TOKEN = "subscriber-token", PENDING = "subscriber-pending", PHONE = "subscriber-phone";

let token = localStorage.getItem(TOKEN);
let pending = JSON.parse(localStorage.getItem(PENDING) || "null");
let sending = false;
let alertStatus = null;
let position = null;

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
            signal: AbortSignal.timeout(10000)
        });
    } catch {
        throw new RequestError("No connection to the control room.", 0);
    }

    if (response.status === 401 && sentWith) {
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
        localStorage.setItem(TOKEN, value);
    } else {
        localStorage.removeItem(TOKEN);
    }

    $("login").hidden = Boolean(value);
    $("home").hidden = !value;
}

function logOut(message = "") {
    setPending(null);
    alertStatus = null;
    setToken(null);
    notice(message);
}

$("login").addEventListener("submit", async event => {
    event.preventDefault();

    try {
        const data = await request("POST", "/auth/login", {
            username: $("username").value.trim(),
            password: $("password").value
        });

        setToken(data.access_token);
        notice("");
        show();
        await check();
    } catch (error) {
        notice(error.message);
    } finally {
        $("password").value = "";
    }
});

$("logout").addEventListener("click", () => {
    if (confirm("Log out? You will need your password before you can ask for help here.")) {
        logOut();
    }
});

async function refreshLogin() {
    const before = token;

    if (!before) {
        return;
    }

    try {
        const data = await request("POST", "/auth/refresh");

        if (token === before) {
            setToken(data.access_token);
        }
    } catch {
        // Tried again later. An expired login is handled by request()
    }
}

// What is on the screen

function showCall(phone) {
    // Only what can be dialled, so other text cannot change the link
    const number = (phone || "").replace(/[^\d+]/g, "");

    $("call").hidden = !number;
    $("call").href = `tel:${number}`;
    $("call-text").textContent = `Phone ${phone}`;
}

function show() {
    $("ready").hidden = Boolean(pending || alertStatus);
    $("alert").hidden = !pending && !alertStatus;
    $("alert").className = "";
    $("cancel").hidden = Boolean(alertStatus && alertStatus.cancelled);
    $("units").replaceChildren();
    $("number").textContent = "";

    if (pending) {
        $("alert").className = "unsent";
        $("headline").textContent = pending.failed ? "NOT SENT YET" : "Sending…";
        $("detail").textContent = pending.failed
            ? "There is no connection. Still trying, but phone if you can."
            : "";
        return;
    }

    if (!alertStatus) {
        return;
    }

    const [headline, detail] = STEPS[alertStatus.status] || STEPS["New"];

    $("headline").textContent = alertStatus.cancelled ? "You cancelled this alert" : headline;
    $("detail").textContent = alertStatus.cancelled
        ? "The control room may still phone you or send someone, to be sure you are safe."
        : detail;
    $("number").textContent = `${alertStatus.incident_type}, ${alertStatus.incident_number}`;

    if (["En Route", "On Scene"].includes(alertStatus.status)) {
        $("alert").className = "coming";
    }

    for (const unit of alertStatus.units) {
        const item = document.createElement("li");
        item.textContent = unit.distance_km === null
            ? `${unit.call_sign}: ${unit.status}`
            : `${unit.call_sign}: about ${unit.distance_km} km away`;
        $("units").append(item);
    }
}

async function check() {
    if (!token || pending) {
        return;
    }

    const before = token;

    try {
        const mine = await request("GET", "/alerts/mine");

        if (token !== before || pending) {
            return;
        }

        const old = alertStatus;
        alertStatus = mine.alert;

        // Kept for when there is no connection
        localStorage.setItem(PHONE, mine.control_room_phone);
        showCall(mine.control_room_phone);
        $("name").textContent = mine.full_name || "";
        $("address").textContent = mine.address || "";

        if (!mine.full_name) {
            notice("Your login is not set up yet, so alerts cannot be sent. Contact your security company.");
        } else if (!mine.active) {
            notice("Your subscription is not active, so alerts cannot be sent. Contact your security company.");
        } else if (old && !alertStatus) {
            notice("The control room has closed your alert.");
        } else if (alertStatus) {
            notice("");
        }

        if (old && alertStatus && old.status !== alertStatus.status) {
            vibrate([200, 100, 200]);
        }

        offline(false);
        show();
    } catch (error) {
        if (error.status === 403) {
            logOut("This login is not for the subscriber app.");
        } else if (error.status !== 401) {
            offline(true);
        }
    }
}

let isOffline = false;

function offline(value) {
    if (value) {
        notice("No connection to the control room. In an emergency, phone.");
    } else if (isOffline) {
        notice("");
    }

    isOffline = value;
}

// Finding the phone

function canLocate() {
    return window.isSecureContext && Boolean(navigator.geolocation);
}

function locate() {
    return new Promise(resolve => {
        if (!canLocate()) {
            resolve(null);
            return;
        }

        navigator.geolocation.getCurrentPosition(
            found => {
                position = {
                    at: Date.now(),
                    latitude: found.coords.latitude,
                    longitude: found.coords.longitude,
                    accuracy: found.coords.accuracy
                };
                $("allow").hidden = true;
                resolve(position);
            },
            () => resolve(null),
            { enableHighAccuracy: true, maximumAge: 10000, timeout: 20000 }
        );
    });
}

function recentPosition() {
    return position && Date.now() - position.at < POSITION_IS_OLD ? asLocation(position) : null;
}

function asLocation({ latitude, longitude, accuracy }) {
    return { latitude, longitude, accuracy };
}

$("allow").addEventListener("click", async () => {
    if (!await locate()) {
        notice("Your phone did not share its location. Allow it in your browser's settings.");
    }
});

async function prepareLocation() {
    if (!canLocate()) {
        return;
    }

    let state = "prompt";

    try {
        state = (await navigator.permissions.query({ name: "geolocation" })).state;
    } catch {
        // Not every browser can say
    }

    if (state === "granted") {
        locate();
    } else {
        $("allow").hidden = false;
    }
}

// Sending an alert

function vibrate(pattern) {
    if (navigator.vibrate) {
        navigator.vibrate(pattern);
    }
}

function setPending(value) {
    pending = value;

    if (value) {
        localStorage.setItem(PENDING, JSON.stringify(value));
    } else {
        localStorage.removeItem(PENDING);
    }
}

function startAlert(kind) {
    if (!token || pending || alertStatus) {
        return;
    }

    vibrate(400);
    notice("");
    setPending({ kind, at: Date.now(), failed: false });
    show();
    send();
}

// Sent at once, with the position following if it takes longer to find
async function send() {
    if (!token || !pending || sending) {
        return;
    }

    if (Date.now() - pending.at > GIVE_UP_AFTER) {
        setPending(null);
        notice("Your last alert was never sent. If you still need help, send it again or phone.");
        show();
        return;
    }

    const mine = pending;
    const location = recentPosition();
    sending = true;

    try {
        await request("POST", "/alerts/", { kind: mine.kind, location });

        // Cancelled while it was on its way: tell the control room
        if (pending !== mine) {
            await request("PUT", "/alerts/cancel");
        } else {
            setPending(null);
        }

        await check();

        if (!location) {
            const found = await locate();

            if (found) {
                await request("PUT", "/alerts/location", asLocation(found)).catch(() => {});
            }
        }
    } catch (error) {
        if (pending !== mine) {
            return;
        }

        if (error.status >= 400 && error.status < 500) {
            setPending(null);
            notice(`${error.message} In an emergency, phone.`);
        } else {
            setPending({ ...mine, failed: true });
        }

        show();
    } finally {
        sending = false;
    }
}

$("cancel").addEventListener("click", async () => {
    if (!confirm("Cancel the alert? Only do this if you are safe.")) {
        return;
    }

    if (pending) {
        const failed = pending.failed;
        setPending(null);
        notice(failed ? "The alert was not sent, and has been stopped." : "");
        show();
        return;
    }

    try {
        await request("PUT", "/alerts/cancel");
    } catch (error) {
        notice(error.message);
    }

    await check();
});

// Holding a button down, by touch, mouse or keyboard

for (const button of document.querySelectorAll(".hold")) {
    let timer = null;

    const start = () => {
        if (timer === null) {
            button.classList.add("holding");
            timer = setTimeout(() => {
                stop();
                startAlert(button.dataset.kind);
            }, HOLD_FOR);
        }
    };

    const stop = () => {
        clearTimeout(timer);
        timer = null;
        button.classList.remove("holding");
    };

    button.addEventListener("pointerdown", event => event.button === 0 && start());

    for (const end of ["pointerup", "pointercancel", "pointerleave", "blur", "keyup"]) {
        button.addEventListener(end, stop);
    }

    button.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            start();
        }
    });

    button.addEventListener("contextmenu", event => event.preventDefault());
}

// Start

document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
        send();
        check();
        prepareLocation();
    }
});

if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
}

setInterval(check, CHECK_EVERY);
setInterval(send, RETRY_EVERY);
setInterval(refreshLogin, REFRESH_LOGIN_EVERY);

showCall(localStorage.getItem(PHONE));
setToken(token);
show();
send();
prepareLocation();
refreshLogin().finally(check);
