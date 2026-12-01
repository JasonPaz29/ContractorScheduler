.PHONY: docker-build
docker-build:
	docker build -t my-app:latest .

.PHONY: run-app
run-app:
	docker run -d -p 5000:5000 --name my-flask-app my-app:latest
