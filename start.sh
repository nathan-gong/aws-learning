#!/usr/bin/env bash
# Start everything needed for the exercises: Colima, then the AWS Emulator container.
# Safe to run again: it skips whatever is already running.
#
#   ./start.sh              start (builds the image the first time)
#   ./start.sh --with-data  also recreate the practice tables and secret (steps 2 and 4)
#   ./start.sh --upgrade    rebuild the image with the latest emulator release first
#
# Telemetry is on by default. To turn it off: EMULATOR_TELEMETRY=off ./start.sh

set -euo pipefail
cd "$(dirname "$0")"

PORT=9297
NAME=aws-emulator
IMAGE=aws-emulator
with_data=false
upgrade=false

for arg in "$@"; do
  case "$arg" in
    --with-data) with_data=true ;;
    --upgrade) upgrade=true ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg (try --help)" >&2; exit 1 ;;
  esac
done

# 1. Colima (the Linux virtual machine Docker runs in)
if colima status >/dev/null 2>&1; then
  echo "Colima is already running."
else
  echo "Starting Colima..."
  colima start
fi

# 2. The emulator image
arch=$(uname -m); [ "$arch" = "x86_64" ] && arch=amd64; [ "$arch" = "aarch64" ] && arch=arm64
if $upgrade; then
  echo "Upgrading: stopping the emulator (its data is lost) and rebuilding the image..."
  docker stop "$NAME" >/dev/null 2>&1 || true
  docker build --pull --no-cache --build-arg TARGETARCH="$arch" -t "$IMAGE" emulator
elif ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "Building the emulator image (first time only)..."
  docker build --pull --build-arg TARGETARCH="$arch" -t "$IMAGE" emulator
fi

# 3. The emulator container
if [ -n "$(docker ps -q --filter "name=^${NAME}$")" ]; then
  echo "The emulator is already running."
else
  echo "Starting the emulator..."
  mkdir -p "$HOME/.aws/emulator/$PORT"   # must exist before Docker mounts it
  docker network create "$NAME" >/dev/null 2>&1 || true
  telemetry_args=()
  if [ -n "${EMULATOR_TELEMETRY:-}" ]; then
    telemetry_args=(-e "EMULATOR_TELEMETRY=$EMULATOR_TELEMETRY")
  fi
  docker run -d --rm --name "$NAME" --network "$NAME" \
    --cap-drop ALL --security-opt no-new-privileges --read-only \
    -p "127.0.0.1:$PORT:$PORT" \
    -v "$HOME/.aws/emulator/$PORT:/home/emulator/.aws/emulator/$PORT" \
    ${telemetry_args[@]+"${telemetry_args[@]}"} \
    "$IMAGE" >/dev/null
fi

# 4. Wait until it answers
printf "Waiting for the emulator"
for _ in $(seq 30); do
  if curl -sf --cacert "$HOME/.aws/emulator/$PORT/ca.pem" "https://127.0.0.1:$PORT/__admin/health" >/dev/null 2>&1; then
    echo " ready."
    break
  fi
  printf "."
  sleep 1
done
if ! curl -sf --cacert "$HOME/.aws/emulator/$PORT/ca.pem" "https://127.0.0.1:$PORT/__admin/health" >/dev/null 2>&1; then
  echo
  echo "The emulator didn't become healthy. Its log:" >&2
  docker logs "$NAME" 2>&1 | tail -20 >&2
  exit 1
fi

# 5. Practice data (optional)
if $with_data; then
  ./02-dynamodb-cli/setup.sh >/dev/null && echo "Recreated tables Users and UserEvents."
  ./04-secrets/setup.sh >/dev/null && echo "Recreated secret learning/dev/partner-api."
fi

echo
echo "Emulator: https://127.0.0.1:$PORT (version: $(docker exec "$NAME" aws-emulator -v | head -1))"
echo "For your own aws commands, run: source ~/.aws/emulator/$PORT.env"
echo "Stop everything with: ./stop.sh"
