.PHONY: run seed test kafka-topics lag clean

run:
	KAFKA_BOOTSTRAP_SERVERS=localhost:9094 RUN_CONSUMERS=1 python run.py

seed:
	python -c "import sys; sys.path.insert(0, 'backend'); from foodflow.seed import seed; print(seed())"

test:
	python -m pytest tests/unit -v

test-all:
	python -m pytest tests/ -v

kafka-topics:
	BOOTSTRAP_SERVERS=localhost:9094 ./infrastructure/create-topics.sh

lag:
	BOOTSTRAP_SERVERS=localhost:9094 ./scripts/check-lag.sh

clean:
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
	rm -f data/*.db
