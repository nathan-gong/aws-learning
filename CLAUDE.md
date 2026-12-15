# CLAUDE.md

Hands-on exercises for learning AWS backend basics: Lambda in Python, DynamoDB, Secrets Manager
and logging. Everything runs against **AWS Emulator** on this machine, never real AWS.

The person using this repo is new to AWS. When helping:
- Explain the *why*, not just the *what*. New code gets comments that teach.
- Keep each step focused on one new idea; don't add frameworks or abstractions.
- Show the real AWS behavior and note where the emulator differs (see "Emulator limits").

## Layout

| Path | Purpose |
|---|---|
| `start.sh` / `stop.sh` | Start or stop Colima and the emulator container (`--with-data`, `--upgrade`, `--keep-vm`) |
| `_env.sh` | Sourced by every script: loads emulator settings, refuses to run unless account is `000000000000`, defines `ensure_lambda_role`, `deploy_function`, `invoke_function` |
| `02-dynamodb-cli/` | Tables `Users` (key `userId`) and `UserEvents` (key `userId` + sort key `createdAt`) via the CLI |
| `03-dynamodb-python/` | The same operations with boto3 |
| `04-secrets/` | Fake secret `learning/dev/partner-api`, created and read |
| `05-hello-lambda/` | Minimal handler: event, context, logging, env vars |
| `06-user-profile-lambda/` | One Lambda combining Secrets Manager (cached), DynamoDB and JSON logs; returns API Gateway-style `{statusCode, body}` |
| `07-mobile-backend/` | REST API Lambda (register, login, account) for the iOS coding exercise in `../mobile-live-coding-exercise-swift`, matching its `mock-server/server.py` responses. `bridge.py` stands in for API Gateway on `127.0.0.1:8080` (the app's `baseURL`); `smoke-test.sh` checks every route |
| `emulator/Dockerfile` | Builds the emulator image from the latest Linux package |
| `lambda-trust-policy.json`, `*/policy.json` | IAM trust policy and least-privilege permissions per function |

Each Lambda step has `src/` (zipped and deployed), `events/` (sample inputs), `deploy.sh` and `invoke.sh`.

## Running things

```bash
./start.sh --with-data                      # emulator up, tables and secret created
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
source ~/.aws/emulator/9297.env             # before running Python scripts or typing aws commands
.venv/bin/python 03-dynamodb-python/users.py
./06-user-profile-lambda/deploy.sh          # deploy and run every event in events/
```

- The `.sh` scripts load the emulator settings themselves; Python scripts need the `source` first.
- Setup and deploy scripts are safe to rerun: they skip or update what already exists.
- The emulator keeps state in memory only. After a restart, rerun `./start.sh --with-data`.

## Rules

- **Never target real AWS.** Every new script must source `_env.sh` (shell) or check
  `sts.get_caller_identity()["Account"] == "000000000000"` (Python) before any AWS call.
- **Never disable TLS verification** (`--no-verify-ssl`, `verify=False`). The emulator's
  certificate is trusted through `AWS_CA_BUNDLE` in `~/.aws/emulator/9297.env`.
- **No real secrets or personal data** in this repo. Sample data stays fake.
- **Never log or print secret values**; log which secret was read, not its contents.
- Lambda code reads resource names from environment variables, creates AWS clients at module
  level (once per cold start), and catches `botocore.exceptions.ClientError` by error code.
- When a Lambda uses a new AWS action, add it to that step's `policy.json`, scoped to the
  specific resource, even though the emulator doesn't enforce it.
- Don't commit `.venv/`, or the emulator's per-run `config`, `emulator_credentials` or `ca.pem`
  (they live in `~/.aws/emulator/9297/` and change every start).

## Environment gotchas

- **macOS + Colima.** The emulator runs only on Linux, so it runs in Docker inside Colima.
  `colima start` is needed after every reboot; `start.sh` handles it.
- **Old Docker builder.** It doesn't set `TARGETARCH`, so `start.sh` passes
  `--build-arg TARGETARCH=<arch>` to `docker build`. Keep that when changing the build.
- **zsh doesn't split unquoted variables.** `for c in "aws lambda list-functions"; aws $c` fails
  in zsh. Write commands out in full, or use bash scripts.
- **Port 9297** must match on both sides of Docker's `-p` and in the mounted
  `~/.aws/emulator/9297/` folder.
- **Python Lambdas are untested on this emulator.** The container image has no Python
  installed; if step 5 fails at invoke, check that first (rebuilding the image clears state).
- **Commands may be blocked by managed permission rules** in Claude Code. If a command is
  denied, don't retry it; give the user the command to run themselves.

## Emulator limits (explain these when relevant)

- IAM is not enforced: the emulator never denies a request, so a missing permission only
  fails on real AWS.
- One account (`000000000000`) and no separation between Regions; use `us-east-1`.
- No persistence, no web console, and no realistic performance, scaling or cost.
- A `NotImplemented` (HTTP 501) error is a gap in the emulator build, not a code bug.
