"use strict";
$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("login-button");
  if (button.disabled) { return; }
  button.disabled = true;
  setMessage("login-message", "", "");
  const result = await api("POST", "/api/login", {
    username: $("username").value,
    password: $("password").value,
  });
  if (result.status === 200) {
    window.location.href = safeNext() || "/shop";
    return;
  }
  setMessage("login-message", errorText(result), "error");
  button.disabled = false;
});
