import { getMessages } from "./locales.js";

const picker = document.querySelector("#language");
const button = document.querySelector("#check");
const result = document.querySelector(".connection-result");
const label = document.querySelector("#status-label");
const detail = document.querySelector("#status-detail");
const translated = document.querySelectorAll("[data-i18n]");
const localeKey = "wavecounter.locale";

function initialLocale() {
  let saved;
  try {
    saved = localStorage.getItem(localeKey);
  } catch {
    // Locale remains usable when browser storage is unavailable.
  }
  if (saved === "tr" || saved === "en") return saved;
  return navigator.language.toLowerCase().split("-")[0] === "tr" ? "tr" : "en";
}

let locale = initialLocale();
let state = "loading";
let activeCheck;

function renderStatus() {
  const [title, description] = getMessages(locale).status[state];
  label.textContent = title;
  detail.textContent = description;
  result.dataset.state = state;
  button.setAttribute("aria-disabled", String(state === "loading"));
}

function setState(next) {
  state = next;
  renderStatus();
}

function applyLocale() {
  document.documentElement.lang = locale;
  picker.value = locale;
  const messages = getMessages(locale);
  for (const element of translated) element.textContent = messages[element.dataset.i18n];
  renderStatus();
}

function showOffline() {
  activeCheck?.abort();
  activeCheck = undefined;
  setState("offline");
}

async function checkConnection() {
  if (!navigator.onLine) {
    showOffline();
    return;
  }
  if (activeCheck) return;

  const controller = new AbortController();
  activeCheck = controller;
  const timeout = window.setTimeout(() => controller.abort(), 5000);
  setState("loading");
  let outcome = "error";
  try {
    const response = await fetch("/api/v1/health/live", {
      cache: "no-store",
      redirect: "error",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    if (response.status >= 500) outcome = "unavailable";
    else if (response.ok && (await response.json())?.status === "live") outcome = "connected";
  } catch {
    outcome = navigator.onLine ? "error" : "offline";
  } finally {
    window.clearTimeout(timeout);
    if (activeCheck === controller) {
      activeCheck = undefined;
      setState(outcome);
    }
  }
}

picker.addEventListener("change", () => {
  locale = picker.value === "tr" ? "tr" : "en";
  try {
    localStorage.setItem(localeKey, locale);
  } catch {
    // Keep the current choice for this page.
  }
  applyLocale();
});
button.addEventListener("click", checkConnection);
window.addEventListener("offline", showOffline);
window.addEventListener("online", checkConnection);
applyLocale();
picker.closest(".language").hidden = false;
button.hidden = false;
void checkConnection();
