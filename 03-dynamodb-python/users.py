"""Step 3: the same DynamoDB operations as step 2, in Python with boto3.

Run from the aws-learning folder, after running 02-dynamodb-cli/setup.sh:

    source ~/.aws/emulator/9297.env
    .venv/bin/python 03-dynamodb-python/users.py

This is the kind of code you'll move into a Lambda in step 6.
"""

import sys

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError


def require_emulator():
    account = boto3.client("sts").get_caller_identity()["Account"]
    if account != "000000000000":
        sys.exit(f"Account is {account}, not the emulator. Run: source ~/.aws/emulator/9297.env")


def main():
    require_emulator()

    # The "resource" API turns DynamoDB's {"S": "..."} format into plain Python values.
    dynamodb = boto3.resource("dynamodb")
    users = dynamodb.Table("Users")
    events = dynamodb.Table("UserEvents")

    # Read one item by its key. "Item" is missing from the response if there's no match.
    response = users.get_item(Key={"userId": "u1"})
    print("get_item u1:", response.get("Item"))
    print("get_item nobody:", users.get_item(Key={"userId": "nobody"}).get("Item"))

    # Write an item. Numbers come back as decimal.Decimal, not int or float.
    users.put_item(Item={"userId": "u3", "name": "Katherine", "county": "Pueblo", "age": 41})
    print("put_item u3 done")

    # Conditional write: only create u3 if it doesn't exist yet. This one fails on purpose.
    try:
        users.put_item(
            Item={"userId": "u3", "name": "Someone else"},
            ConditionExpression="attribute_not_exists(userId)",
        )
    except ClientError as err:
        # Catch the specific error code; let anything unexpected raise.
        if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
            print("conditional put refused: u3 already exists (expected)")
        else:
            raise

    # Update one attribute and get the new item back.
    response = users.update_item(
        Key={"userId": "u3"},
        UpdateExpression="SET age = age + :one",
        ExpressionAttributeValues={":one": 1},
        ReturnValues="ALL_NEW",
    )
    print("update_item u3:", response["Attributes"])

    # Query by partition key, optionally narrowed by sort key. Fast.
    response = events.query(
        KeyConditionExpression=Key("userId").eq("u1") & Key("createdAt").begins_with("2026-12"),
    )
    print("u1 December events:", [e["type"] for e in response["Items"]])

    # Scan reads the whole table. Fine for 3 items, expensive for millions.
    print("scan Users:", sorted(item["userId"] for item in users.scan()["Items"]))

    users.delete_item(Key={"userId": "u3"})
    print("delete_item u3 done")


if __name__ == "__main__":
    main()
