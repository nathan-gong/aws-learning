#!/usr/bin/env bash
# Invoke the function directly, without the bridge, e.g.: ./invoke.sh events/register.json

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

invoke_function mobile-backend "${1:?usage: ./invoke.sh events/<file>.json}"
