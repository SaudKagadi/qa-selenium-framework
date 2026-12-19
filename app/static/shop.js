"use strict";

const LOW_STOCK_FROM = 5;
let renders = 0;  // counted on the list element so a test can wait for a re-draw

function stockLabel(stock) {
  if (stock === 0) { return { text: "Out of stock", css: "out" }; }
  if (stock <= LOW_STOCK_FROM) { return { text: `Only ${stock} left`, css: "low" }; }
  return { text: "In stock", css: "" };
}

function addLine(parent, className, testId, text) {
  const element = document.createElement(className.tag);
  if (className.css) { element.className = className.css; }
  element.dataset.testid = testId;
  element.textContent = text;
  parent.appendChild(element);
  return element;
}

function renderProducts(items, query) {
  const list = $("product-list");
  list.replaceChildren();
  for (const product of items) {
    const li = document.createElement("li");
    li.dataset.testid = "product-card";
    li.dataset.productId = String(product.id);
    addLine(li, { tag: "h3" }, "product-name", product.name);
    addLine(li, { tag: "span", css: "cat" }, "product-category", product.category);
    addLine(li, { tag: "span", css: "price" }, "product-price", formatMoney(product.price_cents));
    const label = stockLabel(product.stock);
    addLine(li, { tag: "span", css: `stock ${label.css}` }, "stock-label", label.text);
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Add to cart";
    button.dataset.testid = "add-to-cart";
    button.disabled = product.stock === 0;
    button.addEventListener("click", () => addToCart(product, button));
    li.appendChild(button);
    list.appendChild(li);
  }
  renders += 1;
  list.dataset.renders = String(renders);
  const noResults = $("no-results");
  noResults.hidden = items.length !== 0;
  noResults.textContent = items.length === 0 ? `No products match "${query}"` : "";
  $("result-count").textContent = items.length === 1 ? "1 product" : `${items.length} products`;
}

async function loadProducts() {
  const query = $("search").value;
  const params = new URLSearchParams({ q: query.trim(), sort: $("sort").value });
  const result = await api("GET", `/api/products?${params}`);
  if (result.status !== 200) {
    setMessage("shop-message", errorText(result), "error");
    return;
  }
  renderProducts(result.body.items, query.trim());
}

async function addToCart(product, button) {
  button.disabled = true;
  setMessage("shop-message", "", "");
  const result = await api("POST", "/api/cart/items", { product_id: product.id, quantity: 1 });
  if (result.status === 200) {
    setMessage("shop-message", `Added ${product.name} to your cart`, "success");
    $("cart-count").textContent = String(result.body.item_count);
  } else {
    setMessage("shop-message", errorText(result), "error");
  }
  button.disabled = product.stock === 0;
}

$("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  loadProducts();
});
$("sort").addEventListener("change", loadProducts);

startPage().then((ok) => { if (ok) { loadProducts(); } });
