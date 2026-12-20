#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check Mozilla AMO API v5 for an already-submitted version and download its signed .xpi."""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

AMO_API_BASE = "https://addons.mozilla.org/api/v5"


def make_amo_jwt(issuer: str, secret: str, ttl_s: int = 60) -> str:
    """Create an HS256 JWT accepted by Mozilla AMO API v5."""
    now = int(time.time())

    def _b64u(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    header = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64u(
        json.dumps(
            {
                "iss": issuer,
                "jti": f"{now}-{os.getpid()}",
                "iat": now,
                "exp": now + ttl_s,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64u(hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def fetch_version_record(addon_id: str, version: str, issuer: str, secret: str) -> dict | None:
    """Return the AMO version object matching *version* (including unlisted), or None."""
    quoted_id = urllib.parse.quote(addon_id, safe="")
    url = f"{AMO_API_BASE}/addons/addon/{quoted_id}/versions/?filter=all_with_unlisted"
    jwt = make_amo_jwt(issuer, secret)
    req = urllib.request.Request(url, headers={"Authorization": f"JWT {jwt}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    for item in data.get("results", []):
        if str(item.get("version") or "") == str(version):
            return item
    return None


def download_signed_xpi(download_url: str, out_path: Path, issuer: str, secret: str) -> Path:
    """Download a signed .xpi from AMO with JWT authentication."""
    jwt = make_amo_jwt(issuer, secret)
    req = urllib.request.Request(download_url, headers={"Authorization": f"JWT {jwt}"})
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(req, timeout=60) as resp:
        out_path.write_bytes(resp.read())
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch an already-submitted signed .xpi from Mozilla AMO (exit 2 if version not yet on AMO)."
    )
    parser.add_argument("--addon-id", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wait-seconds", type=int, default=600, help="Seconds to poll if status is unreviewed")
    parser.add_argument("--poll-interval", type=int, default=15)
    args = parser.parse_args()

    issuer = os.environ.get("AMO_JWT_ISSUER", "").strip()
    secret = os.environ.get("AMO_JWT_SECRET", "").strip()
    if not issuer or not secret:
        raise SystemExit("AMO_JWT_ISSUER and AMO_JWT_SECRET environment variables are required.")

    deadline = time.monotonic() + max(0, int(args.wait_seconds))
    while True:
        rec = fetch_version_record(args.addon_id, args.version, issuer, secret)
        if rec is None:
            print(f"AMO version {args.version} not submitted yet.")
            return 2

        file_info = rec.get("file") or {}
        status = str(file_info.get("status") or "")
        url = str(file_info.get("url") or "")
        print(f"AMO version {args.version}: status={status} url={url}")

        if status == "public" and url.endswith(".xpi"):
            download_signed_xpi(url, args.output, issuer, secret)
            print(f"Downloaded signed XPI -> {args.output}")
            return 0

        if status in ("disabled", "rejected"):
            print(f"::error::AMO rejected version {args.version} (status={status}).")
            return 1

        if time.monotonic() >= deadline:
            print(
                f"::warning::AMO version {args.version} is still '{status}' after waiting {args.wait_seconds}s. "
                "Re-run this workflow via Actions -> Sign & Release WebExtension once AMO approves it."
            )
            return 3

        time.sleep(max(5, int(args.poll_interval)))


if __name__ == "__main__":
    raise SystemExit(main())
