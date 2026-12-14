#!/usr/bin/env bash
# Step 2: create the practice tables and sample data with the AWS CLI.
# Safe to run again: it skips tables that already exist.
# Read it top to bottom; every command is one you can also type by hand.

. "$(dirname "$0")/../_env.sh"

# --- Users: one item per user, looked up by userId (partition key only) ---
if aws dynamodb describe-table --table-name Users >/dev/null 2>&1; then
  echo "Table Users already exists."
else
  aws dynamodb create-table \
    --table-name Users \
    --attribute-definitions AttributeName=userId,AttributeType=S \
    --key-schema AttributeName=userId,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST >/dev/null
  aws dynamodb wait table-exists --table-name Users
  echo "Created table Users."
fi

# put-item replaces the whole item if the key already exists.
# Type codes: S = string, N = number (sent as a string), BOOL = true/false.
aws dynamodb put-item --table-name Users \
  --item '{"userId":{"S":"u1"},"name":{"S":"Ada"},"county":{"S":"Denver"},"age":{"N":"36"}}'
aws dynamodb put-item --table-name Users \
  --item '{"userId":{"S":"u2"},"name":{"S":"Grace"},"county":{"S":"Boulder"},"verified":{"BOOL":true}}'
echo "Wrote users u1 and u2."

# --- UserEvents: many items per user, sorted by time (partition key + sort key) ---
# With a sort key, "all events for u1" or "u1's events in December" is a fast query.
if aws dynamodb describe-table --table-name UserEvents >/dev/null 2>&1; then
  echo "Table UserEvents already exists."
else
  aws dynamodb create-table \
    --table-name UserEvents \
    --attribute-definitions AttributeName=userId,AttributeType=S AttributeName=createdAt,AttributeType=S \
    --key-schema AttributeName=userId,KeyType=HASH AttributeName=createdAt,KeyType=RANGE \
    --billing-mode PAY_PER_REQUEST >/dev/null
  aws dynamodb wait table-exists --table-name UserEvents
  echo "Created table UserEvents."
fi

aws dynamodb put-item --table-name UserEvents \
  --item '{"userId":{"S":"u1"},"createdAt":{"S":"2026-11-02T09:15:00Z"},"type":{"S":"login"}}'
aws dynamodb put-item --table-name UserEvents \
  --item '{"userId":{"S":"u1"},"createdAt":{"S":"2026-12-01T14:30:00Z"},"type":{"S":"card_added"}}'
aws dynamodb put-item --table-name UserEvents \
  --item '{"userId":{"S":"u1"},"createdAt":{"S":"2026-12-08T18:05:00Z"},"type":{"S":"login"}}'
aws dynamodb put-item --table-name UserEvents \
  --item '{"userId":{"S":"u2"},"createdAt":{"S":"2026-12-03T11:00:00Z"},"type":{"S":"login"}}'
echo "Wrote 4 events."

cat <<'EOF'

Done. Now try these yourself (after: source ~/.aws/emulator/9297.env):

  # One item by its key (fast)
  aws dynamodb get-item --table-name Users --key '{"userId":{"S":"u1"}}'

  # Every item (slow on big tables)
  aws dynamodb scan --table-name Users

  # All of u1's events, in sort-key order (fast)
  aws dynamodb query --table-name UserEvents \
    --key-condition-expression 'userId = :u' \
    --expression-attribute-values '{":u":{"S":"u1"}}'

  # Only u1's December events (sort key range)
  aws dynamodb query --table-name UserEvents \
    --key-condition-expression 'userId = :u AND begins_with(createdAt, :m)' \
    --expression-attribute-values '{":u":{"S":"u1"},":m":{"S":"2026-12"}}'

  # Change one attribute without replacing the item
  aws dynamodb update-item --table-name Users --key '{"userId":{"S":"u1"}}' \
    --update-expression 'SET county = :c' \
    --expression-attribute-values '{":c":{"S":"Jefferson"}}' --return-values ALL_NEW
EOF
