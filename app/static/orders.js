"use strict";

async function load() {
  const result = await api("GET", "/api/orders");
  if (result.status !== 200) { return; }
  const orders = result.body.items;
  $("no-orders").hidden = orders.length !== 0;
  $("orders-table").hidden = orders.length === 0;
  const body = $("orders-body");
  body.replaceChildren();
  for (const order of orders) {
    const row = document.createElement("tr");
    row.dataset.testid = "order-row";
    row.dataset.orderId = String(order.id);
    cell(row, `#${order.id}`).dataset.testid = "order-number";
    const units = order.items.reduce((sum, item) => sum + item.quantity, 0);
    cell(row, String(units)).dataset.testid = "order-units";
    cell(row, formatMoney(order.total_cents)).dataset.testid = "order-total";
    const link = document.createElement("a");
    link.href = `/confirmation?order=${order.id}`;
    link.textContent = "View";
    const td = document.createElement("td");
    td.appendChild(link);
    row.appendChild(td);
    body.appendChild(row);
  }
}

startPage().then((ok) => { if (ok) { load(); } });
