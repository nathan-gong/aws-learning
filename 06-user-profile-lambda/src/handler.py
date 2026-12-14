"""Step 6: one Lambda that uses Secrets Manager, DynamoDB and structured logging.

Supported events:
    {"action": "get_user",  "userId": "u1"}
    {"action": "save_user", "user": {"userId": "u9", "name": "...", "county": "..."}}
    {"action": "list_events", "userId": "u1"}

Responses use the {"statusCode", "body"} shape that API Gateway expects, so this
handler could later sit behind an HTTP endpoint.
"""

import json
import logging
import os
import time

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

# ---------------------------------------------------------------------------
# Module level: runs once per cold start and is reused by later invocations.
# Create clients here, not in the handler, so each invocation doesn't pay for it.
# ---------------------------------------------------------------------------

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Configuration comes from environment variables set at deploy time, never hard-coded,
# so the same code runs in dev, staging and production with different resources.
USERS_TABLE = os.environ["USERS_TABLE"]
EVENTS_TABLE = os.environ["EVENTS_TABLE"]
SECRET_ID = os.environ["SECRET_ID"]
SECRET_TTL_SECONDS = 300

dynamodb = boto3.resource("dynamodb")
users_table = dynamodb.Table(USERS_TABLE)
events_table = dynamodb.Table(EVENTS_TABLE)
secrets_client = boto3.client("secretsmanager")

_secret_cache = {"value": None, "loaded_at": 0.0}


def log(level, message, **fields):
    """Write one JSON log line. JSON logs are easy to search in CloudWatch Logs Insights."""
    logger.log(level, json.dumps({"message": message, **fields}, default=str))


def get_partner_config():
    """Read the secret, cached for a few minutes so we don't call Secrets Manager every time."""
    age = time.time() - _secret_cache["loaded_at"]
    if _secret_cache["value"] is None or age > SECRET_TTL_SECONDS:
        response = secrets_client.get_secret_value(SecretId=SECRET_ID)
        _secret_cache["value"] = json.loads(response["SecretString"])
        _secret_cache["loaded_at"] = time.time()
        log(logging.INFO, "Loaded secret", secretId=SECRET_ID)  # Never log the value itself.
    return _secret_cache["value"]


def respond(status, body):
    # default=str turns DynamoDB's Decimal numbers into strings JSON can hold.
    return {"statusCode": status, "body": json.dumps(body, default=str)}


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------


def get_user(event):
    user_id = event.get("userId")
    if not user_id:
        return respond(400, {"error": "userId is required"})

    item = users_table.get_item(Key={"userId": user_id}).get("Item")
    if item is None:
        return respond(404, {"error": f"user {user_id} not found"})
    return respond(200, item)


def save_user(event):
    user = event.get("user") or {}
    if not user.get("userId") or not user.get("name"):
        return respond(400, {"error": "user.userId and user.name are required"})

    # Pretend we must check the user with a partner service that needs an API key.
    partner = get_partner_config()
    log(logging.INFO, "Would call partner API", baseUrl=partner["baseUrl"], userId=user["userId"])

    users_table.put_item(Item=user)
    events_table.put_item(
        Item={
            "userId": user["userId"],
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "type": "profile_saved",
        }
    )
    return respond(200, {"saved": user["userId"]})


def list_events(event):
    user_id = event.get("userId")
    if not user_id:
        return respond(400, {"error": "userId is required"})

    response = events_table.query(
        KeyConditionExpression=Key("userId").eq(user_id),
        ScanIndexForward=False,  # Newest first.
        Limit=20,
    )
    return respond(200, {"userId": user_id, "events": response["Items"]})


ACTIONS = {"get_user": get_user, "save_user": save_user, "list_events": list_events}


def handler(event, context):
    action = event.get("action")
    log(logging.INFO, "Request received", requestId=context.aws_request_id, action=action)

    if action not in ACTIONS:
        return respond(400, {"error": f"unknown action {action!r}", "valid": sorted(ACTIONS)})

    try:
        result = ACTIONS[action](event)
    except ClientError as err:
        # An AWS call failed. Log the details for us; return a generic error to the caller.
        log(
            logging.ERROR,
            "AWS call failed",
            requestId=context.aws_request_id,
            code=err.response["Error"]["Code"],
            error=err.response["Error"]["Message"],
        )
        return respond(500, {"error": "internal error", "requestId": context.aws_request_id})

    log(logging.INFO, "Request finished", requestId=context.aws_request_id, status=result["statusCode"])
    return result
