"""Run the FoodFlow backend (API + consumers + static frontend).

Usage:
    python run.py            # API on :8000, consumers + outbox relay on
    RUN_CONSUMERS=0 python run.py   # API only, no Kafka threads
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

os.environ.setdefault("RUN_CONSUMERS", "1")

if __name__ == "__main__":
    import uvicorn

    from foodflow import db
    from foodflow.seed import seed

    db.init_all()
    print("seed:", seed())
    uvicorn.run("foodflow.app:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
