/* FoodFlow embedded fallback seed data. Used only when the backend is offline. Sample data — not live listings. */
(function () {
  "use strict";
  var Q = "?auto=format&fit=crop&w=800&q=80";
  var U = "https://images.unsplash.com/";

  var restaurants = [
    { id: "r1", name: "Biryani House", cuisine: "Biryani", area: "Indiranagar", rating: 4.6, delivery_time_min: 35, cost_for_two: 500, offer: "20% off up to \u20B9100", image: U + "photo-1517248135467-4c7edcad34c4" + Q },
    { id: "r2", name: "Pizza Palace", cuisine: "Pizza", area: "Koramangala", rating: 4.5, delivery_time_min: 30, cost_for_two: 600, offer: "Buy 1 Get 1 Free on medium pizzas", image: U + "photo-1552566626-52f8b828add9" + Q },
    { id: "r3", name: "Burger Barn", cuisine: "Burgers", area: "HSR Layout", rating: 4.4, delivery_time_min: 25, cost_for_two: 400, offer: "Flat \u20B950 off above \u20B9299", image: U + "photo-1555396273-367ea4eb4db5" + Q },
    { id: "r4", name: "South Spice", cuisine: "South Indian", area: "BTM Layout", rating: 4.7, delivery_time_min: 30, cost_for_two: 350, offer: "Free filter coffee on orders above \u20B9250", image: U + "photo-1512058564366-18510be2db19" + Q },
    { id: "r5", name: "Paneer Paradise", cuisine: "North Indian", area: "Whitefield", rating: 4.3, delivery_time_min: 40, cost_for_two: 550, offer: "15% off on North Indian combos", image: U + "photo-1546069901-ba9599a7e63c" + Q },
    { id: "r6", name: "Dessert Den", cuisine: "Desserts", area: "Indiranagar", rating: 4.6, delivery_time_min: 25, cost_for_two: 300, offer: "Dessert of the day at \u20B999", image: U + "photo-1567620905732-2d1ec7ab7445" + Q },
    { id: "r7", name: "Fry Factory", cuisine: "Snacks", area: "Koramangala", rating: 4.1, delivery_time_min: 25, cost_for_two: 300, offer: "Combo: fries + drink at \u20B9159", image: U + "photo-1512621776951-a57141f2eefd" + Q },
    { id: "r8", name: "Naan & Curries", cuisine: "North Indian", area: "HSR Layout", rating: 4.2, delivery_time_min: 45, cost_for_two: 450, offer: "Free naan basket on orders above \u20B9499", image: U + "photo-1504674900247-0877df9cc836" + Q }
  ];

  function item(id, restaurant_id, restaurant_name, name, description, price, veg, available, imageId, options) {
    return { id: id, restaurant_id: restaurant_id, restaurant_name: restaurant_name, name: name, description: description, price: price, veg: veg, available: available, image: U + imageId + Q, image_key: imageId, options: options || [] };
  }
  var spice = [{ name: "Spice level", choices: ["Mild", "Medium", "Hot"], price: 0 }, { name: "Extra cheese", choices: ["Yes"], price: 20 }];
  var mild = [{ name: "Spice level", choices: ["Mild", "Medium", "Hot"], price: 0 }];
  var addon = [{ name: "Add extra serving", choices: ["Yes"], price: 40 }];
  var sizeOpt = [{ name: "Size", choices: ["Regular", "Large"], price: 0 }, { name: "Extra cheese", choices: ["Yes"], price: 20 }];
  var sweetOpt = [{ name: "Sweetness", choices: ["Less sweet", "Regular", "Extra sweet"], price: 0 }];

  var menuItems = [
    item("m1", "r1", "Biryani House", "Chicken Biryani", "Fragrant basmati rice layered with marinated chicken, saffron and fried onions. Served with raita.", 249, false, true, "photo-1563379091339-03b21ab4a4f8", spice),
    item("m2", "r1", "Biryani House", "Mutton Biryani", "Slow-cooked mutton layered with aged basmati rice, mint and whole spices. Served with raita.", 329, false, true, "photo-1589302168068-964664d93dc0", spice),
    item("m3", "r1", "Biryani House", "Veg Biryani", "Seasonal vegetables and paneer layered with basmati rice and saffron. Served with raita.", 179, true, true, "photo-1631515243349-e0cb75fb8d3a", mild),
    item("m4", "r1", "Biryani House", "Egg Biryani", "Basmati rice layered with masala-coated boiled eggs and fried onions. Served with raita.", 199, false, false, "photo-1631452180519-c014fe946bc7", mild),
    item("m5", "r1", "Biryani House", "Chicken 65", "Fiery South Indian style fried chicken tossed with curry leaves and red chillies.", 189, false, true, "photo-1593560708920-61dd98c46a4e", mild),
    item("m6", "r2", "Pizza Palace", "Margherita Pizza", "Classic tomato sauce, mozzarella and fresh basil on a hand-tossed base.", 299, true, true, "photo-1565299624946-b28f40a0ae38", sizeOpt),
    item("m7", "r2", "Pizza Palace", "Pepperoni Pizza", "Loaded with pepperoni, mozzarella and oregano on a hand-tossed base.", 399, false, false, "photo-1513104890138-7c749659a591", sizeOpt),
    item("m8", "r2", "Pizza Palace", "Veggie Supreme Pizza", "Capsicum, onion, mushroom, sweet corn and olives with extra mozzarella.", 349, true, true, "photo-1574071318508-1cdbab80d002", sizeOpt),
    item("m9", "r2", "Pizza Palace", "Garlic Bread", "Oven-baked bread with garlic butter, herbs and a cheese topping.", 129, true, true, "photo-1565299507177-b0ac66763828", [{ name: "Extra cheese", choices: ["Yes"], price: 20 }]),
    item("m10", "r2", "Pizza Palace", "Peri Peri Fries", "Crisp fries dusted with peri peri seasoning, served with a dip.", 149, true, true, "photo-1576107232684-1279f390859f", mild),
    item("m11", "r3", "Burger Barn", "Classic Veg Burger", "Crisp vegetable patty, lettuce, tomato and house sauce in a toasted bun.", 129, true, true, "photo-1551782450-a2132b4ba21d", [{ name: "Extra cheese", choices: ["Yes"], price: 20 }]),
    item("m12", "r3", "Burger Barn", "Crispy Chicken Burger", "Crunchy fried chicken fillet with mayo, lettuce and pickles in a toasted bun.", 179, false, true, "photo-1568901346375-23c9450c58cd", [{ name: "Extra cheese", choices: ["Yes"], price: 20 }]),
    item("m13", "r3", "Burger Barn", "Double Cheese Burger", "Two patties, double cheese, caramelised onion and smoky sauce.", 219, false, true, "photo-1550547660-d9450f859349", [{ name: "Extra cheese", choices: ["Yes"], price: 20 }]),
    item("m14", "r3", "Burger Barn", "French Fries", "Golden, salted fries served hot with ketchup.", 99, true, true, "photo-1573080496219-bb080dd4f877", mild),
    item("m15", "r3", "Burger Barn", "Cold Coffee", "Blended coffee with chilled milk and a hint of chocolate.", 149, true, true, "photo-1509042239860-f550ce710b93", sweetOpt),
    item("m16", "r4", "South Spice", "Masala Dosa", "Crisp dosa filled with spiced potato masala. Served with chutney and sambar.", 99, true, true, "photo-1630383249896-424e482df921", mild),
    item("m17", "r4", "South Spice", "Idli Sambar (2 pc)", "Soft steamed rice cakes served with hot sambar and coconut chutney.", 79, true, true, "photo-1589301760014-d929f3979dbc", addon),
    item("m18", "r4", "South Spice", "Medu Vada", "Crisp lentil doughnuts served with sambar and chutney.", 69, true, true, "photo-1601050690597-df0568f70950", addon),
    item("m19", "r4", "South Spice", "South Indian Meals", "Rice, sambar, rasam, poriyal, curd and papad served on a full plate.", 199, true, true, "photo-1546833999-b9f581a1996d", mild),
    item("m20", "r4", "South Spice", "Filter Coffee", "Strong South Indian filter coffee frothed with hot milk.", 49, true, true, "photo-1495474472287-4d71bcdd2085", sweetOpt),
    item("m21", "r5", "Paneer Paradise", "Paneer Butter Masala", "Soft paneer simmered in a rich tomato-butter gravy with cream and kasuri methi.", 249, true, true, "photo-1631452180519-c014fe946bc7", spice),
    item("m22", "r5", "Paneer Paradise", "Butter Naan", "Soft tandoor-baked naan brushed with butter.", 49, true, true, "photo-1626074353765-517a681e40be", addon),
    item("m23", "r5", "Paneer Paradise", "Dal Makhani", "Black lentils simmered overnight with butter and cream.", 199, true, true, "photo-1585937421612-70a008356fbe", mild),
    item("m24", "r5", "Paneer Paradise", "Chicken Curry", "Home-style chicken curry with onion-tomato masala and fresh coriander.", 279, false, true, "photo-1565557623262-b51c2513a641", spice),
    item("m25", "r5", "Paneer Paradise", "Jeera Rice", "Fragrant basmati rice tempered with cumin and ghee.", 149, true, true, "photo-1604908176997-125f25cc6f3d", addon),
    item("m26", "r6", "Dessert Den", "Chocolate Brownie", "Warm fudge brownie served with a chocolate drizzle.", 129, true, true, "photo-1551024506-0bccd828d307", [{ name: "Add ice cream scoop", choices: ["Yes"], price: 40 }]),
    item("m27", "r6", "Dessert Den", "Vanilla Ice Cream", "Classic creamy vanilla ice cream, two scoops.", 99, true, true, "photo-1563805042-7684c019e1cb", sweetOpt),
    item("m28", "r6", "Dessert Den", "Gulab Jamun (4 pc)", "Soft khoya dumplings soaked in warm sugar syrup.", 89, true, true, "photo-1488477181946-6428a0291777", addon),
    item("m29", "r6", "Dessert Den", "Strawberry Cake Slice", "Light sponge layered with fresh cream and strawberries.", 149, true, true, "photo-1565958011703-44f9829ba187", sweetOpt),
    item("m30", "r6", "Dessert Den", "Mango Shake", "Thick shake blended from ripe mangoes and chilled milk.", 129, true, true, "photo-1544145945-f90425340c7e", sweetOpt),
    item("m31", "r7", "Fry Factory", "Masala Fries", "Fries tossed in chaat masala, onion and coriander with a tangy dip.", 119, true, true, "photo-1541592106381-b31e9677c0e5", mild),
    item("m32", "r7", "Fry Factory", "Chicken Wings", "Grilled chicken wings glazed with a spicy barbecue sauce.", 229, false, true, "photo-1606755962773-d324e0a13086", spice),
    item("m33", "r7", "Fry Factory", "Veg Sandwich", "Triple-layer sandwich with vegetables, cheese and green chutney, grilled.", 109, true, true, "photo-1600891964092-4316c288032e", [{ name: "Extra cheese", choices: ["Yes"], price: 20 }]),
    item("m34", "r7", "Fry Factory", "Samosa (2 pc)", "Crisp pastry filled with spiced potatoes and peas. Served with chutney.", 59, true, true, "photo-1626082927389-6cd097cdc6ec", addon),
    item("m35", "r7", "Fry Factory", "Fresh Lime Soda", "Sparkling lime soda with mint, served chilled.", 79, true, true, "photo-1553530666-ba11a7da3888", sweetOpt),
    item("m36", "r8", "Naan & Curries", "Butter Chicken", "Char-grilled chicken folded into a creamy tomato gravy. Served with naan.", 299, false, true, "photo-1599487488170-d11ec9c172f0", spice),
    item("m37", "r8", "Naan & Curries", "Assorted Naan Basket", "Butter naan, garlic naan and cheese naan, baked fresh in the tandoor.", 129, true, true, "photo-1596797038530-2c107229654b", addon),
    item("m38", "r8", "Naan & Curries", "Veg Korma", "Mixed vegetables in a mild cashew-based gravy with cream.", 219, true, true, "photo-1600132806370-bf17e65e942f", mild),
    item("m39", "r8", "Naan & Curries", "Tandoori Chicken", "Chicken marinated overnight in yoghurt and spices, roasted in the tandoor.", 349, false, false, "photo-1559847844-5315695dadae", spice),
    item("m40", "r8", "Naan & Curries", "Mango Lassi", "Thick yoghurt drink blended with ripe mango pulp.", 99, true, true, "photo-1572490122747-3968b75cc699", sweetOpt)
  ];

  var sampleOrders = [
    { id: "FF1001", restaurant_name: "Biryani House", status: "DELIVERED", total: 527, created_at: "2026-12-10 19:24", items: [{ name: "Chicken Biryani", qty: 2, price: 249 }] },
    { id: "FF1002", restaurant_name: "South Spice", status: "PLACED", total: 208, created_at: "2026-12-11 12:40", items: [{ name: "Masala Dosa", qty: 2, price: 99 }] },
    { id: "FF1003", restaurant_name: "Dessert Den", status: "PAYMENT_CONFIRMED", total: 258, created_at: "2026-12-11 20:05", items: [{ name: "Chocolate Brownie", qty: 2, price: 129 }] }
  ];

  var adminSample = {
    overview: { customers: 1240, restaurants: 8, partners: 96, orders: 4820, revenue: 1245600 },
    orderStatus: [
      { status: "Placed", count: 412 }, { status: "Preparing", count: 388 },
      { status: "On the way", count: 296 }, { status: "Delivered", count: 3580 },
      { status: "Cancelled", count: 144 }
    ],
    events: { total_events: 4820, topics: [{ name: "orders", lag: 0 }, { name: "payments", lag: 2 }, { name: "deliveries", lag: 0 }] }
  };

  window.FOODFLOW_SEED = {
    restaurants: restaurants,
    menuItems: menuItems,
    sampleOrders: sampleOrders,
    adminSample: adminSample,
    heroImage: U + "photo-1504674900247-0877df9cc836" + Q,
    coupons: [
      { code: "FRESH50", text: "50% off up to \u20B9100 on your first order" },
      { code: "WELCOME100", text: "Flat \u20B9100 off on orders above \u20B9299" }
    ]
  };
})();
