"""Step 7: the coding challenge's REST API as one Lambda function.

Implements the same API as mock-server/server.py in the mobile coding exercise:

    GET  /health     -> 200 {"status": "ok"}
    POST /accounts   -> 201 account | 400 bad input | 409 username taken
    POST /login      -> 200 {"access_token": ...} | 400 | 401 wrong credentials
    GET  /accounts   -> 200 account | 401 missing, invalid or expired token
    anything else    -> 404

Errors are {"error": "<message>"}, which the app's APIService shows to the user.

The function receives HTTP requests as API Gateway "HTTP API" (payload version 2.0) events
and returns {"statusCode", "headers", "body"}. On real AWS, API Gateway does that
translation; locally, bridge.py does.
"""

import base64
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

import auth

# ---------------------------------------------------------------------------
# Cold-start setup: runs once, reused by later requests.
# ---------------------------------------------------------------------------

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

ACCOUNTS_TABLE = os.environ["ACCOUNTS_TABLE"]
JWT_SECRET_ID = os.environ["JWT_SECRET_ID"]
TOKEN_TTL_SECONDS = int(os.environ.get("TOKEN_TTL_SECONDS", "3600"))
SECRET_CACHE_SECONDS = 300

accounts_table = boto3.resource("dynamodb").Table(ACCOUNTS_TABLE)
secrets_client = boto3.client("secretsmanager")

_key_cache = {"value": None, "loaded_at": 0.0}


class HttpError(Exception):
    """Raised by route functions to return an error response to the caller."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def log(level, message, **fields):
    """One JSON log line. Never pass passwords, tokens or keys in here."""
    logger.log(level, json.dumps({"message": message, **fields}, default=str))


def signing_key() -> bytes:
    """The token signing key from Secrets Manager, cached for a few minutes."""
    age = time.time() - _key_cache["loaded_at"]
    if _key_cache["value"] is None or age > SECRET_CACHE_SECONDS:
        response = secrets_client.get_secret_value(SecretId=JWT_SECRET_ID)
        _key_cache["value"] = json.loads(response["SecretString"])["key"].encode()
        _key_cache["loaded_at"] = time.time()
        log(logging.INFO, "Loaded signing key", secretId=JWT_SECRET_ID)
    return _key_cache["value"]


# ---------------------------------------------------------------------------
# Request helpers
# ---------------------------------------------------------------------------


def read_credentials(event) -> tuple[str, str]:
    """Parse {"username", "password"} from the request body, or raise a 400."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError:
        raise HttpError(400, "Body must be valid JSON")
    if not isinstance(data, dict):
        raise HttpError(400, "Body must be a JSON object")

    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "")
    if not username or not password:
        raise HttpError(400, "username and password are required")
    return username, password


def public_account(item) -> dict:
    """Only the fields the app may see. The password hash never leaves the server."""
    return {"id": item["id"], "username": item["username"], "created_at": item["created_at"]}


# ---------------------------------------------------------------------------
# Routes. Each returns (status, body) or raises HttpError.
# ---------------------------------------------------------------------------


def health(event):
    return 200, {"status": "ok"}


def create_account(event):
    username, password = read_credentials(event)
    item = {
        "username": username,  # Partition key: login looks accounts up by username.
        "id": str(uuid.uuid4()),
        "password_hash": auth.hash_password(password),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        # The condition makes "check the name is free" and "create" one atomic step, so
        # two people registering the same name at the same moment can't both succeed.
        accounts_table.put_item(Item=item, ConditionExpression="attribute_not_exists(username)")
    except ClientError as err:
        if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HttpError(409, "Username already exists")
        raise
    log(logging.INFO, "Account created", accountId=item["id"])
    return 201, public_account(item)


def login(event):
    username, password = read_credentials(event)
    item = accounts_table.get_item(Key={"username": username}).get("Item")

    # Same error for "no such user" and "wrong password", so the response doesn't
    # reveal which usernames exist.
    if not auth.verify_password(password, item["password_hash"] if item else None):
        raise HttpError(401, "Invalid username or password")

    token = auth.create_token(
        {"sub": item["id"], "username": item["username"]}, signing_key(), TOKEN_TTL_SECONDS
    )
    log(logging.INFO, "Login succeeded", accountId=item["id"])
    return 200, {"access_token": token}


def get_account(event):
    # API Gateway HTTP APIs lower-case all header names.
    header = (event.get("headers") or {}).get("authorization", "")
    if not header.startswith("Bearer "):
        raise HttpError(401, "Missing or malformed Authorization header (expected 'Bearer <token>')")

    try:
        claims = auth.verify_token(header[len("Bearer "):], signing_key())
    except auth.InvalidToken as err:
        # Log the reason for us; tell the caller only that it failed.
        log(logging.WARNING, "Token rejected", reason=str(err))
        raise HttpError(401, "Invalid or expired token")

    item = accounts_table.get_item(Key={"username": claims["username"]}).get("Item")
    # The id check catches a token for an account that was deleted and re-created.
    if item is None or item["id"] != claims["sub"]:
        raise HttpError(401, "Invalid or expired token")
    return 200, public_account(item)


ROUTES = {
    ("GET", "/health"): health,
    ("POST", "/accounts"): create_account,
    ("POST", "/login"): login,
    ("GET", "/accounts"): get_account,
}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def handler(event, context):
    started = time.monotonic()
    http = (event.get("requestContext") or {}).get("http") or {}
    method = http.get("method", "").upper()
    path = event.get("rawPath") or http.get("path", "")

    try:
        route = ROUTES.get((method, path))
        if route is None:
            raise HttpError(404, "Not found")
        status, body = route(event)
    except HttpError as err:
        status, body = err.status, {"error": err.message}
    except ClientError as err:
        log(
            logging.ERROR,
            "AWS call failed",
            requestId=context.aws_request_id,
            code=err.response["Error"]["Code"],
            error=err.response["Error"]["Message"],
        )
        status, body = 500, {"error": "Internal error"}

    # One summary line per request: easy to search, count and graph.
    log(
        logging.INFO,
        "Request",
        requestId=context.aws_request_id,
        method=method,
        path=path,
        status=status,
        durationMs=round((time.monotonic() - started) * 1000),
    )
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }
