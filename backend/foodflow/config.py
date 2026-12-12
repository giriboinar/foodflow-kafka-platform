"""FoodFlow configuration.

Every setting is read from the environment at call time (never frozen at
import time) so tests can point the app at a temporary data directory
through FOODFLOW_DATA_DIR.
"""
import os

SERVICE_NAMES = (
    "customers",
    "orders",
    "payments",
    "restaurants",
    "delivery",
    "notifications",
    "tracking",
)


def get_data_dir() -> str:
    return os.environ.get("FOODFLOW_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "data"))


def get_bootstrap_servers() -> str:
    return os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9094")


def kafka_enabled() -> bool:
    return os.environ.get("KAFKA_ENABLED", "1") == "1"


def run_consumers() -> bool:
    return os.environ.get("RUN_CONSUMERS", "0") == "1"


def get_session_days() -> int:
    return int(os.environ.get("SESSION_DAYS", "7"))


# The 18 event topics of the FoodFlow platform. The topic name IS the
# event type for every domain event except retries / DLQ routing.
TOPICS = [
    "customer-registered",
    "order-created",
    "payment-initiated",
    "payment-completed",
    "payment-failed",
    "restaurant-order-received",
    "restaurant-order-accepted",
    "restaurant-order-rejected",
    "food-preparing",
    "food-ready",
    "delivery-assigned",
    "delivery-location-updated",
    "order-picked-up",
    "order-delivered",
    "order-cancelled",
    "notification-events",
    "order-retry",
    "order-dead-letter",
]

# Output topic of the stream-aggregation job (not one of the 18 inputs).
STATS_TOPIC = "order-stats"

MAX_RETRIES = 3

# Order state machine. Keys are the current status, values the statuses
# that may legally follow. Terminal: DELIVERED, REJECTED, CANCELLED.
ORDER_TRANSITIONS = {
    "PLACED": {"PAYMENT_CONFIRMED", "CANCELLED"},
    "PAYMENT_CONFIRMED": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY", "CANCELLED"},
    "READY": {"ASSIGNED"},
    "ASSIGNED": {"PICKED_UP"},
    "PICKED_UP": {"DELIVERED"},
    "DELIVERED": set(),
    "REJECTED": set(),
    "CANCELLED": set(),
}

# Statuses a customer may cancel from (cancellation rules).
CANCELLABLE_STATUSES = {"PLACED", "PAYMENT_CONFIRMED"}

COUPONS = {
    # code: (kind, value, max_discount, min_order)
    "FRESH50": ("percent", 50, 100, 0),
    "WELCOME100": ("flat", 100, 100, 299),
}

GST_PERCENT = 5
DELIVERY_FEE = 30
FREE_DELIVERY_ABOVE = 499
