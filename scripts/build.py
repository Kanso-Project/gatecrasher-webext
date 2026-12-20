#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic pure-Python builder for Firefox & Chrome MV3 Gatecrasher WebExtension packages."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
DIST_DIR = REPO_ROOT / "dist"
STATIC_FILES = ("popup.html", "popup.js")
ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge two manifest dictionaries without mutating inputs."""
    merged = dict(base)
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], val)
        else:
            merged[key] = val
    return merged


def load_merged_manifest(
    browser: str,
    src_dir: Path = SRC_DIR,
    version_override: str | None = None,
    chrome_update_url: str | None = None,
) -> dict:
    """Load manifest.base.json merged with browser-specific overrides."""
    base = json.loads((src_dir / "manifest.base.json").read_text(encoding="utf-8"))
    override_path = src_dir / f"manifest.{browser}.json"
    override = json.loads(override_path.read_text(encoding="utf-8")) if override_path.is_file() else {}
    manifest = deep_merge(base, override)
    if version_override:
        manifest["version"] = version_override
    if browser == "chrome" and chrome_update_url:
        manifest["update_url"] = chrome_update_url
    return manifest


def write_deterministic_zip(source_dir: Path, zip_path: Path) -> Path:
    """Pack source_dir into a deterministic ZIP archive."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file_path in sorted(p for p in source_dir.rglob("*") if p.is_file()):
            rel = file_path.relative_to(source_dir).as_posix()
            info = zipfile.ZipInfo(rel, date_time=ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, file_path.read_bytes())
    return zip_path


def stage_browser(
    browser: str,
    out_dir: Path,
    src_dir: Path = SRC_DIR,
    version_override: str | None = None,
    chrome_update_url: str | None = None,
) -> dict:
    """Stage unpacked extension directory for a target browser and return merged manifest."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = load_merged_manifest(
        browser=browser,
        src_dir=src_dir,
        version_override=version_override,
        chrome_update_url=chrome_update_url,
    )
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    for rel in STATIC_FILES:
        shutil.copy2(src_dir / rel, out_dir / rel)

    icons_src = src_dir / "icons"
    if icons_src.is_dir():
        shutil.copytree(icons_src, out_dir / "icons")

    return manifest


def build_all(
    src_dir: Path = SRC_DIR,
    dist_dir: Path = DIST_DIR,
    version_override: str | None = None,
    chrome_update_url: str | None = None,
) -> dict[str, Path]:
    """Build Firefox and Chrome unpacked directories and ZIP packages."""
    dist_dir.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, Path] = {}

    ff_dir = dist_dir / "firefox"
    ff_manifest = stage_browser("firefox", ff_dir, src_dir=src_dir, version_override=version_override)
    ver = str(ff_manifest["version"])
    outputs["firefox_dir"] = ff_dir
    outputs["firefox_zip"] = write_deterministic_zip(
        ff_dir,
        dist_dir / f"gatecrasher-webext-{ver}-firefox-unsigned.zip",
    )

    ch_dir = dist_dir / "chrome"
    stage_browser("chrome", ch_dir, src_dir=src_dir, version_override=version_override)
    outputs["chrome_dir"] = ch_dir
    outputs["chrome_zip"] = write_deterministic_zip(
        ch_dir,
        dist_dir / f"gatecrasher-webext-{ver}-chrome.zip",
    )

    if chrome_update_url:
        crx_dir = dist_dir / "chrome-crx"
        stage_browser(
            "chrome",
            crx_dir,
            src_dir=src_dir,
            version_override=version_override,
            chrome_update_url=chrome_update_url,
        )
        outputs["chrome_crx_dir"] = crx_dir

    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Firefox & Chrome Gatecrasher WebExtension packages.")
    parser.add_argument("--src-dir", type=Path, default=SRC_DIR)
    parser.add_argument("--dist-dir", type=Path, default=DIST_DIR)
    parser.add_argument("--version", default=None, help="Optional version override")
    parser.add_argument(
        "--chrome-update-url",
        default=None,
        help="Optional self-hosted updates.xml URL to stage dist/chrome-crx/ for CRX3 signing",
    )
    args = parser.parse_args()

    outputs = build_all(
        src_dir=args.src_dir,
        dist_dir=args.dist_dir,
        version_override=args.version,
        chrome_update_url=args.chrome_update_url,
    )
    for key, path in outputs.items():
        print(f"{key}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
