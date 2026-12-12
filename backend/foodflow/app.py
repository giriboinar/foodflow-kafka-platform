"""FoodFlow API + static frontend.

Services are separate Python modules with separate SQLite files,
connected by Kafka topics through the transactional outbox. When
RUN_CONSUMERS=1 the app also runs the outbox relay and one consumer
thread per consumer group, so the full order lifecycle works from a
single process for local development. In production each consumer
group would be its own deployment.
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, db, events, security
from .consumer import ServiceConsumer
from .outbox import OutboxRelay
from .services import customers as customer_service
from .services import delivery as delivery_service
from .services import notifications as notification_service
from .services import orders as order_service
from .services import payments as payment_service
from .services import restaurants as restaurant_service
from .services import tracking as tracking_service
from .services import delivery as delivery_svc

log = logging.getLogger("foodflow.app")

_THREADS: list = []


# ---------------------------------------------------------------- auth
def current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    user = security.get_user_by_token(authorization[7:])
    if user is None:
        raise HTTPException(status_code=401, detail="invalid or expired token")
    return user


def require_role(*roles: str):
    def _check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="role not allowed")
        return user

    return _check


# ---------------------------------------------------------------- models
class RegisterBody(BaseModel):
    name: str
    email: str
    password: str
    role: str = "customer"
    phone: str = ""


class LoginBody(BaseModel):
    email: str
    password: str


class AddressBody(BaseModel):
    label: str
    line1: str
    area: str
    city: str = "Bengaluru"
    pincode: str


class OrderItemBody(BaseModel):
    menu_item_id: int
    qty: int = 1
    options: str = ""


class CreateOrderBody(BaseModel):
    restaurant_id: int
    items: list[OrderItemBody]
    address_id: int | None = None
    coupon: str = ""
    payment_method: str = "UPI"
    payment_simulate: str = "success"


class MenuUpdateBody(BaseModel):
    price: int | None = None
    available: bool | None = None


class StatusBody(BaseModel):
    status: str


class AvailabilityBody(BaseModel):
    available: bool


class LocationBody(BaseModel):
    order_id: int
    lat: float
    lng: float


# ---------------------------------------------------------------- consumers
def _dispatch_to_orders(event: dict) -> None:
    if event["event_type"] == "payment-completed":
        order_service.handle_payment_completed(event)
    elif event["event_type"] == "payment-failed":
        order_service.handle_payment_failed(event)


def _dispatch_notifications(event: dict) -> None:
    if event["event_type"] == "notification-events":
        notification_service.handle_notification_event(event)
    elif event["event_type"] == "customer-registered":
        customer_service.handle_customer_registered(event)


def _handle_restaurant_received(event: dict) -> None:
    """Tell the restaurant owner: a new order arrived (in-app notice)."""
    payload = event["payload"]
    restaurant = restaurant_service.get_restaurant(payload["restaurant_id"])
    if restaurant is None or not restaurant.get("owner_id"):
        return
    conn = db.connect("notifications")
    try:
        conn.execute(
            "INSERT INTO notifications (user_id, order_id, title, body, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (restaurant["owner_id"], event.get("order_id"), "New order received",
             f"Order #{event.get('order_id')} of Rs {payload.get('total')} is waiting.",
             event["timestamp"]),
        )
        conn.commit()
    finally:
        conn.close()


def _retry_dispatch(event: dict) -> None:
    """Re-run the original handler for an event from order-retry."""
    event_type = event["event_type"]
    if event_type == "order-created":
        payment_service.handle_order_created(event)
    elif event_type in ("payment-completed", "payment-failed"):
        _dispatch_to_orders(event)
    elif event_type == "food-ready":
        delivery_service.handle_food_ready(event)
    elif event_type in ("notification-events", "customer-registered"):
        _dispatch_notifications(event)
    elif event_type in tracking_service.LIFECYCLE_TOPICS:
        tracking_service.handle_event(event)
    else:
        raise ValueError(f"no retry handler for {event_type}")


def _record_dlq(event: dict) -> None:
    conn = db.connect("tracking")
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS dlq_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT,
                event_type TEXT, payload TEXT, created_at TEXT)"""
        )
        import json as _json

        conn.execute(
            "INSERT INTO dlq_events (event_id, event_type, payload, created_at)"
            " VALUES (?, ?, ?, ?)",
            (event["event_id"], event["event_type"], _json.dumps(event), event["timestamp"]),
        )
        conn.commit()
    finally:
        conn.close()
    log.warning("DLQ: %s order %s", event["event_type"], event.get("order_id"))


def start_background_threads() -> None:
    if not config.run_consumers():
        return
    relay = OutboxRelay()
    relay.start()
    _THREADS.append(relay)
    consumers = [
        ServiceConsumer("foodflow-payments", ["order-created"], payment_service.handle_order_created),
        ServiceConsumer("foodflow-orders", ["payment-completed", "payment-failed"], _dispatch_to_orders),
        ServiceConsumer("foodflow-restaurant", ["restaurant-order-received"], _handle_restaurant_received),
        ServiceConsumer("foodflow-delivery", ["food-ready"], delivery_service.handle_food_ready),
        ServiceConsumer("foodflow-notifications", ["notification-events", "customer-registered"],
                        _dispatch_notifications),
        ServiceConsumer("foodflow-tracking", sorted(tracking_service.LIFECYCLE_TOPICS),
                        tracking_service.handle_event),
        ServiceConsumer("foodflow-retry", ["order-retry"], _retry_dispatch),
        ServiceConsumer("foodflow-dlq", ["order-dead-letter"], _record_dlq),
    ]
    for consumer in consumers:
        try:
            consumer.start()
            _THREADS.append(consumer)
        except Exception as exc:
            log.warning("consumer %s failed to start: %s", consumer.group_id, exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_all()
    start_background_threads()
    yield
    for thread in _THREADS:
        try:
            thread.stop()
        except Exception:
            pass


app = FastAPI(title="FoodFlow", version="1.0.0",
              description="FoodFlow — Good Food. Fast Delivery. Event-driven food delivery platform.",
              lifespan=lifespan)


# ---------------------------------------------------------------- health/meta
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "foodflow", "kafka_enabled": config.kafka_enabled()}


@app.get("/api/metrics", response_class=PlainTextResponse)
def metrics():
    lines = []
    try:
        conn = db.connect("orders")
        n_orders = conn.execute("SELECT COUNT(*) AS n FROM orders").fetchone()["n"]
        published = conn.execute(
            "SELECT COUNT(*) AS n FROM outbox WHERE published = 1").fetchone()["n"]
        pending = conn.execute(
            "SELECT COUNT(*) AS n FROM outbox WHERE published = 0").fetchone()["n"]
        conn.close()
    except Exception:
        n_orders, published, pending = 0, 0, 0
    lines.append(f"foodflow_orders_total {n_orders}")
    lines.append(f"foodflow_events_published_total {published}")
    lines.append(f"foodflow_events_pending_total {pending}")
    try:
        conn = db.connect("tracking")
        dlq = conn.execute("SELECT COUNT(*) AS n FROM dlq_events").fetchone()["n"]
        conn.close()
    except Exception:
        dlq = 0
    lines.append(f"foodflow_dlq_total {dlq}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- auth
@app.post("/api/auth/register")
def register(body: RegisterBody):
    try:
        user = customer_service.register(body.name, body.email, body.password, body.role, body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=400, detail="email already registered")
    token = security.create_session(user["id"])
    return {"user": user, "token": token}


@app.post("/api/auth/login")
def login(body: LoginBody):
    user = customer_service.authenticate(body.email, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid email or password")
    token = security.create_session(user["id"])
    public = {k: user[k] for k in ("id", "name", "email", "role", "phone")}
    return {"user": public, "token": token}


@app.post("/api/auth/logout")
def logout(user: dict = Depends(current_user), authorization: str | None = Header(default=None)):
    security.delete_session(authorization[7:])
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@app.get("/api/addresses")
def get_addresses(user: dict = Depends(current_user)):
    return customer_service.list_addresses(user["id"])


@app.post("/api/addresses")
def add_address(body: AddressBody, user: dict = Depends(current_user)):
    return customer_service.add_address(user["id"], body.label, body.line1, body.area, body.city,
                                        body.pincode)


@app.get("/api/notifications")
def notifications(user: dict = Depends(current_user)):
    return notification_service.list_notifications(user["id"])


# ---------------------------------------------------------------- discovery
@app.get("/api/restaurants")
def restaurants(search: str = "", cuisine: str = "", veg: bool = False, sort: str = "rating"):
    return restaurant_service.list_restaurants(search, cuisine, veg, sort)


@app.get("/api/restaurants/{restaurant_id}")
def restaurant_detail(restaurant_id: int):
    restaurant = restaurant_service.get_restaurant(restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="restaurant not found")
    return restaurant


@app.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(restaurant_id: int):
    if restaurant_service.get_restaurant(restaurant_id) is None:
        raise HTTPException(status_code=404, detail="restaurant not found")
    return restaurant_service.get_menu(restaurant_id)


@app.get("/api/menu/search")
def menu_search(q: str = ""):
    return restaurant_service.search_menu(q)


# ---------------------------------------------------------------- orders
@app.post("/api/orders")
def create_order(body: CreateOrderBody, user: dict = Depends(current_user),
                 idempotency_key: str | None = Header(default=None)):
    try:
        return order_service.create_order(
            customer_id=user["id"], restaurant_id=body.restaurant_id,
            items=[item.model_dump() for item in body.items],
            address_id=body.address_id, coupon=body.coupon,
            payment_method=body.payment_method, idempotency_key=idempotency_key,
            payment_simulate=body.payment_simulate)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/orders")
def my_orders(user: dict = Depends(current_user)):
    orders = order_service.list_orders(user["id"])
    return [order_service.get_order(o["id"]) for o in orders]


@app.get("/api/orders/{order_id}")
def order_detail(order_id: int, user: dict = Depends(current_user)):
    order = order_service.get_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    if user["role"] == "customer" and order["customer_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="not your order")
    return order


@app.post("/api/orders/{order_id}/cancel")
def cancel(order_id: int, user: dict = Depends(current_user)):
    try:
        return order_service.cancel_order(order_id, user["id"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/orders/{order_id}/tracking")
def tracking(order_id: int, user: dict = Depends(current_user)):
    order = order_service.get_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    delivery = delivery_svc._delivery_for_order(order_id)
    route = []
    if delivery and delivery.get("pickup_lat") is not None:
        route = delivery_svc.interpolate_route(
            (delivery["pickup_lat"], delivery["pickup_lng"]),
            (delivery["drop_lat"], delivery["drop_lng"]))
    return {"order": order, "trail": tracking_service.trail(order_id),
            "delivery": delivery, "route": route, "simulated": True}


# ---------------------------------------------------------------- restaurant portal
@app.get("/api/restaurant/orders")
def restaurant_orders(user: dict = Depends(require_role("owner", "admin"))):
    owner_id = None if user["role"] == "admin" else user["id"]
    orders = restaurant_service.restaurant_orders(owner_id)
    return [order_service.get_order(o["id"]) for o in orders]


@app.post("/api/restaurant/orders/{order_id}/accept")
def restaurant_accept(order_id: int, user: dict = Depends(require_role("owner", "admin"))):
    try:
        return restaurant_service.accept_order(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/restaurant/orders/{order_id}/reject")
def restaurant_reject(order_id: int, user: dict = Depends(require_role("owner", "admin"))):
    try:
        return restaurant_service.reject_order(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/restaurant/orders/{order_id}/status")
def restaurant_status(order_id: int, body: StatusBody,
                      user: dict = Depends(require_role("owner", "admin"))):
    try:
        return restaurant_service.set_status(order_id, body.status)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.get("/api/restaurant/menu")
def restaurant_menu_manage(user: dict = Depends(require_role("owner", "admin"))):
    items = []
    for restaurant in restaurant_service.list_restaurants():
        if user["role"] == "admin" or restaurant.get("owner_id") == user["id"]:
            for item in restaurant_service.get_menu(restaurant["id"]):
                item["restaurant_name"] = restaurant["name"]
                items.append(item)
    return items


@app.put("/api/restaurant/menu/{item_id}")
def restaurant_menu_update(item_id: int, body: MenuUpdateBody,
                           user: dict = Depends(require_role("owner", "admin"))):
    try:
        return restaurant_service.update_menu_item(item_id, body.price, body.available)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/restaurant/stats")
def restaurant_stats(user: dict = Depends(require_role("owner", "admin"))):
    owner_id = None if user["role"] == "admin" else user["id"]
    return restaurant_service.stats(owner_id)


# ---------------------------------------------------------------- delivery portal
@app.post("/api/delivery/availability")
def delivery_availability(body: AvailabilityBody, user: dict = Depends(require_role("partner", "admin"))):
    delivery_service.set_availability(user["id"], body.available)
    return {"partner_id": user["id"], "available": body.available}


@app.get("/api/delivery/assigned")
def delivery_assigned(user: dict = Depends(require_role("partner", "admin"))):
    return delivery_service.assigned_deliveries(user["id"])


@app.post("/api/delivery/orders/{order_id}/accept")
def delivery_accept(order_id: int, user: dict = Depends(require_role("partner", "admin"))):
    try:
        return delivery_service.accept_delivery(order_id, user["id"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/delivery/orders/{order_id}/pickup")
def delivery_pickup(order_id: int, user: dict = Depends(require_role("partner", "admin"))):
    try:
        return delivery_service.pickup_order(order_id, user["id"])
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/delivery/orders/{order_id}/deliver")
def delivery_deliver(order_id: int, user: dict = Depends(require_role("partner", "admin"))):
    try:
        return delivery_service.deliver_order(order_id, user["id"])
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/delivery/location")
def delivery_location(body: LocationBody, user: dict = Depends(require_role("partner", "admin"))):
    return delivery_service.record_location(body.order_id, body.lat, body.lng)


@app.get("/api/delivery/history")
def delivery_history(user: dict = Depends(require_role("partner", "admin"))):
    return delivery_service.history(user["id"])


@app.get("/api/delivery/earnings")
def delivery_earnings(user: dict = Depends(require_role("partner", "admin"))):
    return delivery_service.earnings(user["id"])


# ---------------------------------------------------------------- admin
@app.get("/api/admin/overview")
def admin_overview(user: dict = Depends(require_role("admin"))):
    users = customer_service.list_users()
    restaurants = restaurant_service.list_restaurants()
    orders = order_service.list_orders()
    delivered = [o for o in orders if o["status"] == "DELIVERED"]
    return {
        "customers": len([u for u in users if u["role"] == "customer"]),
        "restaurants": len(restaurants),
        "partners": len([u for u in users if u["role"] == "partner"]),
        "orders": len(orders),
        "revenue": sum(o["total"] for o in delivered),
        "delivered": len(delivered),
    }


@app.get("/api/admin/orders")
def admin_orders(user: dict = Depends(require_role("admin"))):
    return [order_service.get_order(o["id"]) for o in order_service.list_orders()]


@app.get("/api/admin/events")
def admin_events(user: dict = Depends(require_role("admin"))):
    stats = {}
    for service in ("orders", "payments", "restaurants", "delivery"):
        conn = db.connect(service)
        try:
            rows = conn.execute(
                "SELECT topic, published, COUNT(*) AS n FROM outbox GROUP BY topic, published"
            ).fetchall()
            for row in rows:
                stats.setdefault(row["topic"], {})["published" if row["published"] else "pending"] = row["n"]
        finally:
            conn.close()
    try:
        conn = db.connect("tracking")
        dlq = conn.execute("SELECT COUNT(*) AS n FROM dlq_events").fetchone()["n"]
        conn.close()
    except Exception:
        dlq = 0
    return {"topics": stats, "dlq_total": dlq,
            "consumer_lag": "run scripts/check-lag.sh for live lag",
            "order_stats": tracking_service.stats()}


# ---------------------------------------------------------------- static frontend
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
