#!/usr/bin/env python3
"""Emit an Azure access token with its remaining lifetime for Hermes key_cmd.

No token is persisted. Run az login interactively before starting Hermes.
"""
import argparse
import json
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", required=True)
    args = parser.parse_args()
    try:
        result = subprocess.run(
            ["az", "account", "get-access-token", "--scope", args.scope, "--output", "json"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=12, check=True,
        )
        payload = json.loads(result.stdout)
        token = payload.get("accessToken")
        # expires_on is UTC epoch seconds, unlike the locale-dependent expiresOn field.
        remaining = int(float(payload["expires_on"]) - time.time())
        if not isinstance(token, str) or not token.strip() or remaining <= 60:
            raise ValueError("Azure returned an empty or expiring token")
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        print("Unable to obtain a fresh Azure token. Check az login and use an Azure CLI version with expires_on support.", file=sys.stderr)
        return 1
    print(json.dumps({"access_token": token.strip(), "expires_in": remaining}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
