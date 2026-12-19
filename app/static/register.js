"use strict";
$("register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("register-button");
  if (button.disabled) { return; }
  setMessage("register-message", "", "");
  if ($("password").value !== $("confirm").value) {
    setMessage("register-message", "Passwords do not match", "error");
    return;
  }
  button.disabled = true;
  const result = await api("POST", "/api/register", {
    username: $("username").value,
    password: $("password").value,
  });
  if (result.status === 201) {
    window.location.href = "/shop";
    return;
  }
  setMessage("register-message", errorText(result), "error");
  button.disabled = false;
});
