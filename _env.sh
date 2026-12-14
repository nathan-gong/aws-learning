# Sourced by every script in this folder.
# Points the AWS CLI at the local emulator and refuses to run against real AWS.

set -euo pipefail

LEARN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Lambda runtime used by steps 5 and 6. Match what your team uses on real AWS.
PYTHON_RUNTIME="python3.12"
LAMBDA_ROLE_NAME="learning-lambda-role"

if [ ! -f "$HOME/.aws/emulator/9297.env" ]; then
  echo "Missing ~/.aws/emulator/9297.env. Set up the emulator first." >&2
  exit 1
fi
. "$HOME/.aws/emulator/9297.env"

account=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) || {
  echo "Can't reach the emulator. Is it running? Check with: docker ps" >&2
  exit 1
}
if [ "$account" != "000000000000" ]; then
  echo "Account is $account, not the emulator (000000000000). Stopping." >&2
  exit 1
fi

# Create the IAM role Lambda functions run as (once), and print its ARN.
# Note: the emulator never denies a request, so permissions are NOT enforced here.
# On real AWS, a missing permission in the role makes the call fail.
ensure_lambda_role() {
  if ! aws iam get-role --role-name "$LAMBDA_ROLE_NAME" >/dev/null 2>&1; then
    aws iam create-role --role-name "$LAMBDA_ROLE_NAME" \
      --assume-role-policy-document "file://$LEARN_ROOT/lambda-trust-policy.json" >/dev/null
  fi
  aws iam get-role --role-name "$LAMBDA_ROLE_NAME" --query Role.Arn --output text
}

# deploy_function <name> <source dir> <handler> <env vars>
# Zips the source folder and creates the function, or updates it if it exists.
deploy_function() {
  local name=$1 src=$2 handler=$3 envvars=$4
  local zipdir role_arn
  zipdir=$(mktemp -d)
  (cd "$src" && zip -qr "$zipdir/function.zip" . -x '*__pycache__*' '*.pyc')
  role_arn=$(ensure_lambda_role)

  if aws lambda get-function --function-name "$name" >/dev/null 2>&1; then
    echo "Updating $name..."
    aws lambda update-function-code --function-name "$name" \
      --zip-file "fileb://$zipdir/function.zip" >/dev/null
    aws lambda wait function-updated-v2 --function-name "$name"
    aws lambda update-function-configuration --function-name "$name" \
      --handler "$handler" --environment "$envvars" >/dev/null
    aws lambda wait function-updated-v2 --function-name "$name"
  else
    echo "Creating $name..."
    aws lambda create-function --function-name "$name" \
      --runtime "$PYTHON_RUNTIME" --role "$role_arn" --handler "$handler" \
      --zip-file "fileb://$zipdir/function.zip" --environment "$envvars" \
      --timeout 10 >/dev/null
    aws lambda wait function-active-v2 --function-name "$name"
  fi
  rm -rf "$zipdir"
  echo "Deployed $name."
}

# invoke_function <name> <event json file>
# Runs the function once and prints its logs and its response.
invoke_function() {
  local name=$1 event=$2 out logs
  out=$(mktemp)
  logs=$(aws lambda invoke --function-name "$name" --payload "fileb://$event" \
    --log-type Tail --query LogResult --output text "$out")
  echo "--- Logs (last 4 KB)"
  echo "$logs" | base64 --decode
  echo
  echo "--- Response"
  cat "$out"
  echo
  rm -f "$out"
}
