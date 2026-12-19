"use strict";

async function load() {
  const raw = new URLSearchParams(window.location.search).get("order");
  if (!/^\d+$/.test(raw || "")) {
    setMessage("confirmation-message", "Order not found", "error");
    return;
  }
  const result = await api("GET", `/api/orders/${raw}`);
  if (result.status !== 200) {
    setMessage("confirmation-message", errorText(result), "error");
    return;
  }
  const order = result.body;
  $("heading").textContent = "Thank you for your order";
  $("order-number").textContent = `#${order.id}`;
  $("ship-to").textContent = `${order.full_name}, ${order.address}, ${order.postcode}`;
  const body = $("items-body");
  body.replaceChildren();
  for (const item of order.items) {
    const row = document.createElement("tr");
    row.dataset.testid = "confirmation-item";
    cell(row, item.name);
    cell(row, String(item.quantity));
    cell(row, formatMoney(item.unit_price_cents));
    body.appendChild(row);
  }
  $("subtotal").textContent = formatMoney(order.subtotal_cents);
  $("discount").textContent = order.discount_cents > 0 ? `- ${formatMoney(order.discount_cents)}` : formatMoney(0);
  $("shipping").textContent = order.shipping_cents === 0 ? "Free" : formatMoney(order.shipping_cents);
  $("total").textContent = formatMoney(order.total_cents);
  $("order-details").hidden = false;
}

startPage().then((ok) => { if (ok) { load(); } });
