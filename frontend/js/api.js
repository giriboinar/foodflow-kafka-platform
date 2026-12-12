/* FoodFlow API client — handwritten fetch wrapper. Backend is built separately; no integration has been verified yet. */
(function () {
  "use strict";

  var API_BASE = "/api";

  function ApiOffline(message) {
    var err = new Error(message || "Backend offline");
    err.name = "ApiOffline";
    err.isOffline = true;
    return err;
  }

  function getToken() {
    try { return localStorage.getItem("foodflow_token") || ""; } catch (e) { return ""; }
  }

  function setToken(token) {
    try {
      if (token) { localStorage.setItem("foodflow_token", token); }
      else { localStorage.removeItem("foodflow_token"); }
    } catch (e) { /* storage unavailable */ }
  }

  function buildQuery(params) {
    if (!params) { return ""; }
    var parts = [];
    Object.keys(params).forEach(function (key) {
      var value = params[key];
      if (value === undefined || value === null || value === "") { return; }
      parts.push(encodeURIComponent(key) + "=" + encodeURIComponent(String(value)));
    });
    return parts.length ? "?" + parts.join("&") : "";
  }

  async function request(path, options) {
    options = options || {};
    var headers = { "Content-Type": "application/json" };
    var token = getToken();
    if (token) { headers["Authorization"] = "Bearer " + token; }
    var init = {
      method: options.method || "GET",
      headers: headers,
      credentials: "same-origin"
    };
    if (options.body !== undefined) { init.body = JSON.stringify(options.body); }
    var response;
    try {
      response = await fetch(API_BASE + path, init);
    } catch (networkError) {
      throw ApiOffline("Network error reaching " + API_BASE + path + ". Backend offline — showing sample data.");
    }
    var text = "";
    try { text = await response.text(); } catch (e) { text = ""; }
    var data = null;
    if (text) {
      try { data = JSON.parse(text); } catch (e) { data = { raw: text }; }
    }
    if (!response.ok) {
      var err = new Error((data && (data.message || data.error)) || ("Request failed: " + response.status));
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function get(path, params) { return request(path + buildQuery(params || {}), { method: "GET" }); }
  function post(path, body) { return request(path, { method: "POST", body: body || {} }); }
  function put(path, body) { return request(path, { method: "PUT", body: body || {} }); }

  async function checkHealth() {
    try {
      var result = await get("/health");
      return { online: true, data: result };
    } catch (e) {
      return { online: false, error: e };
    }
  }

  function isDemoMode(healthResult) {
    return !healthResult || healthResult.online !== true;
  }

  var api = {
    base: API_BASE,
    ApiOffline: ApiOffline,
    getToken: getToken,
    setToken: setToken,
    request: request,
    get: get,
    post: post,
    put: put,
    checkHealth: checkHealth,
    isDemoMode: isDemoMode,
    health: function () { return get("/health"); },
    register: function (payload) { return post("/auth/register", payload); },
    login: function (payload) { return post("/auth/login", payload); },
    me: function () { return get("/auth/me"); },
    listAddresses: function () { return get("/addresses"); },
    addAddress: function (payload) { return post("/addresses", payload); },
    listRestaurants: function (params) { return get("/restaurants", params); },
    getRestaurant: function (id) { return get("/restaurants/" + encodeURIComponent(id)); },
    getRestaurantMenu: function (id) { return get("/restaurants/" + encodeURIComponent(id) + "/menu"); },
    searchMenu: function (q) { return get("/menu/search", { q: q }); },
    createOrder: function (payload) { return post("/orders", payload); },
    listOrders: function () { return get("/orders"); },
    getOrder: function (id) { return get("/orders/" + encodeURIComponent(id)); },
    cancelOrder: function (id) { return post("/orders/" + encodeURIComponent(id) + "/cancel", {}); },
    getOrderTracking: function (id) { return get("/orders/" + encodeURIComponent(id) + "/tracking"); },
    restaurantOrders: function () { return get("/restaurant/orders"); },
    restaurantAcceptOrder: function (id) { return post("/restaurant/orders/" + encodeURIComponent(id) + "/accept", {}); },
    restaurantRejectOrder: function (id) { return post("/restaurant/orders/" + encodeURIComponent(id) + "/reject", {}); },
    restaurantOrderStatus: function (id, status) { return post("/restaurant/orders/" + encodeURIComponent(id) + "/status", { status: status }); },
    restaurantMenu: function () { return get("/restaurant/menu"); },
    updateRestaurantMenuItem: function (id, payload) { return put("/restaurant/menu/" + encodeURIComponent(id), payload); },
    restaurantStats: function () { return get("/restaurant/stats"); },
    setDeliveryAvailability: function (available) { return post("/delivery/availability", { available: available }); },
    deliveryAssigned: function () { return get("/delivery/assigned"); },
    deliveryAccept: function (id) { return post("/delivery/orders/" + encodeURIComponent(id) + "/accept", {}); },
    deliveryPickup: function (id) { return post("/delivery/orders/" + encodeURIComponent(id) + "/pickup", {}); },
    deliveryDeliver: function (id) { return post("/delivery/orders/" + encodeURIComponent(id) + "/deliver", {}); },
    deliveryLocation: function (payload) { return post("/delivery/location", payload); },
    deliveryHistory: function () { return get("/delivery/history"); },
    deliveryEarnings: function () { return get("/delivery/earnings"); },
    adminOverview: function () { return get("/admin/overview"); },
    adminOrders: function () { return get("/admin/orders"); },
    adminEvents: function () { return get("/admin/events"); },
    notifications: function () { return get("/notifications"); }
  };

  window.FoodFlowApi = api;
  window.ApiOffline = ApiOffline;
})();
