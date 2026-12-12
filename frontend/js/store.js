/* FoodFlow client-side state: cart in localStorage, auth helpers, demo flag. */
(function () {
  "use strict";

  var CART_KEY = "foodflow_cart";
  var USER_KEY = "foodflow_user";
  var DEMO_KEY = "foodflow_demo_mode";
  var LOCATION_KEY = "foodflow_location";

  function readJson(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) { return fallback; }
  }
  function writeJson(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage unavailable */ }
  }

  function getCart() {
    var cart = readJson(CART_KEY, []);
    return Array.isArray(cart) ? cart : [];
  }
  function saveCart(cart) { writeJson(CART_KEY, cart); }
  function clearCart() { saveCart([]); }
  function cartCount() {
    return getCart().reduce(function (sum, item) { return sum + (item.qty || 0); }, 0);
  }
  function cartSubtotal() {
    return getCart().reduce(function (sum, item) { return sum + (item.price || 0) * (item.qty || 0); }, 0);
  }
  function addToCart(item, qty, options) {
    var cart = getCart();
    var key = String(item.id) + "|" + JSON.stringify(options || {});
    var found = null;
    cart.forEach(function (entry) {
      if (String(entry.id) + "|" + JSON.stringify(entry.options || {}) === key) { found = entry; }
    });
    if (found) { found.qty += (qty || 1); }
    else {
      cart.push({
        id: item.id, name: item.name, price: item.price,
        image: item.image || item.imageUrl || "",
        restaurant_id: item.restaurant_id, restaurant_name: item.restaurant_name || "",
        veg: !!item.veg, qty: qty || 1, options: options || {}
      });
    }
    saveCart(cart);
    return cart;
  }
  function setQty(cartKey, qty) {
    var cart = getCart().filter(function (entry) {
      var key = String(entry.id) + "|" + JSON.stringify(entry.options || {});
      if (key === cartKey) { entry.qty = qty; }
      return entry.qty > 0;
    });
    saveCart(cart);
    return cart;
  }
  function removeFromCart(cartKey) {
    var cart = getCart().filter(function (entry) {
      return (String(entry.id) + "|" + JSON.stringify(entry.options || {})) !== cartKey;
    });
    saveCart(cart);
    return cart;
  }

  function getUser() { return readJson(USER_KEY, null); }
  function setUser(user) {
    if (user) { writeJson(USER_KEY, user); }
    else { try { localStorage.removeItem(USER_KEY); } catch (e) {} }
  }
  function isLoggedIn() { return !!getUser(); }
  function logout() {
    setUser(null);
    if (window.FoodFlowApi) { window.FoodFlowApi.setToken(""); }
    try { localStorage.removeItem("foodflow_token"); } catch (e) {}
  }

  function isDemoMode() { return readJson(DEMO_KEY, false) === true; }
  function setDemoMode(value) { writeJson(DEMO_KEY, !!value); }
  function getLocation() {
    try { return localStorage.getItem(LOCATION_KEY) || "Indiranagar"; } catch (e) { return "Indiranagar"; }
  }
  function setLocation(value) {
    try { localStorage.setItem(LOCATION_KEY, value); } catch (e) {}
  }

  function money(amount) {
    var n = Number(amount) || 0;
    return "\u20B9" + n.toLocaleString("en-IN");
  }

  function couponDiscount(code, subtotal) {
    var normalized = String(code || "").trim().toUpperCase();
    if (normalized === "FRESH50") { return Math.min(Math.round(subtotal * 0.5), 100); }
    if (normalized === "WELCOME100") { return subtotal > 299 ? 100 : 0; }
    return 0;
  }
  function billDetails(subtotal, couponCode) {
    var discount = couponDiscount(couponCode, subtotal);
    var afterDiscount = Math.max(0, subtotal - discount);
    var gst = Math.round(afterDiscount * 0.05);
    var deliveryFee = afterDiscount === 0 ? 0 : (afterDiscount >= 499 ? 0 : 30);
    var total = afterDiscount + gst + deliveryFee;
    return { subtotal: subtotal, discount: discount, gst: gst, deliveryFee: deliveryFee, total: total };
  }

  window.FoodFlowStore = {
    getCart: getCart, saveCart: saveCart, clearCart: clearCart,
    cartCount: cartCount, cartSubtotal: cartSubtotal,
    addToCart: addToCart, setQty: setQty, removeFromCart: removeFromCart,
    getUser: getUser, setUser: setUser, isLoggedIn: isLoggedIn, logout: logout,
    isDemoMode: isDemoMode, setDemoMode: setDemoMode,
    getLocation: getLocation, setLocation: setLocation,
    money: money, couponDiscount: couponDiscount, billDetails: billDetails
  };
})();
