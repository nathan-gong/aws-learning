#!/usr/bin/env bash
# Step 4: store a (fake) secret in Secrets Manager. Safe to run again.

. "$(dirname "$0")/../_env.sh"

SECRET_ID="learning/dev/partner-api"

# A secret is usually a small JSON document. This value is fake; never put real secrets here.
if aws secretsmanager describe-secret --secret-id "$SECRET_ID" >/dev/null 2>&1; then
  echo "Secret $SECRET_ID already exists."
else
  aws secretsmanager create-secret --name "$SECRET_ID" \
    --description "Practice secret for the aws-learning folder" \
    --secret-string '{"apiKey":"fake-key-12345","baseUrl":"https://partner.example.com"}' >/dev/null
  echo "Created secret $SECRET_ID."
fi

cat <<EOF

Now try (after: source ~/.aws/emulator/9297.env):

  aws secretsmanager get-secret-value --secret-id $SECRET_ID
  aws secretsmanager put-secret-value --secret-id $SECRET_ID \\
    --secret-string '{"apiKey":"fake-key-67890","baseUrl":"https://partner.example.com"}'
  aws secretsmanager list-secret-version-ids --secret-id $SECRET_ID

Then read it from Python:  .venv/bin/python 04-secrets/read_secret.py
EOF
