#!/bin/sh
set -e

echo "Waiting for the database and applying migrations..."
attempt=0
until alembic upgrade head; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 30 ]; then
    echo "Database is not reachable after $attempt attempts - giving up." >&2
    exit 1
  fi
  echo "Database not ready yet (attempt $attempt) - retrying in 2s"
  sleep 2
done

if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  python -m app.seed
fi

exec "$@"
