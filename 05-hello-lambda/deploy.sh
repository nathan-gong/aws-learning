#!/usr/bin/env bash
# Step 5: deploy the hello function and run it once.
# Run again after editing src/handler.py to update the function.

. "$(dirname "$0")/../_env.sh"
cd "$(dirname "$0")"

# The role must allow writing logs. Not enforced on the emulator; required on real AWS.
ensure_lambda_role >/dev/null
aws iam put-role-policy --role-name "$LAMBDA_ROLE_NAME" --policy-name hello-logs \
  --policy-document file://policy.json

# handler "handler.handler" means: file handler.py, function handler.
deploy_function hello src handler.handler 'Variables={GREETING=Hello,LOG_LEVEL=INFO}'

invoke_function hello events/hello.json

cat <<'EOF'

Next:
  - Edit events/hello.json and run ./invoke.sh again.
  - Change LOG_LEVEL to DEBUG in this script, rerun it, and compare the logs.
  - See the stored logs: aws logs tail /aws/lambda/hello
EOF
