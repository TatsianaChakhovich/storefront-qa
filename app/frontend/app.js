// Shared code for every page: API calls, cart id, money formatting, header.
// Each page sets <body data-page="..."> and gets its own init function below.
(function () {
  const API = (window.STORE_CONFIG && window.STORE_CONFIG.apiBase) || "";
  const $ = (selector, root = document) => root.querySelector(selector);

  // ---------------------------------------------------------------- helpers
  function money(cents) {
    return "$" + (cents / 100).toFixed(2);
  }

  function cartId() {
    let id = localStorage.getItem("cartId");
    if (!id) {
      id = crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + "-cart";
      localStorage.setItem("cartId", id);
    }
    return id;
  }

  function param(name) {
    return new URLSearchParams(window.location.search).get(name);
  }

  async function api(method, path, body) {
    const response = await fetch(API + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) {
      const error = new Error((data && data.message) || "Request failed");
      error.code = data && data.error;
      throw error;
    }
    return data;
  }

  function showMessage(text) {
    const box = $("[data-testid=message]");
    if (box) box.textContent = text || "";
  }

  function renderTotals(cart) {
    $("[data-testid=subtotal]").textContent = money(cart.subtotal_cents);
    $("[data-testid=discount]").textContent = money(cart.discount_cents);
    $("[data-testid=shipping]").textContent =
      cart.shipping_cents === 0 && cart.subtotal_cents > 0 ? "Free" : money(cart.shipping_cents);
    $("[data-testid=total]").textContent = money(cart.total_cents);
  }

  async function updateBadge(cart) {
    const data = cart || (await api("GET", `/api/carts/${cartId()}`));
    $("[data-testid=cart-count]").textContent = data.item_count;
    return data;
  }

  // ---------------------------------------------------------------- pages
  async function initCatalog() {
    const { products } = await api("GET", "/api/products");
    const list = $("[data-testid=product-list]");
    for (const product of products) {
      const card = document.createElement("article");
      card.className = "product";
      card.dataset.testid = "product-card";
      card.innerHTML = `
        <h2 data-testid="product-name"><a data-testid="product-link"></a></h2>
        <span class="price" data-testid="product-price">${money(product.price_cents)}</span>
        <span class="stock" data-testid="product-stock">${product.stock} in stock</span>`;
      const link = $("[data-testid=product-link]", card);
      link.textContent = product.name;
      link.href = `product.html?id=${encodeURIComponent(product.id)}`;
      list.appendChild(card);
    }
    await updateBadge();
  }

  async function initProduct() {
    const id = param("id");
    let product;
    try {
      product = await api("GET", `/api/products/${encodeURIComponent(id || "")}`);
    } catch (error) {
      $("[data-testid=product-detail]").hidden = true;
      $("[data-testid=not-found]").hidden = false;
      await updateBadge();
      return;
    }
    $("[data-testid=product-name]").textContent = product.name;
    $("[data-testid=product-description]").textContent = product.description;
    $("[data-testid=product-price]").textContent = money(product.price_cents);
    $("[data-testid=product-stock]").textContent = `${product.stock} in stock`;
    document.title = `${product.name} | Storefront`;

    const cart = await updateBadge();
    const inCart = cart.lines.find((l) => l.product_id === product.id);

    $("[data-testid=add-form]").addEventListener("submit", async (event) => {
      event.preventDefault();
      showMessage("");
      const quantity = Number($("[data-testid=quantity]").value);
      const current = await api("GET", `/api/carts/${cartId()}`);
      const existing = current.lines.find((l) => l.product_id === product.id);
      try {
        const updated = await api("PUT", `/api/carts/${cartId()}/items/${product.id}`, {
          quantity: (existing ? existing.quantity : 0) + quantity,
        });
        await updateBadge(updated);
        $("[data-testid=added-note]").hidden = false;
        $("[data-testid=in-cart]").textContent = updated.lines.find((l) => l.product_id === product.id).quantity;
      } catch (error) {
        showMessage(error.message);
      }
    });
    $("[data-testid=in-cart]").textContent = inCart ? inCart.quantity : 0;
  }

  async function initCart() {
    async function render(cart) {
      await updateBadge(cart);
      const lines = $("[data-testid=cart-lines]");
      lines.innerHTML = "";
      $("[data-testid=empty-cart]").hidden = cart.lines.length > 0;
      $("[data-testid=go-to-checkout]").hidden = cart.lines.length === 0;
      for (const line of cart.lines) {
        const row = document.createElement("div");
        row.className = "cart-line";
        row.dataset.testid = "cart-line";
        row.innerHTML = `
          <a data-testid="cart-line-name"></a>
          <input type="number" min="0" max="10" aria-label="Quantity" data-testid="cart-line-quantity" value="${line.quantity}">
          <span data-testid="cart-line-total">${money(line.line_total_cents)}</span>
          <button type="button" class="secondary" data-testid="cart-line-remove" aria-label="Remove">Remove</button>`;
        const name = $("[data-testid=cart-line-name]", row);
        name.textContent = line.name;
        name.href = `product.html?id=${encodeURIComponent(line.product_id)}`;
        $("[data-testid=cart-line-quantity]", row).addEventListener("change", (e) =>
          setQuantity(line.product_id, Number(e.target.value))
        );
        $("[data-testid=cart-line-remove]", row).addEventListener("click", () => remove(line.product_id));
        lines.appendChild(row);
      }
      renderTotals(cart);
    }

    async function setQuantity(productId, quantity) {
      showMessage("");
      try {
        await render(await api("PUT", `/api/carts/${cartId()}/items/${productId}`, { quantity }));
      } catch (error) {
        showMessage(error.message);
        await render(await api("GET", `/api/carts/${cartId()}`));
      }
    }

    async function remove(productId) {
      showMessage("");
      await render(await api("DELETE", `/api/carts/${cartId()}/items/${productId}`));
    }

    await render(await api("GET", `/api/carts/${cartId()}`));
  }

  async function initCheckout() {
    const cart = await updateBadge();
    if (!cart.lines.length) {
      $("[data-testid=checkout-form]").hidden = true;
      $("[data-testid=empty-cart]").hidden = false;
    }
    const summary = $("[data-testid=summary-lines]");
    for (const line of cart.lines) {
      const li = document.createElement("li");
      li.dataset.testid = "summary-line";
      li.textContent = `${line.quantity} × ${line.name}: ${money(line.line_total_cents)}`;
      summary.appendChild(li);
    }
    renderTotals(cart);

    $("[data-testid=checkout-form]").addEventListener("submit", async (event) => {
      event.preventDefault();
      showMessage("");
      const form = event.target;
      const button = $("[data-testid=place-order]");
      button.disabled = true;
      try {
        const order = await api("POST", `/api/carts/${cartId()}/checkout`, {
          email: form.email.value.trim(),
          discountCode: form.discountCode.value.trim() || null,
        });
        window.location.href = `order.html?id=${encodeURIComponent(order.id)}`;
      } catch (error) {
        showMessage(error.message);
        button.disabled = false;
      }
    });
  }

  async function initOrder() {
    await updateBadge();
    try {
      const order = await api("GET", `/api/orders/${encodeURIComponent(param("id") || "")}`);
      $("[data-testid=order-id]").textContent = order.id;
      $("[data-testid=order-email]").textContent = order.email;
      const list = $("[data-testid=order-lines]");
      for (const line of order.lines) {
        const li = document.createElement("li");
        li.dataset.testid = "order-line";
        li.textContent = `${line.quantity} × ${line.name}: ${money(line.line_total_cents)}`;
        list.appendChild(li);
      }
      renderTotals(order);
    } catch (error) {
      $("[data-testid=order-confirmation]").hidden = true;
      $("[data-testid=not-found]").hidden = false;
    }
  }

  // ---------------------------------------------------------------- start
  const pages = {
    catalog: initCatalog,
    product: initProduct,
    cart: initCart,
    checkout: initCheckout,
    order: initOrder,
  };

  (pages[document.body.dataset.page] || initCatalog)().catch(() =>
    showMessage("Could not load the store. Please try again.")
  );
})();
