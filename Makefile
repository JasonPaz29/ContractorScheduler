PYTHON ?= python3

.PHONY: venv
venv:
	$(PYTHON) -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt
	
.PHONY: docker-build
docker-build:
	docker build -t my-app:latest .

.PHONY: run-app
run-app:
	docker run -d -p 5001:5001 --name my-app \
	-v itscheduler-data:/app/instance \
	my-app:latest 