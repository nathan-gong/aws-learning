# Step 7: a Lambda backend for the iOS coding exercise

Replaces the coding exercise's `mock-server/server.py` with a Lambda function that stores
accounts in DynamoDB, signs login tokens with a key from Secrets Manager, and logs one JSON
line per request. The app needs no changes: its `baseURL` is already `http://127.0.0.1:8080`.

```
iOS Simulator app ──HTTP──▶ bridge.py (127.0.0.1:8080) ──invoke──▶ Lambda mobile-backend
                            stands in for API Gateway                 ├─ DynamoDB: Accounts
                                                                      ├─ Secrets Manager: signing key
                                                                      └─ CloudWatch Logs
```

## Run it

```bash
./start.sh                               # emulator up
./05-hello-lambda/deploy.sh              # first time: confirms Python Lambdas run on the emulator
./07-mobile-backend/deploy.sh            # table, key, function; ends with a /health check
./07-mobile-backend/bridge.sh            # terminal 1; stop the exercise's mock-server first
./07-mobile-backend/smoke-test.sh        # terminal 2; every route and error code
```

Then run the app in Xcode with an iOS Simulator. Register, log in, and see your account.
`./07-mobile-backend/bridge.sh --delay 1.5` slows every request so you can see loading states.

To see the function's logs: `source ~/.aws/emulator/9297.env && aws logs tail /aws/lambda/mobile-backend`

## Files

| File | What it does |
|---|---|
| `src/handler.py` | Routing, request parsing, DynamoDB, the cached signing key, logging, error handling |
| `src/auth.py` | Password hashing (PBKDF2) and JWT tokens, built from the standard library to show how they work |
| `bridge.py`, `bridge.sh` | Turns HTTP requests into API Gateway-style events and invokes the function |
| `setup.sh` | Creates the `Accounts` table and a random signing key |
| `deploy.sh`, `invoke.sh`, `events/` | Deploy, and invoke without the bridge |
| `smoke-test.sh` | Calls every route with curl and checks status codes |
| `policy.json` | The permissions the function needs on real AWS |

## What's different from the mock server

| | Mock server | This backend |
|---|---|---|
| Accounts | Python dict, lost on restart | DynamoDB table (still lost when the emulator stops) |
| Passwords | Stored as plain text | Salted, slow PBKDF2 hash; same response time for unknown users |
| Tokens | Random strings kept in memory | Signed JWTs that expire after an hour; nothing stored |
| Duplicate usernames | Checked, then written (a race) | One conditional write |
| Logs | Request lines on the console | JSON line per request in CloudWatch Logs; no passwords or tokens |

## Things to try

1. Decode your token's payload at the command line. It's readable, which is why it holds no secrets:
   `python3 -c "import base64,sys; s=sys.argv[1].split('.')[1]; print(base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode())" '<token>'`
2. Set `TOKEN_TTL_SECONDS=30` in `deploy.sh`, redeploy, log in, wait, and refresh the account screen.
3. Add a field such as `display_name` to registration and the account response, then show it in the app.
4. Stretch: on real AWS, API Gateway replaces `bridge.py`. Check whether the emulator supports
   it (`aws apigatewayv2 get-apis`); if it does, try creating an HTTP API that invokes this function.

## On real AWS

- PBKDF2 with 600,000 iterations takes noticeable CPU; Lambda gives more CPU with more memory,
  so you'd raise the function's memory above the 128 MB default.
- You'd use a library such as PyJWT for tokens, and probably a managed service like Amazon
  Cognito for accounts and login instead of writing them yourself.
