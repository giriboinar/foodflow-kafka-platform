/* FoodFlow delivery partner portal. Simulated GPS moves a dot along an SVG route; location posts go to the API when online. */
(function () {
  "use strict";
  var api = window.FoodFlowApi;
  var store = window.FoodFlowStore;
  var seed = window.FOODFLOW_SEED || { sampleOrders: [] };
  var state = { demo: false, loggedIn: false, available: true, assigned: [], history: [], earnings: null, gpsStep: 0 };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function $(id) { return document.getElementById(id); }
  function money(n) { return store.money(n); }
  function toast(msg) { var el = $("del-toast"); if (el) { el.textContent = msg; el.classList.remove("hidden"); setTimeout(function () { el.classList.add("hidden"); }, 3200); } }

  var ROUTE = [
    { lat: 12.9716, lng: 77.6412, label: "Restaurant — Indiranagar" },
    { lat: 12.9680, lng: 77.6450, label: "100 Ft Road" },
    { lat: 12.9640, lng: 77.6500, label: "Indiranagar Metro" },
    { lat: 12.9600, lng: 77.6550, label: "Customer address — Indiranagar" }
  ];

  function seedAssigned() {
    return [
      { id: "FF2001", restaurant_name: "Biryani House", customer_name: "Sample Customer 1", address: "12, 100 Ft Road, Indiranagar, Bengaluru 560038", status: "ASSIGNED", total: 498, items: [{ name: "Chicken Biryani", qty: 2 }] },
      { id: "FF2002", restaurant_name: "South Spice", customer_name: "Sample Customer 2", address: "45, 80 Ft Road, Koramangala, Bengaluru 560095", status: "ACCEPTED", total: 208, items: [{ name: "Masala Dosa", qty: 2 }] }
    ];
  }

  function renderAssigned() {
    var wrap = $("assigned-list");
    if (!wrap) { return; }
    wrap.innerHTML = state.assigned.length ? state.assigned.map(function (d) {
      return '<div class="order-card"><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap"><div><strong>Order ' + esc(d.id) + '</strong><div class="muted">' + esc(d.restaurant_name || "") + ' &middot; ' + money(d.total || 0) + '</div></div>' +
        '<span class="status-pill">' + esc(d.status) + '</span></div>' +
        '<p><strong>Pickup:</strong> ' + esc(d.restaurant_name || "") + '<br><strong>Deliver to:</strong> ' + esc(d.customer_name || "Customer") + ', ' + esc(d.address || "") + '</p>' +
        '<p class="muted">' + d.items.map(function (i) { return esc(i.name) + " x " + i.qty; }).join(", ") + '</p>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap">' +
        (d.status === "ASSIGNED" ? '<button class="btn btn-small" data-del-accept="' + esc(d.id) + '">Accept delivery</button>' : "") +
        (d.status === "ACCEPTED" ? '<button class="btn btn-small" data-del-pickup="' + esc(d.id) + '">Confirm pickup</button>' : "") +
        (d.status === "PICKED_UP" ? '<button class="btn btn-green btn-small" data-del-deliver="' + esc(d.id) + '">Confirm delivery</button>' : "") +
        '<button class="btn btn-secondary btn-small" data-del-track="' + esc(d.id) + '">Send location update</button></div></div>';
    }).join("") : '<p class="muted">No assigned deliveries right now.</p>';
    wrap.querySelectorAll("[data-del-accept]").forEach(function (b) { b.addEventListener("click", function () { changeDelivery(b.getAttribute("data-del-accept"), "accept"); }); });
    wrap.querySelectorAll("[data-del-pickup]").forEach(function (b) { b.addEventListener("click", function () { changeDelivery(b.getAttribute("data-del-pickup"), "pickup"); }); });
    wrap.querySelectorAll("[data-del-deliver]").forEach(function (b) { b.addEventListener("click", function () { changeDelivery(b.getAttribute("data-del-deliver"), "deliver"); }); });
    wrap.querySelectorAll("[data-del-track]").forEach(function (b) { b.addEventListener("click", function () { sendLocation(b.getAttribute("data-del-track")); }); });
  }

  async function changeDelivery(id, action) {
    var d = state.assigned.filter(function (x) { return x.id === id; })[0];
    if (!d) { return; }
    var next = action === "accept" ? "ACCEPTED" : (action === "pickup" ? "PICKED_UP" : "DELIVERED");
    if (state.demo) {
      if (next === "DELIVERED") {
        state.assigned = state.assigned.filter(function (x) { return x.id !== id; });
        state.history.unshift({ id: id, restaurant_name: d.restaurant_name, total: d.total, status: "DELIVERED", earnings: 45, created_at: "Today" });
        toast("Sample data \u2014 delivery marked complete locally. Backend offline.");
      } else { d.status = next; toast("Sample data \u2014 status moved to " + next + " locally. Backend offline."); }
      renderAssigned(); renderHistory(); renderEarnings();
      return;
    }
    try {
      if (action === "accept") { await api.deliveryAccept(id); }
      else if (action === "pickup") { await api.deliveryPickup(id); }
      else { await api.deliveryDeliver(id); }
      if (next === "DELIVERED") { state.assigned = state.assigned.filter(function (x) { return x.id !== id; }); }
      else { d.status = next; }
      renderAssigned(); renderHistory(); renderEarnings();
    } catch (e) { toast("Could not update delivery: " + (e.message || "backend unavailable")); }
  }

  function renderGps() {
    var dot = $("gps-dot");
    if (!dot) { return; }
    var positions = [{ x: 40, y: 70 }, { x: 220, y: 70 }, { x: 470, y: 70 }, { x: 470, y: 170 }, { x: 560, y: 170 }];
    var pos = positions[Math.min(state.gpsStep, positions.length - 1)];
    dot.setAttribute("cx", pos.x);
    dot.setAttribute("cy", pos.y);
    var label = $("gps-label");
    if (label) { label.textContent = ROUTE[Math.min(state.gpsStep, ROUTE.length - 1)].label + " (" + ROUTE[Math.min(state.gpsStep, ROUTE.length - 1)].lat + ", " + ROUTE[Math.min(state.gpsStep, ROUTE.length - 1)].lng + ")"; }
  }

  async function sendLocation(orderId) {
    state.gpsStep = (state.gpsStep + 1) % ROUTE.length;
    renderGps();
    var point = ROUTE[state.gpsStep];
    if (state.demo) {
      toast("Simulated GPS update: " + point.label + " (" + point.lat + ", " + point.lng + "). Backend offline \u2014 not sent.");
      return;
    }
    try {
      await api.deliveryLocation({ order_id: orderId, lat: point.lat, lng: point.lng });
      toast("Location sent: " + point.label);
    } catch (e) { toast("Could not send location: " + (e.message || "backend unavailable")); }
  }

  function renderHistory() {
    var body = $("history-body");
    if (!body) { return; }
    body.innerHTML = state.history.length ? state.history.map(function (h) {
      return '<tr><td>' + esc(h.id) + '</td><td>' + esc(h.restaurant_name || "") + '</td><td>' + money(h.total || 0) + '</td><td><span class="status-pill delivered">' + esc(h.status) + '</span></td><td>' + money(h.earnings || 45) + '</td><td>' + esc(h.created_at || "") + '</td></tr>';
    }).join("") : '<tr><td colspan="6" class="muted">No delivery history yet.</td></tr>';
  }

  function renderEarnings() {
    var total = state.earnings && state.earnings.total_earnings != null ? state.earnings.total_earnings : state.history.reduce(function (s, h) { return s + (h.earnings || 45); }, 0);
    var count = state.earnings && state.earnings.total_deliveries != null ? state.earnings.total_deliveries : state.history.length;
    $("earn-deliveries").textContent = String(count);
    $("earn-total").textContent = money(total);
    $("earn-today").textContent = money(state.history.length ? total : 0);
  }

  async function loadData() {
    var health = { online: false };
    try { health = await api.checkHealth(); } catch (e) {}
    state.demo = api.isDemoMode(health);
    store.setDemoMode(state.demo);
    $("del-demo-note").classList.toggle("hidden", !state.demo);
    if (!state.demo) {
      try { var aRes = await api.deliveryAssigned(); state.assigned = Array.isArray(aRes) ? aRes : (aRes.assigned || aRes.data || []); } catch (e) { state.demo = true; }
      try { var hRes = await api.deliveryHistory(); state.history = Array.isArray(hRes) ? hRes : (hRes.history || hRes.data || []); } catch (e) {}
      try { state.earnings = await api.deliveryEarnings(); } catch (e) {}
    }
    if (state.demo || !state.assigned.length) { state.assigned = seedAssigned(); }
    if (!state.history.length) {
      state.history = [
        { id: "FF1998", restaurant_name: "Biryani House", total: 498, status: "DELIVERED", earnings: 45, created_at: "Yesterday" },
        { id: "FF1997", restaurant_name: "Pizza Palace", total: 648, status: "DELIVERED", earnings: 52, created_at: "Yesterday" },
        { id: "FF1996", restaurant_name: "Burger Barn", total: 308, status: "DELIVERED", earnings: 40, created_at: "Yesterday" }
      ];
    }
    renderAssigned(); renderHistory(); renderEarnings(); renderGps();
  }

  function init() {
    renderGps();
    $("del-login-form").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var fd = new FormData(ev.target);
      var email = String(fd.get("email") || "");
      if (state.demo) {
        state.loggedIn = true;
        $("del-login").classList.add("hidden");
        $("del-dashboard").classList.remove("hidden");
        toast("Signed in with the demo account (sample data). Backend offline.");
        return;
      }
      try {
        var res = await api.login({ email: email, password: String(fd.get("password") || "") });
        if (res.token) { api.setToken(res.token); }
        state.loggedIn = true;
        $("del-login").classList.add("hidden");
        $("del-dashboard").classList.remove("hidden");
      } catch (e) { toast("Sign-in failed: " + (e.message || "backend unavailable")); }
    });
    $("del-logout").addEventListener("click", function () {
      store.logout(); state.loggedIn = false;
      $("del-dashboard").classList.add("hidden");
      $("del-login").classList.remove("hidden");
    });
    var toggle = $("availability-toggle");
    toggle.addEventListener("click", async function () {
      state.available = !state.available;
      toggle.setAttribute("aria-checked", String(state.available));
      $("availability-label").textContent = state.available ? "Available for deliveries" : "Offline — not receiving deliveries";
      if (state.demo) { toast("Availability set locally (sample data). Backend offline."); return; }
      try { await api.setDeliveryAvailability(state.available); toast(state.available ? "You are now available." : "You are now offline."); }
      catch (e) { toast("Could not update availability: " + (e.message || "backend unavailable")); }
    });
    $("gps-update-btn").addEventListener("click", function () {
      var first = state.assigned[0];
      sendLocation(first ? first.id : "FF2001");
    });
    api.checkHealth().then(function (h) {
      state.demo = api.isDemoMode(h);
      $("del-demo-note").classList.toggle("hidden", !state.demo);
    }).catch(function () { state.demo = true; $("del-demo-note").classList.remove("hidden"); });
    loadData();
  }
  document.addEventListener("DOMContentLoaded", init);
})();
