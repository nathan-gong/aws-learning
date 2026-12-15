#!/usr/bin/env bash
# Check every route and error code through the bridge, like the app would call them.
# Needs ./bridge.sh running. Uses a new random username each run.

set -uo pipefail

BASE="${BASE_URL:-http://127.0.0.1:8080}"
user="smoke-$RANDOM$RANDOM"
failures=0
body=""

# check <description> <expected status> <curl arguments...>
check() {
  local name=$1 expected=$2 out status
  shift 2
  out=$(curl -s -w $'\n%{http_code}' "$@") || { echo "FAIL $name: can't reach $BASE (is ./bridge.sh running?)"; exit 1; }
  status=${out##*$'\n'}
  body=${out%$'\n'*}
  if [ "$status" = "$expected" ]; then
    echo "PASS $status $name"
  else
    echo "FAIL $name: expected $expected, got $status: $body"
    failures=$((failures + 1))
  fi
}

json=(-H "Content-Type: application/json")

check "health" 200 "$BASE/health"
check "register" 201 "${json[@]}" -d "{\"username\":\"$user\",\"password\":\"pw-123\"}" "$BASE/accounts"
check "register same username" 409 "${json[@]}" -d "{\"username\":\"$user\",\"password\":\"other\"}" "$BASE/accounts"
check "register without password" 400 "${json[@]}" -d "{\"username\":\"$user\"}" "$BASE/accounts"
check "register with bad JSON" 400 "${json[@]}" -d "not json" "$BASE/accounts"
check "login with wrong password" 401 "${json[@]}" -d "{\"username\":\"$user\",\"password\":\"wrong\"}" "$BASE/login"
check "login with unknown user" 401 "${json[@]}" -d '{"username":"nobody-here","password":"x"}' "$BASE/login"
check "login" 200 "${json[@]}" -d "{\"username\":\"$user\",\"password\":\"pw-123\"}" "$BASE/login"
token=$(printf '%s' "$body" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("access_token",""))' 2>/dev/null)

check "get account" 200 -H "Authorization: Bearer $token" "$BASE/accounts"
case "$body" in
  *"\"username\": \"$user\""*) echo "PASS     account has the right username" ;;
  *) echo "FAIL account body doesn't match: $body"; failures=$((failures + 1)) ;;
esac
check "get account without token" 401 "$BASE/accounts"
check "get account with tampered token" 401 -H "Authorization: Bearer ${token%?????}AAAAA" "$BASE/accounts"
check "unknown route" 404 "$BASE/nope"

echo
if [ "$failures" -eq 0 ]; then
  echo "All checks passed."
else
  echo "$failures check(s) failed."
  exit 1
fi
