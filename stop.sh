#!/usr/bin/env bash
# Stop the AWS Emulator and Colima. All emulator data (tables, secrets, Lambdas) is deleted.
# Safe to run again: it skips whatever is already stopped.
#
#   ./stop.sh            stop the emulator and Colima
#   ./stop.sh --keep-vm  stop only the emulator; leave Colima running (faster next start)

set -euo pipefail

NAME=aws-emulator
keep_vm=false

for arg in "$@"; do
  case "$arg" in
    --keep-vm) keep_vm=true ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg (try --help)" >&2; exit 1 ;;
  esac
done

if ! colima status >/dev/null 2>&1; then
  echo "Colima isn't running, so the emulator isn't either. Nothing to stop."
  exit 0
fi

if [ -n "$(docker ps -q --filter "name=^${NAME}$")" ]; then
  echo "Stopping the emulator..."
  docker stop "$NAME" >/dev/null
  echo "Emulator stopped; its data is gone."
else
  echo "The emulator isn't running."
fi

if $keep_vm; then
  echo "Leaving Colima running."
else
  echo "Stopping Colima..."
  colima stop
  echo "Colima stopped."
fi
