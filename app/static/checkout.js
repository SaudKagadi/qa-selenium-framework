"use strict";

async function load() {
  const result = await api("GET", "/api/cart");
  const empty = result.status !== 200 || result.body.items.length === 0;
  $("empty-cart").hidden = !empty;
  $("checkout-content").hidden = empty;
  if (!empty) { $("order-total").textContent = formatMoney(result.body.total_cents); }
}

$("checkout-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("place-order");
  if (button.disabled) { return; }
  setMessage("checkout-message", "", "");
  if (!$("terms").checked) {
    setMessage("checkout-message", "Please accept the terms and conditions", "error");
    return;
  }
  button.disabled = true;
  const result = await api("POST", "/api/checkout", {
    full_name: $("full-name").value,
    address: $("address").value,
    postcode: $("postcode").value,
    card_number: $("card").value,
  });
  if (result.status === 201) {
    window.location.href = `/confirmation?order=${result.body.order_id}`;
    return;
  }
  setMessage("checkout-message", errorText(result), "error");
  button.disabled = false;
});

startPage().then((ok) => { if (ok) { load(); } });
