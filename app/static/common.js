// Shared helpers for every page of the QA Shop.
"use strict";

const $ = (id) => document.getElementById(id);

async function api(method, path, body) {
  const options = { method, headers: {}, credentials: "same-origin" };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  try {
    const response = await fetch(path, options);
    let data = null;
    try { data = await response.json(); } catch (error) { data = null; }
    return { status: response.status, body: data };
  } catch (error) {
    return { status: 0, body: null };
  }
}

function errorText(result) {
  if (result.status === 0) { return "Could not reach the server"; }
  const detail = result.body && result.body.detail;
  return typeof detail === "string" ? detail : `Unexpected response (HTTP ${result.status})`;
}

function formatMoney(cents) {
  const whole = Math.trunc(cents / 100);
  const rest = String(cents % 100).padStart(2, "0");
  return `Rs. ${whole}.${rest}`;
}

function setMessage(id, text, state) {
  const element = $(id);
  element.textContent = text;
  element.dataset.state = state || "";
}

// Only paths on this site are allowed as a place to go after login.
function safeNext() {
  const next = new URLSearchParams(window.location.search).get("next");
  if (next && next.startsWith("/") && !next.startsWith("//") && !next.includes("\\")) {
    return next;
  }
  return null;
}

async function refreshBadge() {
  const badge = $("cart-count");
  if (!badge) { return; }
  const result = await api("GET", "/api/cart");
  if (result.status === 200) {
    badge.textContent = String(result.body.item_count);
  }
}

async function startPage() {
  const who = $("who");
  const result = await api("GET", "/api/me");
  if (result.status !== 200) {
    window.location.href = "/login";
    return false;
  }
  if (who) { who.textContent = result.body.username; }
  const logout = $("logout");
  if (logout) {
    logout.addEventListener("click", async () => {
      await api("POST", "/api/logout");
      window.location.href = "/login";
    });
  }
  await refreshBadge();
  return true;
}

function cell(row, text) {
  const td = document.createElement("td");
  td.textContent = text;
  row.appendChild(td);
  return td;
}
