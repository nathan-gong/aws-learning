#!/usr/bin/env bash
# Create the Accounts table and the token signing key. Safe to run again.

. "$(dirname "$0")/../_env.sh"

TABLE=Accounts
SECRET_ID=learning/dev/mobile-jwt-key

if aws dynamodb describe-table --table-name "$TABLE" >/dev/null 2>&1; then
  echo "Table $TABLE already exists."
else
  # Partition key "username": login looks accounts up by username, and the conditional
  # write in the Lambda uses it to refuse duplicate usernames.
  aws dynamodb create-table --table-name "$TABLE" \
    --attribute-definitions AttributeName=username,AttributeType=S \
    --key-schema AttributeName=username,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST >/dev/null
  aws dynamodb wait table-exists --table-name "$TABLE"
  echo "Created table $TABLE."
fi

if aws secretsmanager describe-secret --secret-id "$SECRET_ID" >/dev/null 2>&1; then
  echo "Secret $SECRET_ID already exists."
else
  # A fresh random key each time the emulator starts. It's generated here, never
  # written to a file, so it can't end up in git.
  key=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
  aws secretsmanager create-secret --name "$SECRET_ID" \
    --description "HMAC key for signing access tokens (step 7)" \
    --secret-string "{\"key\":\"$key\"}" >/dev/null
  echo "Created secret $SECRET_ID."
fi
