# IT Scheduler

IT Scheduler is a Flask app for booking IT service appointments. Contractors can publish a schedule and confirm, decline, reschedule, or cancel appointments. Customers can browse contractor schedules and manage their own requests. The app can send appointment updates by email when SMTP is configured.

## Run locally

From the repository root, use Python 3.15 and Make to install dependencies and create the tables for a fresh local database.

```sh
make venv
.venv/bin/python -m flask --app run:app shell <<'PY'
from app.extensions import db
db.create_all()
PY
.venv/bin/python run.py
```

Open [http://localhost:5001](http://localhost:5001) and create an account. To try both sides of booking, create a contractor account and publish a schedule, then sign in as a customer and request a time.

If `python3` points to a different version, use `make venv PYTHON=python3.15` or pass the path to your Python 3.15 interpreter. You can run the commands above without activating the virtual environment.

## Configuration

The app uses SQLite at `instance/itscheduler.db` by default. You can set environment variables in your shell or put them in a root `.env` file. If you use `.env`, start the app with this command so those values are loaded before Flask reads its configuration.

```sh
.venv/bin/python -m dotenv run -- .venv/bin/python run.py
```

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Set to a random value for Flask sessions and signed tokens. |
| `DATABASE_URL` | SQLAlchemy connection URL. The default is `sqlite:///itscheduler.db`. Set this before creating the database tables to use a different database. |
| `MAIL_SERVER` | SMTP hostname. Leave it unset to skip email delivery. |
| `MAIL_PORT` | SMTP port. Defaults to `587`. |
| `MAIL_USE_TLS`, `MAIL_USE_SSL` | SMTP security settings. Defaults are `true` and `false`, respectively. |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | SMTP credentials. |
| `MAIL_DEFAULT_SENDER` | Sender address for appointment notifications. Set it to an address your SMTP provider permits. |

## Run with Docker

With Docker running, build the image, start the container, and create the tables in its SQLite database.

```sh
make docker-build
make run-app
docker exec -i my-app python -m flask --app run:app shell <<'PY'
from app.extensions import db
db.create_all()
PY
```

Open [http://localhost:5001](http://localhost:5001). Use `docker logs my-app` to view logs, `docker stop my-app` to stop the container, and `docker start my-app` to start it again. The default SQLite database stays in the container and is deleted when the container is removed. To retain data across container replacements, add `-v itscheduler-data:/app/instance` to the `docker run` command. Pass an `--env-file` at runtime if the container needs custom settings.

## Run the tests

```sh
.venv/bin/python -m unittest discover -s tests
```
