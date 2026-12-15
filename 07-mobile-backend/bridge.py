"""A local stand-in for API Gateway: plain HTTP in, Lambda invoke out.

The app sends HTTP requests to http://127.0.0.1:8080. For each one, this server builds the
same event API Gateway (HTTP API, payload version 2.0) would send, invokes the Lambda
function on the emulator, and turns the function's response back into HTTP.

Start it with ./bridge.sh (which points boto3 at the emulator), not directly.
"""

import argparse
import base64
import json
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import boto3
from botocore.exceptions import BotoCoreError, ClientError

FUNCTION_NAME = "mobile-backend"

lambda_client = None
delay_seconds = 0.0


class Bridge(BaseHTTPRequestHandler):
    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def do_PUT(self):
        self.forward()

    def do_PATCH(self):
        self.forward()

    def do_DELETE(self):
        self.forward()

    def forward(self):
        time.sleep(delay_seconds)  # Optional, to see the app's loading states.
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        path, _, query = self.path.partition("?")

        event = {
            "version": "2.0",
            "routeKey": "$default",
            "rawPath": path,
            "rawQueryString": query,
            "headers": {name.lower(): value for name, value in self.headers.items()},
            "requestContext": {
                "requestId": str(uuid.uuid4()),
                "timeEpoch": int(time.time() * 1000),
                "http": {
                    "method": self.command,
                    "path": path,
                    "protocol": self.request_version,
                    "sourceIp": self.client_address[0],
                    "userAgent": self.headers.get("User-Agent", ""),
                },
            },
            "body": base64.b64encode(body).decode() if body else None,
            "isBase64Encoded": bool(body),
        }

        try:
            response = lambda_client.invoke(
                FunctionName=FUNCTION_NAME, Payload=json.dumps(event).encode()
            )
            result = json.loads(response["Payload"].read() or b"null")
        except (BotoCoreError, ClientError, ValueError) as err:
            self.log_error("Invoking %s failed: %s", FUNCTION_NAME, err)
            return self.send(502, {"content-type": "application/json"}, b'{"error":"Bad gateway"}')

        if response.get("FunctionError") or not isinstance(result, dict) or "statusCode" not in result:
            # The function crashed or returned the wrong shape. API Gateway also answers 502.
            self.log_error("Function error: %s", json.dumps(result)[:500])
            return self.send(502, {"content-type": "application/json"}, b'{"error":"Bad gateway"}')

        payload = result.get("body") or ""
        data = base64.b64decode(payload) if result.get("isBase64Encoded") else payload.encode()
        self.send(int(result["statusCode"]), result.get("headers") or {}, data)

    def send(self, status, headers, data):
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    global lambda_client, delay_seconds
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--delay", type=float, default=0.0, help="seconds to wait before each request")
    args = parser.parse_args()
    delay_seconds = args.delay

    account = boto3.client("sts").get_caller_identity()["Account"]
    if account != "000000000000":
        sys.exit(f"Account is {account}, not the emulator. Start this with ./bridge.sh.")
    lambda_client = boto3.client("lambda")

    # 127.0.0.1 only: reachable from this Mac and the iOS Simulator, not the network.
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Bridge)
    print(f"Bridge on http://127.0.0.1:{args.port} -> Lambda {FUNCTION_NAME} (delay {args.delay}s). Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
