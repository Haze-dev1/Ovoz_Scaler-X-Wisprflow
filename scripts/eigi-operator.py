#!/usr/bin/env python3
"""Private operator helper. Keeps secrets out of command arguments and output."""

import argparse
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def config():
    values = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values | dict(os.environ)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "connection",
            "readiness",
            "roleplay",
            "reserve",
            "read",
            "dispatch",
            "reconcile",
            "telegram",
        ],
    )
    parser.add_argument("identifier", nargs="?")
    parser.add_argument(
        "--key", help="Stable reservation key; reuse after a lost response"
    )
    parser.add_argument(
        "--conversation", help="Exact Eigi conversation ID for reconciliation"
    )
    args = parser.parse_args()
    values = config()
    if args.command == "connection":
        public = values.get("OVOZ_PUBLIC_BASE_URL", "").rstrip("/")
        token = values.get("OVOZ_EIGI_TOOL_TOKEN", "")
        if not public.startswith("https://") or not token:
            parser.error("Set OVOZ_PUBLIC_BASE_URL and OVOZ_EIGI_TOOL_TOKEN first")
        output = ROOT / ".data/eigi-mcp-connection.json"
        output.parent.mkdir(exist_ok=True)
        text = (
            json.dumps(
                {
                    "name": "Ovoz check-in",
                    "url": public + "/api/providers/eigi/mcp",
                    "headers": {"Authorization": "Bearer " + token},
                },
                indent=2,
            )
            + "\n"
        )
        fd = os.open(output, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as file:
            file.write(text)
        output.chmod(0o600)
        print(
            "Saved private MCP connection settings to .data/eigi-mcp-connection.json (do not commit or share)."
        )
        return
    post = args.command not in ("readiness", "read")
    body = None
    if args.command == "readiness":
        route = "readiness"
    elif args.command in ("roleplay", "reserve"):
        if not args.identifier:
            parser.error("Patient identifier required")
        route = (
            "roleplay/" if args.command == "roleplay" else "attempts/"
        ) + args.identifier
    else:
        if not args.identifier:
            parser.error("Attempt identifier required")
        route = (
            "attempts/"
            + args.identifier
            + ("" if args.command == "read" else "/" + args.command)
        )
    if args.command == "reconcile":
        if not args.conversation:
            parser.error("--conversation is required")
        body = {"conversation_id": args.conversation}
    if args.command == "reserve" and not args.key:
        parser.error("--key is required so a failed request can be retried safely")
    if args.command == "dispatch":
        print(
            "This requests one real call to the server-side allowlisted test recipient."
        )
        if input("Type CALL to confirm this test recipient is authorized: ") != "CALL":
            parser.exit(1, "No call requested.\n")
    headers = {"Authorization": "Bearer " + values.get("OVOZ_OPERATOR_TOKEN", "")}
    if post:
        headers["Content-Type"] = "application/json"
    if args.key:
        headers["Idempotency-Key"] = args.key
    request = Request(
        "http://127.0.0.1:8000/api/live/eigi/" + route,
        headers=headers,
        data=json.dumps(body or {}).encode() if post else None,
    )
    try:
        with urlopen(request, timeout=25) as response:
            result = json.load(response)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except HTTPError as error:
        parser.exit(
            1,
            f"Backend returned {error.code}. Check setup or reconcile the held attempt; do not redial blindly.\n",
        )
    except (URLError, TimeoutError):
        parser.exit(
            1,
            "Backend unavailable. If dispatch was requested, reconcile before trying another call.\n",
        )


if __name__ == "__main__":
    main()
