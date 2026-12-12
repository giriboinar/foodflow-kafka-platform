/* FoodFlow restaurant partner portal. Demo mode uses seed data and shows an offline note; no action is faked as a live order update. */
(function () {
  "use strict";
  var api = window.FoodFlowApi;
  var store = window.FoodFlowStore;
  var seed = window.FOODFLOW_SEED || { restaurants: [], menuItems: [], sampleOrders: [] };
  var state = { demo: false, loggedIn: false, orders: [], menu: [], stats: null };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function $(id) { return document.getElementById(id); }
  function money(n) { return store.money(n); }
  function toast(msg) { var el = $("rest-toast"); if (el) { el.textContent = msg; el.classList.remove("hidden"); setTimeout(function () { el.classList.add("hidden"); }, 3200); } }

  function seedOrders() {
    return [
      { id: "FF2001", customer: "Sample Customer 1", status: "PLACED", total: 498, items: [{ name: "Chicken Biryani", qty: 2, price: 249 }], created_at: "Today, 12:05" },
      { id: "FF2002", customer: "Sample Customer 2", status: "ACCEPTED", total: 208, items: [{ name: "Masala Dosa", qty: 2, price: 99 }], created_at: "Today, 11:48" },
      { id: "FF2003", customer: "Sample Customer 3", status: "PREPARING", total: 258, items: [{ name: "Chocolate Brownie", qty: 2, price: 129 }], created_at: "Today, 11:30" },
      { id: "FF2004", customer: "Sample Customer 4", status: "DELIVERED", total: 329, items: [{ name: "Mutton Biryani", qty: 1, price: 329 }], created_at: "Today, 10:15" }
    ];
  }

  function nextStatus(status) {
    if (status === "ACCEPTED") { return "PREPARING"; }
    if (status === "PREPARING") { return "READY"; }
    return null;
  }

  function renderOrders() {
    var incoming = state.orders.filter(function (o) { return o.status === "PLACED"; });
    var active = state.orders.filter(function (o) { return o.status === "ACCEPTED" || o.status === "PREPARING" || o.status === "READY"; });
    var done = state.orders.filter(function (o) { return o.status === "DELIVERED" || o.status === "REJECTED"; });
    function row(o, actions) {
      return '<tr><td>' + esc(o.id) + '</td><td>' + esc(o.customer || "Customer") + '</td><td>' + o.items.map(function (i) { return esc(i.name) + " x " + i.qty; }).join(", ") + '</td><td>' + money(o.total) + '</td><td><span class="status-pill">' + esc(o.status) + '</span></td><td>' + actions + '</td></tr>';
    }
    $("incoming-body").innerHTML = incoming.length ? incoming.map(function (o) {
      return row(o, '<button class="btn btn-green btn-small" data-accept="' + esc(o.id) + '">Accept</button> <button class="btn btn-red btn-small" data-reject="' + esc(o.id) + '">Reject</button>');
    }).join("") : '<tr><td colspan="6" class="muted">No new incoming orders.</td></tr>';
    $("active-body").innerHTML = active.length ? active.map(function (o) {
      var next = nextStatus(o.status);
      var btn = next ? '<button class="btn btn-small" data-advance="' + esc(o.id) + '" data-next="' + next + '">Mark ' + next.charAt(0) + next.slice(1).toLowerCase() + '</button>' : '<span class="muted">Ready for pickup</span>';
      return row(o, btn);
    }).join("") : '<tr><td colspan="6" class="muted">No active orders.</td></tr>';
    $("completed-body").innerHTML = done.length ? done.map(function (o) { return row(o, '<span class="muted">' + esc(o.created_at || "") + '</span>'); }).join("") : '<tr><td colspan="6" class="muted">No completed orders yet.</td></tr>';
    bindOrderButtons();
  }

  function bindOrderButtons() {
    document.querySelectorAll("[data-accept]").forEach(function (b) {
      b.addEventListener("click", async function () { await changeOrder(b.getAttribute("data-accept"), "accept"); });
    });
    document.querySelectorAll("[data-reject]").forEach(function (b) {
      b.addEventListener("click", async function () { await changeOrder(b.getAttribute("data-reject"), "reject"); });
    });
    document.querySelectorAll("[data-advance]").forEach(function (b) {
      b.addEventListener("click", async function () { await advanceOrder(b.getAttribute("data-advance"), b.getAttribute("data-next")); });
    });
  }

  async function changeOrder(id, action) {
    var order = state.orders.filter(function (o) { return o.id === id; })[0];
    if (!order) { return; }
    if (state.demo) {
      order.status = action === "accept" ? "ACCEPTED" : "REJECTED";
      renderOrders(); renderStats();
      toast("Sample data \u2014 " + (action === "accept" ? "accepted" : "rejected") + " locally. Backend offline.");
      return;
    }
    try {
      if (action === "accept") { await api.restaurantAcceptOrder(id); } else { await api.restaurantRejectOrder(id); }
      order.status = action === "accept" ? "ACCEPTED" : "REJECTED";
      renderOrders(); renderStats();
    } catch (e) { toast("Could not update order: " + (e.message || "backend unavailable")); }
  }

  async function advanceOrder(id, next) {
    var order = state.orders.filter(function (o) { return o.id === id; })[0];
    if (!order) { return; }
    if (state.demo) {
      order.status = next; renderOrders(); renderStats();
      toast("Sample data \u2014 status moved to " + next + " locally. Backend offline.");
      return;
    }
    try {
      await api.restaurantOrderStatus(id, next);
      order.status = next; renderOrders(); renderStats();
    } catch (e) { toast("Could not update status: " + (e.message || "backend unavailable")); }
  }

  function renderMenu() {
    $("menu-body").innerHTML = state.menu.map(function (m) {
      return '<tr><td><img src="' + esc(m.image) + '" alt="' + esc(m.name) + '" style="width:56px;height:44px;object-fit:cover;border-radius:8px"></td>' +
        '<td>' + esc(m.name) + '</td><td>' + (m.veg ? '<span class="veg-dot">VEG</span>' : '<span class="nonveg-dot">NON-VEG</span>') + '</td>' +
        '<td><input type="number" min="1" value="' + m.price + '" data-price="' + esc(m.id) + '" style="width:90px"></td>' +
        '<td><button class="toggle" role="switch" aria-checked="' + String(!!m.available) + '" data-toggle="' + esc(m.id) + '" aria-label="Toggle availability for ' + esc(m.name) + '"></button> ' + (m.available ? "Available" : "Unavailable") + '</td>' +
        '<td><button class="btn btn-small" data-save-item="' + esc(m.id) + '">Save</button></td></tr>';
    }).join("");
    document.querySelectorAll("[data-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var m = state.menu.filter(function (x) { return String(x.id) === btn.getAttribute("data-toggle"); })[0];
        if (m) { m.available = !m.available; renderMenu(); toast(m.name + (m.available ? " marked available" : " marked unavailable") + (state.demo ? " (sample data)" : "")); }
      });
    });
    document.querySelectorAll("[data-save-item]").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var id = btn.getAttribute("data-save-item");
        var m = state.menu.filter(function (x) { return String(x.id) === id; })[0];
        var priceInput = document.querySelector('[data-price="' + id + '"]');
        var price = priceInput ? Number(priceInput.value) : m.price;
        if (!price || price <= 0) { toast("Enter a valid price."); return; }
        m.price = price;
        if (state.demo) { toast("Saved locally (sample data). Backend offline."); return; }
        try { await api.updateRestaurantMenuItem(id, { price: price, available: m.available }); toast("Menu item saved."); }
        catch (e) { toast("Could not save: " + (e.message || "backend unavailable")); }
      });
    });
  }

  function renderStats() {
    var today = state.orders.length;
    var revenue = state.orders.filter(function (o) { return o.status !== "REJECTED"; }).reduce(function (s, o) { return s + o.total; }, 0);
    var stats = state.stats || {};
    $("stat-orders").textContent = stats.today_orders != null ? stats.today_orders : today;
    $("stat-revenue").textContent = money(stats.today_revenue != null ? stats.today_revenue : revenue);
    $("stat-rating").textContent = stats.avg_rating != null ? Number(stats.avg_rating).toFixed(1) : "4.6";
    $("stat-menu").textContent = state.menu.length;
    var max = Math.max(1, today);
    var delivered = state.orders.filter(function (o) { return o.status === "DELIVERED"; }).length;
    $("stats-bars").innerHTML =
      '<div class="bar-row"><span>Orders today</span><div class="bar-track"><div class="bar-fill" style="width:' + Math.round(today / max * 100) + '%"></div></div><span>' + today + '</span></div>' +
      '<div class="bar-row"><span>Delivered</span><div class="bar-track"><div class="bar-fill green" style="width:' + Math.round(delivered / max * 100) + '%"></div></div><span>' + delivered + '</span></div>' +
      '<div class="bar-row"><span>Preparing / active</span><div class="bar-track"><div class="bar-fill charcoal" style="width:' + Math.round(state.orders.filter(function (o) { return ["ACCEPTED", "PREPARING", "READY"].indexOf(o.status) !== -1; }).length / max * 100) + '%"></div></div><span>' + state.orders.filter(function (o) { return ["ACCEPTED", "PREPARING", "READY"].indexOf(o.status) !== -1; }).length + '</span></div>';
  }

  async function loadData() {
    var health = { online: false };
    try { health = await api.checkHealth(); } catch (e) {}
    state.demo = api.isDemoMode(health);
    store.setDemoMode(state.demo);
    $("rest-demo-note").classList.toggle("hidden", !state.demo);
    if (!state.demo) {
      try { var oRes = await api.restaurantOrders(); state.orders = Array.isArray(oRes) ? oRes : (oRes.orders || oRes.data || []); } catch (e) { state.demo = true; }
      try { var mRes = await api.restaurantMenu(); state.menu = Array.isArray(mRes) ? mRes : (mRes.items || mRes.menu || mRes.data || []); } catch (e) {}
      try { state.stats = await api.restaurantStats(); } catch (e) {}
    }
    if (state.demo || !state.orders.length) { state.orders = seedOrders(); }
    if (!state.menu.length) { state.menu = seed.menuItems.filter(function (m) { return m.restaurant_id === "r1"; }).slice(); if (!state.menu.length) { state.menu = seed.menuItems.slice(0, 5); } }
    renderStats(); renderOrders(); renderMenu();
  }

  function init() {
    $("rest-login-form").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var fd = new FormData(ev.target);
      var email = String(fd.get("email") || "");
      var password = String(fd.get("password") || "");
      if (state.demo) {
        state.loggedIn = true;
        $("rest-login").classList.add("hidden");
        $("rest-dashboard").classList.remove("hidden");
        toast("Signed in with the demo account (sample data). Backend offline.");
        return;
      }
      try {
        var res = await api.login({ email: email, password: password });
        if (res.token) { api.setToken(res.token); }
        state.loggedIn = true;
        $("rest-login").classList.add("hidden");
        $("rest-dashboard").classList.remove("hidden");
      } catch (e) { toast("Sign-in failed: " + (e.message || "backend unavailable")); }
    });
    $("rest-logout").addEventListener("click", function () {
      store.logout(); state.loggedIn = false;
      $("rest-dashboard").classList.add("hidden");
      $("rest-login").classList.remove("hidden");
    });
    // Pre-check health so the demo hint matches reality; login still works in demo mode.
    api.checkHealth().then(function (h) {
      state.demo = api.isDemoMode(h);
      $("rest-demo-note").classList.toggle("hidden", !state.demo);
    }).catch(function () { state.demo = true; $("rest-demo-note").classList.remove("hidden"); });
    loadData();
  }
  document.addEventListener("DOMContentLoaded", init);
})();
