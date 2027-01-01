"use strict";

const phoneTranslations = window.QUIZ_PHONE_TRANSLATIONS || {};
const siteTranslations = window.QUIZ_UI_TRANSLATIONS || {};
const supportedLanguages = ["en", "pl", "ja", "de", "es", "fr"];
let activeLanguage = localStorage.getItem("quiz-language") || "en";

function translate(key, values = {}) {
  const appDictionary = phoneTranslations[activeLanguage] || phoneTranslations.en || {};
  const siteDictionary = siteTranslations[activeLanguage] || siteTranslations.en || {};
  const englishApp = phoneTranslations.en || {};
  const englishSite = siteTranslations.en || {};
  let text = appDictionary[key] || siteDictionary[key] ||
    englishApp[key] || englishSite[key] || key;
  Object.entries(values).forEach(([name, value]) => {
    text = text.replaceAll(`{${name}}`, String(value));
  });
  return text;
}

function applyPhoneLanguage() {
  const selectedLanguage = localStorage.getItem("quiz-language") || "en";
  activeLanguage = supportedLanguages.includes(selectedLanguage)
    ? selectedLanguage
    : "en";
  document.documentElement.lang = activeLanguage;
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    element.textContent = translate(element.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => {
    element.placeholder = translate(element.dataset.i18nPlaceholder);
  });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((element) => {
    element.setAttribute(
      "aria-label",
      translate(element.dataset.i18nAriaLabel),
    );
  });
}

applyPhoneLanguage();
window.addEventListener("pageshow", () => {
  applyPhoneLanguage();
  updateDeviceBanner();
});
window.addEventListener("storage", (event) => {
  if (event.key === "quiz-language") {
    applyPhoneLanguage();
    updateDeviceBanner();
  }
});

const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const notice = document.getElementById("notice");
const profilesList = document.getElementById("profilesList");
const deviceBanner = document.getElementById("deviceBanner");
const phoneAppLink = document.getElementById("phoneAppLink");
const copyPhoneLink = document.getElementById("copyPhoneLink");
const canControlBots = document.body.dataset.botAccess === "true";
let installPrompt = null;
let currentProfiles = [];
let noticeTimer = null;
let moderationRedirecting = false;
let presenceErrorShown = false;
const shownAnnouncements = new Set();
let presenceClientId = localStorage.getItem("quiz-chat-client-id");
if (!presenceClientId) {
  presenceClientId = crypto.randomUUID
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  localStorage.setItem("quiz-chat-client-id", presenceClientId);
}

function showNotice(message, success = false) {
  notice.textContent = message;
  notice.classList.toggle("success", success);
  notice.hidden = false;
  window.clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { notice.hidden = true; }, 5000);
}

async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.method && options.method !== "GET") {
    headers.set("X-CSRF-Token", csrfToken);
  }
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const contentType = response.headers.get("Content-Type") || "";
  if (!contentType.includes("application/json")) {
    if (response.redirected || response.url.includes("/admin/login")) {
      throw new Error("Your sign-in expired. Sign in to Quiz Maker again.");
    }
    throw new Error(`Unexpected response (${response.status})`);
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || data.msg || `Request failed (${response.status})`);
  }
  return data;
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function showModerationFlash(notice) {
  if (moderationRedirecting) return;
  moderationRedirecting = true;
  document.getElementById("moderationFlashMessage").textContent = notice.message;
  document.getElementById("moderationFlashReason").textContent =
    `Reason: ${notice.reason}`;
  document.getElementById("moderationFlash").hidden = false;
  window.setTimeout(() => window.location.replace("/login"), 1800);
}

function showAnnouncements(announcements) {
  announcements.forEach((announcement) => {
    if (shownAnnouncements.has(announcement.id)) return;
    shownAnnouncements.add(announcement.id);
    const toast = makeElement("div", "announcement-toast", announcement.message);
    toast.setAttribute("role", "status");
    document.getElementById("announcementStack").appendChild(toast);
    const remaining = Math.max(0, announcement.expires_at * 1000 - Date.now());
    window.setTimeout(() => toast.remove(), remaining);
  });
}

async function refreshPlayerPresence() {
  try {
    const response = await fetch("/api/presence", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({
        client_id: presenceClientId,
        name: document.body.dataset.accountUsername,
      }),
    });
    const data = await response.json();
    if (data.moderation_flash) {
      showModerationFlash(data.moderation_flash);
      return;
    }
    if (response.status === 401) {
      window.location.replace("/login");
      return;
    }
    if (!response.ok) throw new Error(data.error || `Presence failed (${response.status})`);
    presenceErrorShown = false;
    showAnnouncements(data.announcements || []);
  } catch (error) {
    if (!presenceErrorShown) showNotice(error.message);
    presenceErrorShown = true;
  }
}

function renderMainStatus(status) {
  const dot = document.getElementById("mainStatusDot");
  const text = document.getElementById("mainStatus");
  const server = document.getElementById("mainServer");
  const username = document.getElementById("mainUsername");
  dot.classList.toggle("connected", Boolean(status.connected));
  dot.classList.toggle("connecting", Boolean(status.running && !status.connected));
  text.textContent = status.connected
    ? translate("phone_connected")
    : status.running ? translate("phone_connecting") : translate("phone_disconnected");
  server.textContent = status.server || translate("phone_server_not_configured");
  username.textContent = status.username
    ? `${translate("phone_bot_name")} ${status.username}`
    : "";
}

function profileCard(profile) {
  const card = makeElement("article", "profile-card");
  const head = makeElement("div", "profile-head");
  const identity = document.createElement("div");
  identity.append(
    makeElement("div", "profile-name", profile.username),
    makeElement("div", "profile-server", profile.server),
  );
  const state = makeElement("span", `profile-state ${profile.status}`, profile.status);
  head.append(identity, state);

  const walking = profile.walkingMode === "circle"
    ? `${translate("phone_walking_circle")}, ${translate("phone_circle_radius_short")} ${profile.walkRadius}, ${profile.walkIntervalSeconds}s`
    : profile.walkingMode === "micro"
      ? translate("phone_walking_micro")
      : translate("phone_walking_off");
  const meta = makeElement(
    "div",
    "profile-meta",
    translate("phone_walking_summary", {walking, players: profile.players}),
  );

  const actions = makeElement("div", "profile-actions");
  const toggle = makeElement(
    "button",
    profile.running ? "" : "start-button",
    profile.running ? translate("phone_stop_bot") : translate("phone_start_bot"),
  );
  toggle.type = "button";
  toggle.dataset.action = profile.running ? "stop" : "start";
  toggle.dataset.id = profile.id;
  const remove = makeElement("button", "remove-button", translate("phone_remove"));
  remove.type = "button";
  remove.dataset.action = "remove";
  remove.dataset.id = profile.id;
  remove.disabled = profile.running;
  actions.append(toggle, remove);

  const command = document.createElement("form");
  command.className = "profile-command";
  command.dataset.id = profile.id;
  const input = document.createElement("input");
  input.name = "command";
  input.maxLength = 256;
  input.placeholder = translate("phone_command_placeholder");
  input.setAttribute(
    "aria-label",
    translate("phone_command_for", {username: profile.username}),
  );
  input.disabled = !profile.connected;
  const send = makeElement("button", "", translate("phone_send"));
  send.type = "submit";
  send.disabled = !profile.connected;
  command.append(input, send);
  card.append(head, meta, actions, command);
  return card;
}

function renderProfiles(data) {
  currentProfiles = data.profiles || [];
  const active = (data.main.running ? 1 : 0) +
    currentProfiles.filter((profile) => profile.running).length;
  document.getElementById("capacity").textContent =
    translate("phone_active_bots", {active, maximum: data.maxBots});
  const submitButton = document.querySelector("#profileForm button[type=submit]");
  submitButton.disabled = currentProfiles.length >= data.maxBots - 1;
  profilesList.replaceChildren();

  if (!currentProfiles.length) {
    profilesList.append(makeElement("p", "muted-text", translate("phone_no_profiles")));
    return;
  }
  currentProfiles.forEach((profile) => profilesList.append(profileCard(profile)));
}

async function refreshBots(showErrors = true) {
  try {
    const data = await apiRequest("/afk-bot/api/bots");
    renderMainStatus(data.main);
    renderProfiles(data);
  } catch (error) {
    if (showErrors || /sign in|login expired/i.test(error.message)) showNotice(error.message);
  }
}

document.querySelectorAll("button.nav-button[data-page]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll("button.nav-button[data-page]").forEach((item) => item.classList.toggle("active", item === button));
    document.querySelectorAll(".page-section").forEach((page) => page.classList.toggle("active", page.id === button.dataset.page));
    if (button.dataset.page === "botsPage") refreshBots();
  });
});

if (canControlBots) {
document.getElementById("refreshButton").addEventListener("click", () => refreshBots());

document.getElementById("walkingInput").addEventListener("change", (event) => {
  document.getElementById("circleFields").hidden = event.currentTarget.value !== "circle";
});

document.getElementById("profileForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const body = {
    username: form.elements.username.value.trim(),
    server: form.elements.server.value.trim(),
    password: form.elements.password.value,
    walkingMode: form.elements.walkingMode.value,
    walkRadius: Number(form.elements.walkRadius.value),
    walkIntervalSeconds: Number(form.elements.walkIntervalSeconds.value),
  };
  try {
    await apiRequest("/afk-bot/api/bots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    form.reset();
    document.getElementById("circleFields").hidden = true;
    showNotice("Profile saved offline. Start it when you’re ready.", true);
    await refreshBots(false);
  } catch (error) {
    showNotice(error.message);
  }
});

profilesList.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const { action, id } = button.dataset;
  if (action === "remove" && !window.confirm("Remove this saved bot profile?")) return;
  button.disabled = true;
  try {
    const method = action === "remove" ? "DELETE" : "POST";
    const suffix = action === "remove" ? "" : `/${action}`;
    await apiRequest(`/afk-bot/api/bots/${id}${suffix}`, { method });
    showNotice(action === "remove" ? "Profile removed." : `Bot ${action} requested.`, true);
    await refreshBots(false);
  } catch (error) {
    showNotice(error.message);
    await refreshBots(false);
  }
});

profilesList.addEventListener("submit", async (event) => {
  if (!event.target.matches(".profile-command")) return;
  event.preventDefault();
  const form = event.target;
  const command = form.elements.command.value.trim();
  if (!command) return;
  try {
    await apiRequest(`/afk-bot/api/bots/${form.dataset.id}/command`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command }),
    });
    form.reset();
    showNotice("Message sent.", true);
  } catch (error) {
    showNotice(error.message);
  }
});
}

const installButton = document.getElementById("installButton");
function isPhoneDevice() {
  const userAgentData = navigator.userAgentData;
  const userAgentPhone = userAgentData
    ? userAgentData.mobile
    : /Android|iPhone|iPod|IEMobile|Windows Phone/i.test(navigator.userAgent);
  const compactTouch = window.matchMedia(
    "(max-width: 720px) and (pointer: coarse)",
  ).matches;
  return Boolean(userAgentPhone || compactTouch);
}

function updateDeviceBanner() {
  const phone = isPhoneDevice();
  const installed = window.matchMedia("(display-mode: standalone)").matches ||
    navigator.standalone === true;
  document.body.classList.toggle("phone-device", phone);
  deviceBanner.classList.toggle("phone-detected", phone);
  document.getElementById("deviceIcon").textContent = phone ? "▯" : "▣";
  document.getElementById("deviceTitle").textContent = installed
    ? translate("phone_installed")
    : phone ? translate("phone_detected") : translate("phone_desktop_detected");
  document.getElementById("deviceMessage").textContent = installed
    ? translate("phone_installed_message")
    : phone
      ? translate("phone_detected_message")
      : translate("phone_desktop_message");
  phoneAppLink.value = new URL("/phone-app/", window.location.href).href;
  if (phone && !installed && !installPrompt) installButton.hidden = false;
}

async function sharePhoneLink() {
  const url = phoneAppLink.value;
  if (isPhoneDevice() && typeof navigator.share === "function") {
    try {
      await navigator.share({ title: "Quiz Maker Phone App", url });
      return;
    } catch (error) {
      if (error.name === "AbortError") return;
      showNotice("Could not open the share menu. Copy the link below instead.");
    }
  }
  if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
    phoneAppLink.focus();
    phoneAppLink.select();
    showNotice("Select and copy the phone app link shown above.");
    return;
  }
  try {
    await navigator.clipboard.writeText(url);
    showNotice("Phone app link copied.", true);
  } catch (error) {
    phoneAppLink.focus();
    phoneAppLink.select();
    showNotice(`Could not copy the link. Select it manually. ${error.message}`);
  }
}

copyPhoneLink.addEventListener("click", sharePhoneLink);
window.addEventListener("resize", updateDeviceBanner);
updateDeviceBanner();
refreshPlayerPresence();
window.setInterval(refreshPlayerPresence, 5000);

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  installPrompt = event;
  installButton.hidden = false;
});

installButton.addEventListener("click", async () => {
  if (!installPrompt) {
    const isAppleMobile = /iPhone|iPad|iPod/i.test(navigator.userAgent);
    showNotice(isAppleMobile
      ? "In Safari, tap Share, then Add to Home Screen."
      : "Open your browser menu and choose Install app or Add to Home Screen.");
    return;
  }
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null;
  installButton.hidden = true;
});

window.addEventListener("appinstalled", updateDeviceBanner);

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/phone-app/service-worker.js", { scope: "/" })
    .catch(() => showNotice("Could not register the phone app. You can still use it in your browser."));
}

if (canControlBots) {
const activityLog = document.getElementById("activityLog");
function addActivityLine(message) {
  const line = makeElement("p", "activity-line", message);
  if (/error|fatal|failed|kicked/i.test(message)) line.classList.add("error");
  else if (/success|spawned|connected/i.test(message)) line.classList.add("success");
  else if (/warning|reconnect|stopped/i.test(message)) line.classList.add("warning");
  activityLog.append(line);
  while (activityLog.children.length > 50) activityLog.firstElementChild.remove();
  activityLog.scrollTop = activityLog.scrollHeight;
}

const events = new EventSource("/afk-bot/api/events");
events.onmessage = (event) => {
  try {
    const data = JSON.parse(event.data);
    if (data.type === "snapshot") {
      activityLog.replaceChildren();
      data.lines.slice(-25).forEach(addActivityLine);
    } else if (data.message) {
      addActivityLine(data.message);
    }
  } catch {
    addActivityLine("Received an unreadable bot log update.");
  }
};
events.onerror = () => {
  if (!activityLog.children.length) {
    activityLog.replaceChildren(makeElement("p", "muted-text", "Live log unavailable; bot status still refreshes."));
  }
};

refreshBots();
window.setInterval(() => {
  const profileForm = document.getElementById("profileForm");
  if (!profileForm.contains(document.activeElement) &&
      !profilesList.contains(document.activeElement)) {
    refreshBots(false);
  }
}, 5000);
}
