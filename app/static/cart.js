"use strict";

let renders = 0;  // counted on the table body so a test can wait for a re-draw

function render(cart) {
  const empty = cart.items.length === 0;
  $("empty-cart").hidden = !empty;
  $("cart-content").hidden = empty;
  $("cart-count").textContent = String(cart.item_count);

  const body = $("cart-body");
  body.replaceChildren();
  for (const item of cart.items) {
    const row = document.createElement("tr");
    row.dataset.testid = "cart-row";
    row.dataset.productId = String(item.product_id);
    const name = cell(row, item.name);
    name.dataset.testid = "cart-name";
    cell(row, formatMoney(item.unit_price_cents)).dataset.testid = "cart-unit-price";

    const quantityCell = document.createElement("td");
    const input = document.createElement("input");
    input.type = "number";
    input.min = "0";
    input.max = "10";
    input.value = String(item.quantity);
    input.dataset.testid = "cart-quantity";
    input.setAttribute("aria-label", `Quantity for ${item.name}`);
    quantityCell.appendChild(input);
    row.appendChild(quantityCell);

    cell(row, formatMoney(item.line_total_cents)).dataset.testid = "cart-line-total";

    const actions = document.createElement("td");
    const update = document.createElement("button");
    update.type = "button";
    update.className = "secondary";
    update.textContent = "Update";
    update.dataset.testid = "cart-update";
    update.addEventListener("click", () => changeQuantity(item, input.value));
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "secondary";
    remove.textContent = "Remove";
    remove.dataset.testid = "cart-remove";
    remove.addEventListener("click", () => removeItem(item));
    actions.append(update, " ", remove);
    row.appendChild(actions);
    body.appendChild(row);
  }

  renders += 1;
  body.dataset.renders = String(renders);
  $("subtotal").textContent = formatMoney(cart.subtotal_cents);
  $("discount").textContent = cart.discount_cents > 0 ? `- ${formatMoney(cart.discount_cents)}` : formatMoney(0);
  $("shipping").textContent = cart.shipping_cents === 0 ? "Free" : formatMoney(cart.shipping_cents);
  $("total").textContent = formatMoney(cart.total_cents);

  $("remove-code").hidden = !cart.code;
  if (cart.code_warning) {
    setMessage("code-message", cart.code_warning, "error");
  } else if (cart.code) {
    setMessage("code-message", `Code ${cart.code} applied`, "success");
  }
}

async function load() {
  const result = await api("GET", "/api/cart");
  if (result.status === 200) { render(result.body); }
}

async function changeQuantity(item, raw) {
  setMessage("cart-message", "", "");
  const quantity = Number(raw);
  if (raw.trim() === "" || !Number.isInteger(quantity)) {
    await load();   // put the real quantity back in the box
    setMessage("cart-message", "Quantity must be a whole number", "error");
    return;
  }
  const result = await api("PATCH", `/api/cart/items/${item.product_id}`, { quantity });
  if (result.status === 200) {
    render(result.body);
  } else {
    await load();   // the box must show what the cart really holds, not the rejected number
    setMessage("cart-message", errorText(result), "error");
  }
}

async function removeItem(item) {
  setMessage("cart-message", "", "");
  if (!window.confirm(`Remove ${item.name} from your cart?`)) { return; }
  const result = await api("DELETE", `/api/cart/items/${item.product_id}`);
  if (result.status === 200) {
    render(result.body);
    setMessage("cart-message", `Removed ${item.name}`, "success");
  } else {
    setMessage("cart-message", errorText(result), "error");
  }
}

$("code-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  setMessage("code-message", "", "");
  const result = await api("POST", "/api/cart/code", { code: $("code").value });
  if (result.status === 200) {
    $("code").value = "";
    render(result.body);
  } else {
    setMessage("code-message", errorText(result), "error");
  }
});

$("remove-code").addEventListener("click", async () => {
  setMessage("code-message", "", "");
  const result = await api("DELETE", "/api/cart/code");
  if (result.status === 200) {
    render(result.body);
    setMessage("code-message", "Code removed", "success");
  }
});

startPage().then((ok) => { if (ok) { load(); } });
