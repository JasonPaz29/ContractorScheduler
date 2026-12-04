#!/bin/sh
set -e

python3 - <<'PY'
from run import app
from app.extensions import db

with app.app_context():
    db.create_all()
PY

exec "$@"