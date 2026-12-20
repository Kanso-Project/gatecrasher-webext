#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Update Firefox updates.json and Chrome updates.xml self-hosted manifests."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.sax.saxutils as saxutils

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ADDON_ID = "gatecrasher-sync@kanso-project.github.io"
DEFAULT_REPO = "Kanso-Project/gatecrasher-webext"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def chrome_extension_id_from_der_pubkey(der_bytes: bytes) -> str:
    """Compute the 32-char a-p Chrome Extension ID from DER-encoded SubjectPublicKeyInfo bytes."""
    digest = hashlib.sha256(der_bytes).hexdigest()[:32]
    alphabet = "abcdefghijklmnop"
    return "".join(alphabet[int(ch, 16)] for ch in digest)


def _version_sort_key(ver: str) -> tuple[int, ...]:
    parts: list[int] = []
    for token in str(ver).split("."):
        try:
            parts.append(int(token))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def update_firefox_manifest(
    updates_path: Path,
    version: str,
    update_link: str,
    update_hash: str,
    addon_id: str = DEFAULT_ADDON_ID,
    gecko_min_version: str = "140.0",
    gecko_android_min_version: str = "142.0",
) -> dict:
    """Insert or replace a version entry in Firefox updates.json."""
    if updates_path.is_file():
        data = json.loads(updates_path.read_text(encoding="utf-8"))
    else:
        data = {}

    addons = data.setdefault("addons", {})
    addon_entry = addons.setdefault(addon_id, {})
    existing = [
        item
        for item in addon_entry.get("updates", [])
        if isinstance(item, dict) and item.get("version") != version
    ]

    entry: dict = {
        "version": version,
        "update_link": update_link,
        "update_hash": update_hash if update_hash.startswith("sha256:") else f"sha256:{update_hash}",
        "applications": {
            "gecko": {
                "strict_min_version": gecko_min_version,
            },
            "gecko_android": {
                "strict_min_version": gecko_android_min_version,
            },
        },
    }
    existing.append(entry)
    existing.sort(key=lambda item: _version_sort_key(item.get("version", "")))
    addon_entry["updates"] = existing

    updates_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def update_chrome_manifest(
    updates_xml_path: Path,
    app_id: str,
    version: str,
    codebase: str,
) -> str:
    """Write Chrome Omaha v2 updates.xml pointing at the signed CRX release asset."""
    xml = (
        "<?xml version='1.0' encoding='UTF-8'?>\n"
        "<gupdate xmlns='http://www.google.com/update2/response' protocol='2.0'>\n"
        f"  <app appid={saxutils.quoteattr(app_id)}>\n"
        f"    <updatecheck codebase={saxutils.quoteattr(codebase)} version={saxutils.quoteattr(version)} />\n"
        "  </app>\n"
        "</gupdate>\n"
    )
    updates_xml_path.write_text(xml, encoding="utf-8")
    return xml


def main() -> int:
    parser = argparse.ArgumentParser(description="Update Firefox updates.json or Chrome updates.xml.")
    sub = parser.add_subparsers(dest="browser", required=True)

    p_ff = sub.add_parser("firefox", help="Update Firefox updates.json")
    p_ff.add_argument("--updates-file", type=Path, default=REPO_ROOT / "updates.json")
    p_ff.add_argument("--version", required=True)
    p_ff.add_argument("--xpi", type=Path, required=True, help="Signed .xpi file path (used for sha256)")
    p_ff.add_argument("--repo", default=DEFAULT_REPO)
    p_ff.add_argument("--tag", default=None, help="GitHub Release tag (defaults to v<version>)")
    p_ff.add_argument("--addon-id", default=DEFAULT_ADDON_ID)
    p_ff.add_argument("--gecko-min", default="140.0")
    p_ff.add_argument("--android-min", default="142.0")

    p_ch = sub.add_parser("chrome", help="Update Chrome updates.xml")
    p_ch.add_argument("--updates-file", type=Path, default=REPO_ROOT / "updates.xml")
    p_ch.add_argument("--version", required=True)
    p_ch.add_argument("--app-id", default=None, help="32-char Chrome Extension ID")
    p_ch.add_argument("--pubkey-der", type=Path, default=None, help="DER SubjectPublicKeyInfo file to derive app-id")
    p_ch.add_argument("--crx-name", default=None, help="CRX release filename")
    p_ch.add_argument("--repo", default=DEFAULT_REPO)
    p_ch.add_argument("--tag", default=None, help="GitHub Release tag (defaults to v<version>)")

    args = parser.parse_args()
    tag = args.tag or f"v{args.version}"

    if args.browser == "firefox":
        digest = sha256_file(args.xpi)
        link = f"https://github.com/{args.repo}/releases/download/{tag}/{args.xpi.name}"
        update_firefox_manifest(
            updates_path=args.updates_file,
            version=args.version,
            update_link=link,
            update_hash=f"sha256:{digest}",
            addon_id=args.addon_id,
            gecko_min_version=args.gecko_min,
            gecko_android_min_version=args.android_min,
        )
        print(f"Updated {args.updates_file} -> {args.version} ({link})")
        return 0

    app_id = args.app_id
    if not app_id and args.pubkey_der:
        app_id = chrome_extension_id_from_der_pubkey(args.pubkey_der.read_bytes())
    if not app_id or len(app_id) != 32:
        raise SystemExit("Either --app-id (32 chars) or --pubkey-der is required for Chrome updates.xml")

    crx_name = args.crx_name or f"gatecrasher-webext-{args.version}-chrome.crx"
    codebase = f"https://github.com/{args.repo}/releases/download/{tag}/{crx_name}"
    update_chrome_manifest(
        updates_xml_path=args.updates_file,
        app_id=app_id,
        version=args.version,
        codebase=codebase,
    )
    print(f"Updated {args.updates_file} -> {app_id} {args.version} ({codebase})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
