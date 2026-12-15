# AWS learning: Lambda (Python), DynamoDB, Secrets Manager, logging

Practice exercises that run against the local AWS Emulator, not real AWS.
Every script checks that it's talking to the emulator (account `000000000000`) before it does anything.

## Before you start

1. Start the emulator: `./start.sh` (add `--with-data` to recreate the practice tables and
   secret). It starts Colima and the emulator, skipping whatever is already running.
   When you're done: `./stop.sh` (add `--keep-vm` to leave Colima running).
2. Python packages, once:
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```
3. For typing AWS commands yourself, use a terminal where you ran
   `source ~/.aws/emulator/9297.env`. The `.sh` scripts do this on their own.

## Steps

| Step | Folder | What you learn | Run |
|---|---|---|---|
| 2 | `02-dynamodb-cli` | Tables, keys, get vs. query vs. scan | `./02-dynamodb-cli/setup.sh`, then the commands it prints |
| 3 | `03-dynamodb-python` | The same with boto3; conditional writes; errors | `.venv/bin/python 03-dynamodb-python/users.py` |
| 4 | `04-secrets` | Storing and reading a secret | `./04-secrets/setup.sh`, then `.venv/bin/python 04-secrets/read_secret.py` |
| 5 | `05-hello-lambda` | Handler, event, context, logging, env vars | `./05-hello-lambda/deploy.sh` |
| 6 | `06-user-profile-lambda` | One Lambda using Secrets Manager + DynamoDB + structured logs | `./06-user-profile-lambda/deploy.sh` |
| 7 | `07-mobile-backend` | A REST API backend for an iOS app: accounts, password hashing, signed tokens | See `07-mobile-backend/README.md` |

Read each file before running it; the comments explain the why.

## Things the emulator can't teach

- **IAM permissions.** The `policy.json` files show the permissions each function would need on
  real AWS, but the emulator never denies anything. A missing permission only shows up on AWS.
- **Persistence.** All data lives in memory and disappears when the container stops. Rerun the
  setup scripts to recreate it.
- **Performance, scaling, cost**, and the AWS web console.

## Starting over

`./stop.sh --keep-vm && ./start.sh --with-data`

## Upgrading the emulator

`./start.sh --upgrade` rebuilds the image with the latest release (data starts empty).

## Removing everything

```bash
./stop.sh
colima delete          # deletes the virtual machine, including the emulator image and network
brew uninstall colima docker
rm -rf ~/.aws/emulator
```
