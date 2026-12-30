#!/usr/bin/env bash
set -euo pipefail
# Supervisor must not keep a broken deployment alive with a missing key.
id=$(docker run -d "${1:?image}")
trap 'docker rm -f "$id" >/dev/null' EXIT
for attempt in {1..30}; do
  if [[ $(docker inspect -f '{{.State.Status}}' "$id") == exited ]]; then break; fi
  sleep 2
done
[[ $(docker inspect -f '{{.State.ExitCode}}' "$id") == 1 ]]
docker logs "$id" 2>&1 | grep JWT_SECRET_KEY >/dev/null
docker rm "$id" >/dev/null
trap - EXIT

export JWT_SECRET_KEY="$(openssl rand -hex 32)"
export JOBHUNTER_PASSWORD="$(openssl rand -hex 24)"
id=$(docker run -d --rm -e JWT_SECRET_KEY -e JOBHUNTER_PASSWORD \
  -e JOBHUNTER_USERNAME=owner -e ALLOW_REGISTRATION=false "${1:?image}")
trap 'docker rm -f "$id" >/dev/null' EXIT
for attempt in {1..60}; do
  if docker exec "$id" curl -fsS http://localhost:8000/health 2>/dev/null; then
    docker exec -i "$id" python - <<'PY'
import os
import requests

url = "http://localhost:8000/auth/"
login = requests.post(url + "login", json={
    "username_or_email": "owner", "password": os.environ["JOBHUNTER_PASSWORD"]
}, timeout=5)
login.raise_for_status()
headers = {"Authorization": "Bearer " + login.json()["access_token"]}
requests.get(url + "me", headers=headers, timeout=5).raise_for_status()
PY
    exit 0
  fi
  sleep 2
done
echo "Backend did not become healthy" >&2
exit 1
