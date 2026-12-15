#!/usr/bin/env bash
# Step 7: create the table and key, deploy the mobile-backend function, and check /health.
# Run again after editing anything in src/ to update the function.

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

./setup.sh

ensure_lambda_role >/dev/null
aws iam put-role-policy --role-name "$LAMBDA_ROLE_NAME" --policy-name mobile-backend \
  --policy-document file://policy.json

deploy_function mobile-backend src handler.handler \
  'Variables={ACCOUNTS_TABLE=Accounts,JWT_SECRET_ID=learning/dev/mobile-jwt-key,TOKEN_TTL_SECONDS=3600,LOG_LEVEL=INFO}'

invoke_function mobile-backend events/health.json

cat <<'EOF'

Next:
  ./07-mobile-backend/bridge.sh          # terminal 1: HTTP on 127.0.0.1:8080
  ./07-mobile-backend/smoke-test.sh      # terminal 2: check every route
Then run the app in Xcode.
EOF
