#!/usr/bin/env bash
# Step 6: deploy the user-profile function (tables and secret first) and try each action.
# Run again after editing src/handler.py to update the function.

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

# This function depends on the tables from step 2 and the secret from step 4.
../02-dynamodb-cli/setup.sh >/dev/null
../04-secrets/setup.sh >/dev/null

# Least-privilege permissions: only the actions and resources this code uses.
# Not enforced on the emulator; on real AWS, removing one breaks that call.
ensure_lambda_role >/dev/null
aws iam put-role-policy --role-name "$LAMBDA_ROLE_NAME" --policy-name user-profile \
  --policy-document file://policy.json

deploy_function user-profile src handler.handler \
  'Variables={USERS_TABLE=Users,EVENTS_TABLE=UserEvents,SECRET_ID=learning/dev/partner-api,LOG_LEVEL=INFO}'

for event in events/*.json; do
  echo
  echo "===================== $event"
  invoke_function user-profile "$event"
done
