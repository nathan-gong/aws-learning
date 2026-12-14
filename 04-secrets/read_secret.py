"""Step 4: read a secret from Secrets Manager with boto3.

    source ~/.aws/emulator/9297.env
    .venv/bin/python 04-secrets/read_secret.py
"""

import json
import sys

import boto3

SECRET_ID = "learning/dev/partner-api"


def require_emulator():
    account = boto3.client("sts").get_caller_identity()["Account"]
    if account != "000000000000":
        sys.exit(f"Account is {account}, not the emulator. Run: source ~/.aws/emulator/9297.env")


def main():
    require_emulator()
    client = boto3.client("secretsmanager")

    response = client.get_secret_value(SecretId=SECRET_ID)
    secret = json.loads(response["SecretString"])

    # In real code, never print or log secret values. Show only that we got them.
    print("version:", response["VersionId"])
    print("keys in secret:", sorted(secret))
    print("apiKey starts with:", secret["apiKey"][:4] + "...")


if __name__ == "__main__":
    main()
