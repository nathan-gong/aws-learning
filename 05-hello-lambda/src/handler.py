"""Step 5: the smallest useful Lambda function.

Lambda calls handler(event, context) once per invocation:
- event: the input, a dict parsed from JSON. Its shape depends on what triggered the function.
- context: information about this run, like the request ID and time remaining.
Whatever you return is sent back to the caller as JSON.
"""

import logging
import os

# Lambda sends everything logged or printed to CloudWatch Logs.
# Create the logger once, at module level, not inside the handler.
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Code at module level runs once per "cold start", then is reused by later invocations.
GREETING = os.environ.get("GREETING", "Hello")


def handler(event, context):
    logger.info("Request %s started", context.aws_request_id)
    logger.debug("Full event: %s", event)  # Only shown when LOG_LEVEL=DEBUG

    name = event.get("name", "world")
    message = f"{GREETING}, {name}!"

    logger.info("Returning greeting for %s", name)
    return {
        "message": message,
        "requestId": context.aws_request_id,
        "remainingMs": context.get_remaining_time_in_millis(),
    }
