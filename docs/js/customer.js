/* FoodFlow customer app logic. Works with the live API when available; falls back to seed data in demo mode. */
(function () {
  "use strict";

  var store = window.FoodFlowStore;
  var api = window.FoodFlowApi;
  var seed = window.FOODFLOW_SEED || { restaurants: [], menuItems: [], sampleOrders: [] };
  var TRACK_STEPS = ["Placed", "Payment confirmed", "Accepted", "Preparing", "Ready", "Assigned", "Picked up", "Delivered"];
  var STATUS_TO_STEP = { PLACED: 0, PAYMENT_CONFIRMED: 1, ACCEPTED: 2, PREPARING: 3, READY: 4, ASSIGNED: 5, PICKED_UP: 6, OUT_FOR_DELIVERY: 6, DELIVERED: 7, CANCELLED: 0 };

  var state = {
    demo: false, restaurants: [], menuItems: [],
    currentRestaurantId: null, cuisine: "", vegOnly: false, ratingOnly: false,
    sort: "rating", query: "", category: "",
    coupon: "", couponApplied: "", selectedAddressId: null,
    paymentMethod: "UPI", addresses: [], orders: [], trackingOrderId: null
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function $(id) { return document.getElementById(id); }
  function money(n) { return store.money(n); }
  function offlineNote(msg) {
    return '<div class="offline-note">' + esc(msg || "Backend offline \u2014 showing sample data.") + "</div>";
  }
  function showToast(msg) {
    var el = $("toast");
    if (!el) { return; }
    el.textContent = msg;
    el.classList.remove("hidden");
    setTimeout(function () { el.classList.add("hidden"); }, 3200);
  }

  function updateDemoBadges() {
    document.querySelectorAll("[data-sample-badge]").forEach(function (el) {
      el.classList.toggle("hidden", !state.demo);
    });
    var note = $("demo-note");
    if (note) { note.classList.toggle("hidden", !state.demo); }
    var cartBadge = $("cart-sample-badge");
    if (cartBadge) { cartBadge.classList.toggle("hidden", !state.demo); }
  }

  function showSection(name) {
    document.querySelectorAll("[data-section]").forEach(function (sec) {
      sec.classList.toggle("hidden", sec.getAttribute("data-section") !== name);
    });
    document.querySelectorAll(".nav-links button").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === name);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (name === "orders") { renderOrders(); }
    if (name === "tracking") { renderTracking(); }
    if (name === "profile") { renderProfile(); }
    if (name === "checkout") { renderCheckout(); }
  }

  function dishById(id) {
    var found = null;
    state.menuItems.forEach(function (m) { if (String(m.id) === String(id)) { found = m; } });
    return found;
  }
  function restaurantById(id) {
    var found = null;
    state.restaurants.forEach(function (r) { if (String(r.id) === String(id)) { found = r; } });
    return found;
  }
  function menuForRestaurant(rid) {
    return state.menuItems.filter(function (m) { return String(m.restaurant_id) === String(rid); });
  }

  function filteredRestaurants() {
    var q = state.query.trim().toLowerCase();
    var list = state.restaurants.filter(function (r) {
      if (state.cuisine && r.cuisine !== state.cuisine) { return false; }
      if (state.ratingOnly && Number(r.rating) < 4.0) { return false; }
      if (state.category && r.cuisine !== state.category && !(state.category === "Biryani" && r.cuisine === "Biryani")) { return false; }
      if (q && (r.name + " " + r.cuisine + " " + r.area).toLowerCase().indexOf(q) === -1) { return false; }
      if (state.vegOnly) {
        var hasVeg = menuForRestaurant(r.id).some(function (m) { return m.veg; });
        if (!hasVeg) { return false; }
      }
      return true;
    });
    list.sort(function (a, b) {
      if (state.sort === "delivery") { return a.delivery_time_min - b.delivery_time_min; }
      if (state.sort === "cost") { return a.cost_for_two - b.cost_for_two; }
      return b.rating - a.rating;
    });
    return list;
  }

  function restaurantCard(r) {
    return '<article class="card" data-restaurant-card="' + esc(r.id) + '">' +
      '<img class="card-img" src="' + esc(r.image) + '" alt="' + esc(r.name) + '" loading="lazy">' +
      '<div class="card-body"><h3 class="card-title">' + esc(r.name) + '</h3>' +
      '<div class="card-meta"><span class="rating">' + esc(r.rating) + ' &#9733;</span><span>' + esc(r.delivery_time_min) + ' min</span><span>' + esc(r.cuisine) + '</span></div>' +
      '<p class="muted">' + esc(r.area) + ' &middot; ' + money(r.cost_for_two) + ' for two</p>' +
      (r.offer ? '<p class="offer">' + esc(r.offer) + '</p>' : '') +
      '<button class="btn btn-small" data-view-menu="' + esc(r.id) + '">View menu</button></div></article>';
  }

  function dishCard(m) {
    var vegClass = m.veg ? "veg-dot" : "nonveg-dot";
    var vegLabel = m.veg ? "VEG" : "NON-VEG";
    var disabled = !m.available;
    var opts = "";
    (m.options || []).forEach(function (opt, idx) {
      opts += '<label class="small" style="display:block;margin:6px 0 2px">' + esc(opt.name) +
        (opt.price ? " (+" + money(opt.price) + ")" : "") + '</label>' +
        '<select data-dish-option="' + esc(m.id) + ':' + idx + '" style="padding:7px 9px;font-size:13px">' +
        opt.choices.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join("") + '</select>';
    });
    return '<article class="card ' + (disabled ? "unavailable" : "") + '"><div class="card-body">' +
      '<div class="dish-row"><div style="flex:1"><span class="' + vegClass + '">' + vegLabel + '</span>' +
      '<h3 class="card-title" style="margin-top:6px">' + esc(m.name) + '</h3>' +
      '<p class="muted">' + esc(m.description || "") + '</p>' +
      '<p class="price">' + money(m.price) + '</p>' +
      (disabled ? '<p class="unavailable-label">Currently unavailable</p>' : opts) +
      '</div><img src="' + esc(m.image) + '" alt="' + esc(m.name) + '" loading="lazy"></div>' +
      '<div style="margin-top:12px"><button class="btn btn-small" data-add-dish="' + esc(m.id) + '" ' + (disabled ? "disabled" : "") + '>Add to cart</button></div>' +
      '</div></article>';
  }

  function renderHome() {
    var popular = $("popular-grid");
    if (popular) {
      popular.innerHTML = state.restaurants.slice(0, 6).map(restaurantCard).join("") || '<p class="muted">No restaurants found.</p>';
    }
    var rec = $("recommended-grid");
    if (rec) {
      rec.innerHTML = state.menuItems.slice(0, 6).map(dishCard).join("") || "";
    }
    bindCards();
  }

  function renderRestaurantList() {
    var grid = $("restaurant-grid");
    if (!grid) { return; }
    var list = filteredRestaurants();
    grid.innerHTML = list.length ? list.map(restaurantCard).join("") : '<p class="muted">No restaurants match these filters. Try clearing the search or filters.</p>';
    var dishResults = $("dish-results");
    if (dishResults) {
      var q = state.query.trim().toLowerCase();
      if (q) {
        var dishes = state.menuItems.filter(function (m) { return (m.name + " " + (m.description || "")).toLowerCase().indexOf(q) !== -1; });
        dishResults.innerHTML = '<h3>Dishes matching "' + esc(state.query) + '" (' + dishes.length + ')</h3><div class="grid-3" style="margin-top:12px">' + dishes.map(dishCard).join("") + '</div>';
      } else { dishResults.innerHTML = ""; }
    }
    bindCards();
  }

  function renderMenu() {
    var r = restaurantById(state.currentRestaurantId);
    var wrap = $("menu-wrap");
    if (!wrap) { return; }
    if (!r) { wrap.innerHTML = '<p class="muted">Choose a restaurant to see its menu.</p>'; return; }
    var items = menuForRestaurant(r.id);
    var vegFilter = state.vegOnly;
    var shown = vegFilter ? items.filter(function (m) { return m.veg; }) : items;
    wrap.innerHTML = '<div class="card" style="margin-bottom:18px"><img class="card-img" src="' + esc(r.image) + '" alt="' + esc(r.name) + '">' +
      '<div class="card-body"><h2>' + esc(r.name) + '</h2><p class="muted">' + esc(r.cuisine) + ' &middot; ' + esc(r.area) + ' &middot; ' + esc(r.delivery_time_min) + ' min &middot; ' + money(r.cost_for_two) + ' for two</p>' +
      '<p><span class="rating">' + esc(r.rating) + ' &#9733;</span> ' + (r.offer ? '<span class="offer">' + esc(r.offer) + '</span>' : '') + '</p>' +
      '<label style="font-weight:600;font-size:14px"><input type="checkbox" id="menu-veg-only" style="width:auto" ' + (vegFilter ? "checked" : "") + '> Veg only</label></div></div>' +
      '<div class="grid-2">' + (shown.length ? shown.map(dishCard).join("") : '<p class="muted">No veg dishes here.</p>') + '</div>';
    var vegBox = $("menu-veg-only");
    if (vegBox) { vegBox.addEventListener("change", function () { state.vegOnly = vegBox.checked; renderMenu(); }); }
    bindCards();
  }

  function bindCards() {
    document.querySelectorAll("[data-view-menu]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.currentRestaurantId = btn.getAttribute("data-view-menu");
        renderMenu();
        showSection("menu");
      });
    });
    document.querySelectorAll("[data-add-dish]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var m = dishById(btn.getAttribute("data-add-dish"));
        if (!m || !m.available) { return; }
        var options = {};
        var extra = 0;
        (m.options || []).forEach(function (opt, idx) {
          var sel = document.querySelector('[data-dish-option="' + m.id + ':' + idx + '"]');
          if (sel) {
            options[opt.name] = sel.value;
            if (opt.price && sel.value === "Yes") { extra += opt.price; }
          }
        });
        var cartItem = { id: m.id, name: m.name, price: m.price + extra, image: m.image, restaurant_id: m.restaurant_id, restaurant_name: m.restaurant_name, veg: m.veg };
        store.addToCart(cartItem, 1, options);
        updateCartUI();
        showToast(m.name + " added to cart");
        openDrawer();
      });
    });
  }

  function cartKeyOf(entry) { return String(entry.id) + "|" + JSON.stringify(entry.options || {}); }

  function renderCart() {
    var body = $("cart-items");
    if (!body) { return; }
    var cart = store.getCart();
    if (!cart.length) {
      body.innerHTML = '<p class="muted">Your cart is empty. Add dishes from a restaurant menu.</p>';
    } else {
      body.innerHTML = cart.map(function (entry) {
        var key = cartKeyOf(entry);
        var optText = Object.keys(entry.options || {}).map(function (k) { return esc(k) + ": " + esc(entry.options[k]); }).join(", ");
        return '<div class="cart-item"><img src="' + esc(entry.image || "") + '" alt="' + esc(entry.name) + '">' +
          '<div style="flex:1"><strong>' + esc(entry.name) + '</strong><div class="small muted">' + esc(entry.restaurant_name || "") + (optText ? " &middot; " + optText : "") + '</div>' +
          '<div class="price">' + money(entry.price * entry.qty) + '</div></div>' +
          '<div class="qty-control"><button data-cart-dec="' + esc(key) + '" aria-label="Decrease quantity">-</button><span>' + entry.qty + '</span><button data-cart-inc="' + esc(key) + '" aria-label="Increase quantity">+</button></div>' +
          '<button class="btn btn-secondary btn-small" data-cart-remove="' + esc(key) + '">Remove</button></div>';
      }).join("");
    }
    document.querySelectorAll("[data-cart-inc]").forEach(function (b) {
      b.addEventListener("click", function () {
        var key = b.getAttribute("data-cart-inc");
        var entry = store.getCart().filter(function (e) { return cartKeyOf(e) === key; })[0];
        if (entry) { store.setQty(key, entry.qty + 1); updateCartUI(); }
      });
    });
    document.querySelectorAll("[data-cart-dec]").forEach(function (b) {
      b.addEventListener("click", function () {
        var key = b.getAttribute("data-cart-dec");
        var entry = store.getCart().filter(function (e) { return cartKeyOf(e) === key; })[0];
        if (entry) { store.setQty(key, entry.qty - 1); updateCartUI(); }
      });
    });
    document.querySelectorAll("[data-cart-remove]").forEach(function (b) {
      b.addEventListener("click", function () { store.removeFromCart(b.getAttribute("data-cart-remove")); updateCartUI(); });
    });
    renderBill();
  }

  function renderBill() {
    var subtotal = store.cartSubtotal();
    var bill = store.billDetails(subtotal, state.couponApplied);
    var box = $("bill-box");
    if (!box) { return; }
    box.innerHTML =
      '<div class="bill-row"><span>Subtotal</span><span>' + money(bill.subtotal) + '</span></div>' +
      '<div class="bill-row"><span>Discount' + (state.couponApplied ? ' (' + esc(state.couponApplied) + ')' : '') + '</span><span>-' + money(bill.discount) + '</span></div>' +
      '<div class="bill-row"><span>GST (5%)</span><span>' + money(bill.gst) + '</span></div>' +
      '<div class="bill-row"><span>Delivery fee' + (bill.deliveryFee === 0 && bill.subtotal > 0 ? ' (free above \u20B9499)' : '') + '</span><span>' + (bill.deliveryFee === 0 ? "Free" : money(bill.deliveryFee)) + '</span></div>' +
      '<div class="bill-row total"><span>Total</span><span>' + money(bill.total) + '</span></div>';
    var couponMsg = $("coupon-msg");
    if (couponMsg) {
      couponMsg.textContent = state.couponApplied ? ("Coupon " + state.couponApplied + " applied: " + money(bill.discount) + " off.") : "";
    }
  }

  function updateCartUI() {
    var badge = $("cart-count");
    if (badge) { badge.textContent = String(store.cartCount()); }
    renderCart();
  }

  function openDrawer() {
    $("cart-drawer").classList.add("open");
    $("drawer-overlay").classList.add("open");
  }
  function closeDrawer() {
    $("cart-drawer").classList.remove("open");
    $("drawer-overlay").classList.remove("open");
  }

  function applyCoupon() {
    var input = $("coupon-input");
    var code = (input.value || "").trim().toUpperCase();
    if (!code) { state.couponApplied = ""; renderBill(); return; }
    if (code !== "FRESH50" && code !== "WELCOME100") {
      showToast("Coupon not recognised. Try FRESH50 or WELCOME100.");
      return;
    }
    var bill = store.billDetails(store.cartSubtotal(), code);
    if (code === "WELCOME100" && store.cartSubtotal() <= 299) {
      showToast("WELCOME100 needs an order above \u20B9299.");
      return;
    }
    state.couponApplied = code;
    renderBill();
    showToast("Coupon " + code + " applied: " + money(bill.discount) + " off.");
  }

  function defaultAddresses() {
    return [
      { id: "a1", label: "Home", line: "12, 100 Ft Road, Indiranagar", city: "Bengaluru", pincode: "560038" },
      { id: "a2", label: "Work", line: "Manyata Tech Park, Nagawara", city: "Bengaluru", pincode: "560045" }
    ];
  }

  async function loadAddresses() {
    if (!state.demo) {
      try {
        var res = await api.listAddresses();
        var list = Array.isArray(res) ? res : (res.addresses || res.data || []);
        if (list.length) { state.addresses = list; return; }
      } catch (e) { /* fall through to local defaults */ }
    }
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem("foodflow_addresses") || "null"); } catch (e) { saved = null; }
    state.addresses = saved && saved.length ? saved : defaultAddresses();
  }

  function renderCheckout() {
    var wrap = $("checkout-addresses");
    if (!wrap) { return; }
    wrap.innerHTML = state.addresses.map(function (a) {
      return '<div class="address-card ' + (state.selectedAddressId === String(a.id) ? "selected" : "") + '" data-address="' + esc(a.id) + '">' +
        '<strong>' + esc(a.label || "Address") + '</strong><div>' + esc(a.line || "") + ', ' + esc(a.city || "Bengaluru") + ' ' + esc(a.pincode || "") + '</div></div>';
    }).join("") || '<p class="muted">No addresses saved yet.</p>';
    wrap.querySelectorAll("[data-address]").forEach(function (el) {
      el.addEventListener("click", function () { state.selectedAddressId = el.getAttribute("data-address"); renderCheckout(); });
    });
    if (!state.selectedAddressId && state.addresses.length) { state.selectedAddressId = String(state.addresses[0].id); }
    var summary = $("checkout-summary");
    if (summary) {
      var bill = store.billDetails(store.cartSubtotal(), state.couponApplied);
      summary.innerHTML = '<div class="bill-row"><span>Items</span><span>' + store.cartCount() + '</span></div>' +
        '<div class="bill-row"><span>Subtotal</span><span>' + money(bill.subtotal) + '</span></div>' +
        '<div class="bill-row"><span>Discount</span><span>-' + money(bill.discount) + '</span></div>' +
        '<div class="bill-row"><span>GST (5%)</span><span>' + money(bill.gst) + '</span></div>' +
        '<div class="bill-row"><span>Delivery fee</span><span>' + (bill.deliveryFee === 0 ? "Free" : money(bill.deliveryFee)) + '</span></div>' +
        '<div class="bill-row total"><span>To pay</span><span>' + money(bill.total) + '</span></div>';
    }
    document.querySelectorAll("[data-payment]").forEach(function (el) {
      el.classList.toggle("selected", el.getAttribute("data-payment") === state.paymentMethod);
    });
  }

  async function placeOrder() {
    var msg = $("checkout-msg");
    var cart = store.getCart();
    if (!cart.length) { if (msg) { msg.innerHTML = offlineNote("Your cart is empty."); } return; }
    if (!state.selectedAddressId) { if (msg) { msg.innerHTML = offlineNote("Choose a delivery address first."); } return; }
    if (state.demo) {
      if (msg) { msg.innerHTML = '<div class="offline-note">Backend offline \u2014 showing sample data. Your order was not placed. Please try again when the backend is available.</div>'; }
      return;
    }
    var restaurantId = cart[0].restaurant_id;
    var payload = {
      restaurant_id: restaurantId,
      items: cart.map(function (e) { return { menu_item_id: e.id, qty: e.qty, options: e.options || {} }; }),
      address_id: state.selectedAddressId,
      coupon: state.couponApplied || undefined,
      payment_method: state.paymentMethod
    };
    try {
      var res = await api.createOrder(payload);
      var orderId = (res && (res.id || res.order_id || (res.order && res.order.id))) || "new order";
      store.clearCart();
      state.couponApplied = "";
      updateCartUI();
      state.trackingOrderId = String(orderId);
      if (msg) { msg.innerHTML = '<div class="success-note">Order placed. Order ID: ' + esc(orderId) + '</div>'; }
      showSection("tracking");
      renderTracking();
    } catch (e) {
      if (msg) { msg.innerHTML = '<div class="offline-note">Could not place the order: ' + esc(e.message || "backend unavailable") + '. Nothing was charged.</div>'; }
    }
  }

  function trackingSvg() {
    return '<div class="map-box"><svg viewBox="0 0 600 260" role="img" aria-label="Simulated delivery map">' +
      '<rect width="600" height="260" fill="#eef2f7"/>' +
      '<path d="M0 70 H600 M0 170 H600 M110 0 V260 M300 0 V260 M470 0 V260" stroke="#ffffff" stroke-width="22"/>' +
      '<path d="M0 70 H600 M0 170 H600 M110 0 V260 M300 0 V260 M470 0 V260" stroke="#cbd5e1" stroke-width="2" stroke-dasharray="10 8"/>' +
      '<rect x="30" y="20" width="60" height="34" rx="6" fill="#fed7aa"/><rect x="340" y="20" width="70" height="34" rx="6" fill="#fed7aa"/>' +
      '<rect x="140" y="190" width="70" height="40" rx="6" fill="#bbf7d0"/><rect x="490" y="190" width="60" height="40" rx="6" fill="#bbf7d0"/>' +
      '<path id="courier-path" d="M40 70 H470 V170 H560" fill="none" stroke="#f97316" stroke-width="4" stroke-dasharray="8 6"/>' +
      '<circle r="11" fill="#f97316" stroke="#ffffff" stroke-width="3"><animateMotion dur="12s" repeatCount="indefinite"><mpath href="#courier-path"/></animateMotion></circle>' +
      '<circle cx="40" cy="70" r="8" fill="#1f2937"/><text x="40" y="52" font-size="12" font-weight="700" text-anchor="middle" fill="#1f2937">Restaurant</text>' +
      '<circle cx="560" cy="170" r="8" fill="#15803d"/><text x="540" y="200" font-size="12" font-weight="700" text-anchor="middle" fill="#15803d">You</text>' +
      '</svg></div><p class="small muted" style="margin-top:8px">Simulated tracking \u2014 stylised map, not live GPS.</p>';
  }

  function renderTracking() {
    var wrap = $("tracking-wrap");
    if (!wrap) { return; }
    var orderId = state.trackingOrderId || ($("tracking-order-id") && $("tracking-order-id").value.trim()) || (state.orders[0] && state.orders[0].id) || "";
    var stepIndex = 3;
    var statusLabel = "PREPARING";
    var order = state.orders.filter(function (o) { return String(o.id) === String(orderId); })[0];
    if (order && STATUS_TO_STEP[order.status] !== undefined) { stepIndex = STATUS_TO_STEP[order.status]; statusLabel = order.status; }
    var stepsHtml = TRACK_STEPS.map(function (step, idx) {
      var cls = idx < stepIndex ? "done" : (idx === stepIndex ? "current" : "");
      return '<div class="track-step ' + cls + '">' + esc(step) + '</div>';
    }).join("");
    var pct = Math.round(((stepIndex + 1) / TRACK_STEPS.length) * 100);
    var trail = TRACK_STEPS.slice(0, stepIndex + 1).map(function (step, idx) {
      return '<li><span>' + esc(step) + '</span><span class="muted">Sample update ' + (idx + 1) + ' of ' + TRACK_STEPS.length + '</span></li>';
    }).join("");
    wrap.innerHTML = '<p><span class="status-pill">' + esc(statusLabel) + '</span> ' + (state.demo ? '<span class="sample-badge">Sample data</span>' : '') + '</p>' +
      '<div class="progress-bar" role="progressbar" aria-valuenow="' + pct + '" aria-valuemin="0" aria-valuemax="100"><div class="progress-fill" style="width:' + pct + '%"></div></div>' +
      '<div class="track-steps">' + stepsHtml + '</div>' + trackingSvg() +
      '<h3>Live updates</h3><ul class="trail">' + trail + '</ul>' +
      (state.demo ? offlineNote("Backend offline \u2014 showing sample data. Live tracking updates will appear here when the backend is available.") : '<p class="muted">Updates refresh from the order tracking feed.</p>');
    if (!state.demo && orderId) {
      api.getOrderTracking(orderId).then(function (res) {
        var list = (res && (res.trail || res.updates || res.events)) || [];
        if (list.length) {
          var trailEl = wrap.querySelector(".trail");
          if (trailEl) {
            trailEl.innerHTML = list.map(function (ev) {
              return '<li><span>' + esc(ev.status || ev.label || ev.step || "") + '</span><span class="muted">' + esc(ev.created_at || ev.time || "") + '</span></li>';
            }).join("");
          }
        }
      }).catch(function () { /* keep the sample trail visible */ });
    }
  }

  function renderOrders() {
    var wrap = $("orders-list");
    if (!wrap) { return; }
    if (!state.orders.length) { wrap.innerHTML = '<p class="muted">No orders yet.</p>'; return; }
    wrap.innerHTML = state.orders.map(function (o) {
      var cancellable = o.status === "PLACED" || o.status === "PAYMENT_CONFIRMED";
      var itemsText = (o.items || []).map(function (i) { return esc(i.name) + " x " + i.qty; }).join(", ");
      return '<div class="order-card"><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap"><div><strong>Order ' + esc(o.id) + '</strong><div class="muted">' + esc(o.restaurant_name || "") + ' &middot; ' + esc(o.created_at || "") + '</div></div>' +
        '<span class="status-pill ' + (o.status === "DELIVERED" ? "delivered" : "") + '">' + esc(o.status) + '</span></div>' +
        '<p>' + itemsText + '</p><p class="price">' + money(o.total) + '</p>' +
        '<p class="small muted">Cancellation rule: you can cancel only while the order status is PLACED or PAYMENT_CONFIRMED.</p>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn btn-secondary btn-small" data-track-order="' + esc(o.id) + '">Track order</button>' +
        '<button class="btn btn-secondary btn-small" data-reorder="' + esc(o.id) + '">Reorder</button>' +
        '<button class="btn btn-small" data-cancel-order="' + esc(o.id) + '" ' + (cancellable ? "" : "disabled") + '>Cancel</button></div></div>';
    }).join("");
    wrap.querySelectorAll("[data-track-order]").forEach(function (b) {
      b.addEventListener("click", function () { state.trackingOrderId = b.getAttribute("data-track-order"); showSection("tracking"); renderTracking(); });
    });
    wrap.querySelectorAll("[data-reorder]").forEach(function (b) {
      b.addEventListener("click", function () {
        var order = state.orders.filter(function (o) { return String(o.id) === String(b.getAttribute("data-reorder")); })[0];
        if (!order) { return; }
        (order.items || []).forEach(function (item) {
          var dish = state.menuItems.filter(function (m) { return m.name === item.name; })[0];
          if (dish && dish.available) {
            store.addToCart({ id: dish.id, name: dish.name, price: dish.price, image: dish.image, restaurant_id: dish.restaurant_id, restaurant_name: dish.restaurant_name, veg: dish.veg }, item.qty, {});
          } else {
            store.addToCart({ id: "reorder-" + item.name, name: item.name, price: item.price, image: "", restaurant_id: order.restaurant_id || "", restaurant_name: order.restaurant_name || "", veg: true }, item.qty, {});
          }
        });
        updateCartUI();
        showToast("Items re-added to your cart");
        openDrawer();
      });
    });
    wrap.querySelectorAll("[data-cancel-order]").forEach(function (b) {
      b.addEventListener("click", async function () {
        var id = b.getAttribute("data-cancel-order");
        if (state.demo) { showToast("Backend offline \u2014 showing sample data. Cancellation needs the backend."); return; }
        try {
          await api.cancelOrder(id);
          showToast("Order " + id + " cancelled");
          await loadOrders();
          renderOrders();
        } catch (e) { showToast("Could not cancel: " + (e.message || "backend unavailable")); }
      });
    });
  }

  async function loadOrders() {
    if (!state.demo) {
      try {
        var res = await api.listOrders();
        var list = Array.isArray(res) ? res : (res.orders || res.data || []);
        if (list.length) { state.orders = list; return; }
      } catch (e) { /* fall back to sample orders */ }
    }
    state.orders = seed.sampleOrders.slice();
  }

  function renderProfile() {
    var wrap = $("profile-wrap");
    if (!wrap) { return; }
    var user = store.getUser();
    wrap.innerHTML =
      (state.demo ? offlineNote("Backend offline \u2014 showing sample data. Profile changes are stored locally only.") : "") +
      '<div class="panel"><h3>Profile</h3>' +
      '<p><strong>' + esc(user ? user.name : "Guest") + '</strong><br><span class="muted">' + esc(user ? (user.email || "") : "Sign in to see your profile.") + '</span></p>' +
      '<p class="muted">Role: ' + esc(user ? (user.role || "customer") : "customer") + '</p>' +
      (user ? '<button class="btn btn-secondary btn-small" id="profile-logout">Log out</button>' : '<button class="btn btn-small" id="profile-signin">Sign in / Register</button>') + '</div>' +
      '<div class="panel"><h3>Saved addresses</h3><div id="profile-addresses"></div>' +
      '<form id="add-address-form"><label>Label<input name="label" required placeholder="Home"></label>' +
      '<label>Address<input name="line" required placeholder="Flat, street, area"></label>' +
      '<label>City<input name="city" value="Bengaluru"></label>' +
      '<label>Pincode<input name="pincode" required placeholder="560038"></label>' +
      '<button class="btn" type="submit" style="margin-top:12px">Add address</button></form></div>';
    var addrWrap = $("profile-addresses");
    addrWrap.innerHTML = state.addresses.map(function (a) {
      return '<div class="address-card"><strong>' + esc(a.label || "Address") + '</strong><div>' + esc(a.line || "") + ', ' + esc(a.city || "") + ' ' + esc(a.pincode || "") + '</div></div>';
    }).join("") || '<p class="muted">No addresses saved.</p>';
    var logoutBtn = $("profile-logout");
    if (logoutBtn) { logoutBtn.addEventListener("click", function () { store.logout(); updateAuthUI(); renderProfile(); showToast("Logged out"); }); }
    var signinBtn = $("profile-signin");
    if (signinBtn) { signinBtn.addEventListener("click", openAuthModal); }
    $("add-address-form").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var fd = new FormData(ev.target);
      var payload = { label: fd.get("label"), line: fd.get("line"), city: fd.get("city"), pincode: fd.get("pincode") };
      if (!state.demo) {
        try { await api.addAddress(payload); } catch (e) { showToast("Could not save address: " + (e.message || "backend unavailable")); return; }
      }
      var created = Object.assign({ id: "local-" + Date.now() }, payload);
      state.addresses.push(created);
      try { localStorage.setItem("foodflow_addresses", JSON.stringify(state.addresses)); } catch (e) {}
      ev.target.reset();
      renderProfile();
      showToast("Address saved" + (state.demo ? " locally (sample data)" : ""));
    });
  }

  function updateAuthUI() {
    var btn = $("auth-btn");
    var user = store.getUser();
    if (btn) { btn.textContent = user ? ("Hi, " + user.name) : "Sign in"; }
  }

  function openAuthModal() {
    $("auth-modal").classList.add("open");
  }
  function closeAuthModal() {
    $("auth-modal").classList.remove("open");
  }

  function bindAuth() {
    $("auth-btn").addEventListener("click", function () {
      if (store.isLoggedIn()) { showSection("profile"); } else { openAuthModal(); }
    });
    $("auth-close").addEventListener("click", closeAuthModal);
    $("auth-modal").addEventListener("click", function (ev) { if (ev.target === $("auth-modal")) { closeAuthModal(); } });
    document.querySelectorAll("[data-auth-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("[data-auth-tab]").forEach(function (b) { b.classList.toggle("active", b === btn); });
        $("auth-login-form").classList.toggle("hidden", btn.getAttribute("data-auth-tab") !== "login");
        $("auth-register-form").classList.toggle("hidden", btn.getAttribute("data-auth-tab") !== "register");
      });
    });
    $("auth-login-form").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var fd = new FormData(ev.target);
      var email = String(fd.get("email") || "");
      var password = String(fd.get("password") || "");
      var msg = $("auth-msg");
      if (state.demo) {
        var name = email.split("@")[0] || "Guest";
        store.setUser({ name: name, email: email, role: "customer" });
        updateAuthUI();
        if (msg) { msg.innerHTML = offlineNote("Backend offline \u2014 showing sample data. Signed in locally as a sample profile."); }
        setTimeout(closeAuthModal, 900);
        return;
      }
      try {
        var res = await api.login({ email: email, password: password });
        if (res.token) { api.setToken(res.token); }
        store.setUser(res.user || { name: email.split("@")[0], email: email, role: "customer" });
        updateAuthUI();
        closeAuthModal();
        showToast("Signed in");
      } catch (e) { if (msg) { msg.innerHTML = '<div class="offline-note">Sign-in failed: ' + esc(e.message || "backend unavailable") + '</div>'; } }
    });
    $("auth-register-form").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var fd = new FormData(ev.target);
      var payload = { name: String(fd.get("name") || ""), email: String(fd.get("email") || ""), password: String(fd.get("password") || ""), role: "customer" };
      var msg = $("auth-msg");
      if (state.demo) {
        store.setUser({ name: payload.name, email: payload.email, role: "customer" });
        updateAuthUI();
        if (msg) { msg.innerHTML = offlineNote("Backend offline \u2014 showing sample data. Registered locally as a sample profile."); }
        setTimeout(closeAuthModal, 900);
        return;
      }
      try {
        var res = await api.register(payload);
        if (res.token) { api.setToken(res.token); }
        store.setUser(res.user || { name: payload.name, email: payload.email, role: "customer" });
        updateAuthUI();
        closeAuthModal();
        showToast("Account created");
      } catch (e) { if (msg) { msg.innerHTML = '<div class="offline-note">Registration failed: ' + esc(e.message || "backend unavailable") + '</div>'; } }
    });
  }

  function skeletonHtml() {
    return '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';
  }

  async function init() {
    var popular = $("popular-grid");
    var rec = $("recommended-grid");
    if (popular) { popular.innerHTML = skeletonHtml(); }
    if (rec) { rec.innerHTML = skeletonHtml(); }

    var health = { online: false };
    try { health = await api.checkHealth(); } catch (e) { health = { online: false, error: e }; }
    state.demo = api.isDemoMode(health);
    store.setDemoMode(state.demo);

    if (!state.demo) {
      try {
        var rRes = await api.listRestaurants({});
        state.restaurants = Array.isArray(rRes) ? rRes : (rRes.restaurants || rRes.data || []);
      } catch (e) { state.demo = true; store.setDemoMode(true); }
      try {
        var mRes = await api.searchMenu("");
        state.menuItems = Array.isArray(mRes) ? mRes : (mRes.items || mRes.data || []);
      } catch (e) { /* menu loads per restaurant below */ }
    }
    if (state.demo || !state.restaurants.length) {
      state.restaurants = seed.restaurants.slice();
      state.menuItems = seed.menuItems.slice();
      state.demo = true;
      store.setDemoMode(true);
    }
    if (!state.menuItems.length) { state.menuItems = seed.menuItems.slice(); }

    // Cuisine filter options
    var cuisineSel = $("cuisine-filter");
    if (cuisineSel) {
      var cuisines = [];
      state.restaurants.forEach(function (r) { if (cuisines.indexOf(r.cuisine) === -1) { cuisines.push(r.cuisine); } });
      cuisines.forEach(function (c) {
        var opt = document.createElement("option");
        opt.value = c; opt.textContent = c; cuisineSel.appendChild(opt);
      });
    }
    // Category chips
    document.querySelectorAll("[data-category]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        state.category = chip.getAttribute("data-category") || "";
        document.querySelectorAll("[data-category]").forEach(function (c) { c.classList.toggle("active", c === chip); });
        renderRestaurantList();
        showSection("restaurants");
      });
    });
    // Location select
    var locSel = $("location-select");
    if (locSel) {
      locSel.value = store.getLocation();
      locSel.addEventListener("change", function () { store.setLocation(locSel.value); showToast("Delivering to " + locSel.value); });
    }
    // Search
    var searchInput = $("global-search");
    if (searchInput) {
      searchInput.addEventListener("input", function () {
        state.query = searchInput.value;
        renderRestaurantList();
        renderHome();
      });
    }
    var sortSel = $("sort-select");
    if (sortSel) { sortSel.addEventListener("change", function () { state.sort = sortSel.value; renderRestaurantList(); }); }
    if (cuisineSel) { cuisineSel.addEventListener("change", function () { state.cuisine = cuisineSel.value; renderRestaurantList(); }); }
    var vegToggle = $("veg-toggle");
    if (vegToggle) {
      vegToggle.addEventListener("click", function () {
        state.vegOnly = !state.vegOnly;
        vegToggle.setAttribute("aria-checked", String(state.vegOnly));
        renderRestaurantList();
      });
    }
    var ratingBox = $("rating-filter");
    if (ratingBox) { ratingBox.addEventListener("change", function () { state.ratingOnly = ratingBox.checked; renderRestaurantList(); }); }

    // Nav
    document.querySelectorAll("[data-nav]").forEach(function (btn) {
      btn.addEventListener("click", function () { showSection(btn.getAttribute("data-nav")); });
    });
    // Cart drawer
    $("cart-btn").addEventListener("click", openDrawer);
    $("cart-close").addEventListener("click", closeDrawer);
    $("drawer-overlay").addEventListener("click", closeDrawer);
    $("go-checkout").addEventListener("click", function () { closeDrawer(); showSection("checkout"); renderCheckout(); });
    $("apply-coupon").addEventListener("click", applyCoupon);
    // Checkout
    $("place-order-btn").addEventListener("click", placeOrder);
    document.querySelectorAll("[data-payment]").forEach(function (el) {
      el.addEventListener("click", function () { state.paymentMethod = el.getAttribute("data-payment"); renderCheckout(); });
    });
    var addAddrBtn = $("checkout-add-address");
    if (addAddrBtn) { addAddrBtn.addEventListener("click", function () { showSection("profile"); }); }
    // Tracking lookup
    var trackBtn = $("tracking-lookup");
    if (trackBtn) {
      trackBtn.addEventListener("click", function () {
        state.trackingOrderId = ($("tracking-order-id").value || "").trim();
        renderTracking();
      });
    }
    bindAuth();
    await loadAddresses();
    await loadOrders();
    updateDemoBadges();
    updateAuthUI();
    updateCartUI();
    renderHome();
    renderRestaurantList();
    renderCheckout();
    renderTracking();
    // Offer copy buttons
    document.querySelectorAll("[data-coupon-copy]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var input = $("coupon-input");
        if (input) { input.value = btn.getAttribute("data-coupon-copy"); }
        openDrawer();
        showToast("Coupon " + btn.getAttribute("data-coupon-copy") + " copied to the cart coupon box");
      });
    });
    showSection("home");
  }

  document.addEventListener("DOMContentLoaded", init);
})();
