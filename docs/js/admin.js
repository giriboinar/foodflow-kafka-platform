/* FoodFlow admin dashboard. Demo mode shows seed values labelled as sample; live values come from the admin API when online. */
(function () {
  "use strict";
  var api = window.FoodFlowApi;
  var store = window.FoodFlowStore;
  var seed = window.FOODFLOW_SEED || { restaurants: [], menuItems: [], adminSample: null };
  var state = { demo: false, overview: null, orders: [], events: null };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function $(id) { return document.getElementById(id); }
  function money(n) { return store.money(n); }

  function renderOverview() {
    var o = state.overview || (seed.adminSample && seed.adminSample.overview) || { customers: 0, restaurants: 0, partners: 0, orders: 0, revenue: 0 };
    $("admin-customers").textContent = Number(o.customers || 0).toLocaleString("en-IN");
    $("admin-restaurants").textContent = Number(o.restaurants || 0).toLocaleString("en-IN");
    $("admin-partners").textContent = Number(o.partners || 0).toLocaleString("en-IN");
    $("admin-orders").textContent = Number(o.orders || 0).toLocaleString("en-IN");
    $("admin-revenue").textContent = money(o.revenue || 0);
  }

  function renderCharts() {
    var data = (seed.adminSample && seed.adminSample.orderStatus) || [];
    var max = Math.max.apply(null, data.map(function (d) { return d.count; }).concat([1]));
    $("status-bars").innerHTML = data.map(function (d) {
      return '<div class="bar-row"><span>' + esc(d.status) + '</span><div class="bar-track"><div class="bar-fill" style="width:' + Math.round(d.count / max * 100) + '%"></div></div><span>' + d.count.toLocaleString("en-IN") + '</span></div>';
    }).join("");
  }

  function renderTables() {
    $("admin-restaurants-body").innerHTML = seed.restaurants.map(function (r) {
      return '<tr><td>' + esc(r.name) + '</td><td>' + esc(r.cuisine) + '</td><td>' + esc(r.area) + '</td><td>' + esc(r.rating) + ' &#9733;</td><td>' + esc(r.delivery_time_min) + ' min</td><td>' + money(r.cost_for_two) + '</td></tr>';
    }).join("");
    var customers = [
      { name: "Sample Customer 1", email: "customer1@example.in", orders: 24, joined: "2026-03-12" },
      { name: "Sample Customer 2", email: "customer2@example.in", orders: 18, joined: "2026-05-02" },
      { name: "Sample Customer 3", email: "customer3@example.in", orders: 11, joined: "2026-08-19" }
    ];
    $("admin-customers-body").innerHTML = customers.map(function (c) {
      return '<tr><td>' + esc(c.name) + '</td><td>' + esc(c.email) + '</td><td>' + c.orders + '</td><td>' + esc(c.joined) + '</td></tr>';
    }).join("");
    var partners = [
      { name: "Sample Partner 1", area: "Indiranagar", deliveries: 312, rating: 4.8 },
      { name: "Sample Partner 2", area: "Koramangala", deliveries: 287, rating: 4.7 },
      { name: "Sample Partner 3", area: "HSR Layout", deliveries: 240, rating: 4.9 }
    ];
    $("admin-partners-body").innerHTML = partners.map(function (p) {
      return '<tr><td>' + esc(p.name) + '</td><td>' + esc(p.area) + '</td><td>' + p.deliveries + '</td><td>' + p.rating + ' &#9733;</td></tr>';
    }).join("");
    var orders = state.orders.length ? state.orders : [
      { id: "FF2001", restaurant_name: "Biryani House", status: "DELIVERED", total: 498 },
      { id: "FF2002", restaurant_name: "South Spice", status: "PREPARING", total: 208 },
      { id: "FF2003", restaurant_name: "Dessert Den", status: "PLACED", total: 258 }
    ];
    $("admin-orders-body").innerHTML = orders.map(function (o) {
      return '<tr><td>' + esc(o.id) + '</td><td>' + esc(o.restaurant_name || "") + '</td><td><span class="status-pill">' + esc(o.status) + '</span></td><td>' + money(o.total || 0) + '</td></tr>';
    }).join("");
  }

  function renderEvents() {
    var ev = state.events || (seed.adminSample && seed.adminSample.events) || { total_events: 0, topics: [] };
    $("event-total").textContent = Number(ev.total_events || 0).toLocaleString("en-IN");
    var topics = ev.topics || ev.consumers || [];
    $("lag-panel").innerHTML = topics.length ? topics.map(function (t) {
      var lag = t.lag != null ? t.lag : (t.consumer_lag != null ? t.consumer_lag : 0);
      return '<div class="bar-row"><span>' + esc(t.name || t.topic || "topic") + '</span><div class="bar-track"><div class="bar-fill ' + (lag > 0 ? "charcoal" : "green") + '" style="width:' + Math.min(100, Math.max(4, lag * 10 + 4)) + '%"></div></div><span>Lag: ' + lag + '</span></div>';
    }).join("") : '<p class="muted">No consumer lag data available.</p>';
    $("event-note").textContent = state.demo ? "Sample values — backend offline." : "Live event statistics from the admin API.";
  }

  async function loadData() {
    var health = { online: false };
    try { health = await api.checkHealth(); } catch (e) {}
    state.demo = api.isDemoMode(health);
    store.setDemoMode(state.demo);
    $("admin-demo-note").classList.toggle("hidden", !state.demo);
    document.querySelectorAll("[data-admin-sample]").forEach(function (el) { el.classList.toggle("hidden", !state.demo); });
    if (!state.demo) {
      try { state.overview = await api.adminOverview(); } catch (e) { state.demo = true; }
      try { var oRes = await api.adminOrders(); state.orders = Array.isArray(oRes) ? oRes : (oRes.orders || oRes.data || []); } catch (e) {}
      try { state.events = await api.adminEvents(); } catch (e) {}
    }
    renderOverview(); renderCharts(); renderTables(); renderEvents();
  }

  document.addEventListener("DOMContentLoaded", loadData);
})();
