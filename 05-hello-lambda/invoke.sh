#!/usr/bin/env bash
# Run the hello function with an event file (default: events/hello.json).

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

invoke_function hello "${1:-events/hello.json}"
