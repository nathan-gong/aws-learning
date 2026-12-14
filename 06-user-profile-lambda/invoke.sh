#!/usr/bin/env bash
# Run the user-profile function with one event file, e.g.: ./invoke.sh events/1-get-user.json

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

invoke_function user-profile "${1:?usage: ./invoke.sh events/<file>.json}"
