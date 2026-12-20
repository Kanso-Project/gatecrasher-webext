# -*- coding: utf-8 -*-
"""Offline tests for Firefox & Chrome MV3 builds and self-hosted update manifests."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build as build_mod  # noqa: E402
import update_manifest as upd_mod  # noqa: E402


def test_build_produces_valid_firefox_and_chrome_packages(tmp_path):
    outputs = build_mod.build_all(
        src_dir=REPO_ROOT / "src",
        dist_dir=tmp_path,
        chrome_update_url="https://raw.githubusercontent.com/Kanso-Project/gatecrasher-webext/main/updates.xml",
    )

    ff_manifest = json.loads((outputs["firefox_dir"] / "manifest.json").read_text(encoding="utf-8"))
    ch_manifest = json.loads((outputs["chrome_dir"] / "manifest.json").read_text(encoding="utf-8"))
    crx_manifest = json.loads((outputs["chrome_crx_dir"] / "manifest.json").read_text(encoding="utf-8"))

    assert ff_manifest["manifest_version"] == 3
    assert ch_manifest["manifest_version"] == 3
    assert ff_manifest["version"] == ch_manifest["version"]

    # Firefox-specific self-hosted signing & data collection metadata
    gecko = ff_manifest["browser_specific_settings"]["gecko"]
    assert gecko["id"] == "gatecrasher-sync@kanso-project.github.io"
    assert gecko["update_url"] == "https://raw.githubusercontent.com/Kanso-Project/gatecrasher-webext/main/updates.json"
    assert gecko["data_collection_permissions"]["required"] == ["none"]
    assert "gecko_android" in ff_manifest["browser_specific_settings"]
    assert "minimum_chrome_version" not in ff_manifest

    # Chrome unpacked/CWS package must omit Firefox keys & custom update_url
    assert "browser_specific_settings" not in ch_manifest
    assert "update_url" not in ch_manifest
    assert "theme_icons" not in ch_manifest["action"]
    assert ch_manifest["minimum_chrome_version"] == "109"

    # Firefox includes native theme_icons for dark/light toolbar adaptation
    assert len(ff_manifest["action"]["theme_icons"]) == 3

    # Optional self-hosted CRX staging includes Chrome update_url
    assert crx_manifest["update_url"].endswith("/updates.xml")

    # Verify transparent PNG icons exist and are bundled in both ZIPs
    for zip_key in ("firefox_zip", "chrome_zip"):
        zpath = outputs[zip_key]
        assert zpath.is_file()
        with zipfile.ZipFile(zpath) as zf:
            names = set(zf.namelist())
            assert {"manifest.json", "popup.html", "popup.js"}.issubset(names)
            for size in (16, 32, 48, 96, 128):
                assert f"icons/icon-{size}.png" in names
            for size in (16, 32, 48):
                assert f"icons/icon-light-{size}.png" in names
                assert f"icons/icon-dark-{size}.png" in names
            popup_html = zf.read("popup.html").decode("utf-8")
            popup_js = zf.read("popup.js").decode("utf-8")
            assert 'id="webui-btn"' in popup_html
            assert "Open Web UI" in popup_html
            assert "updateWebUiVisibility" in popup_js
            assert '"/ui"' in popup_js


def test_updates_json_and_updates_xml_generation(tmp_path):
    fake_xpi = tmp_path / "gatecrasher-webext-2.2.0-firefox.xpi"
    fake_xpi.write_bytes(b"signed-xpi-content")
    digest = upd_mod.sha256_file(fake_xpi)

    updates_json = tmp_path / "updates.json"
    data = upd_mod.update_firefox_manifest(
        updates_path=updates_json,
        version="2.2.0",
        update_link="https://github.com/Kanso-Project/gatecrasher-webext/releases/download/v2.2.0/gatecrasher-webext-2.2.0-firefox.xpi",
        update_hash=f"sha256:{digest}",
    )
    entries = data["addons"]["gatecrasher-sync@kanso-project.github.io"]["updates"]
    assert len(entries) == 1
    assert entries[0]["version"] == "2.2.0"
    assert entries[0]["update_hash"] == f"sha256:{digest}"
    assert entries[0]["applications"]["gecko"]["strict_min_version"] == "140.0"

    # Updating same version replaces idempotently; adding newer version sorts ascending
    upd_mod.update_firefox_manifest(
        updates_path=updates_json,
        version="2.2.1",
        update_link="https://github.com/Kanso-Project/gatecrasher-webext/releases/download/v2.2.1/gatecrasher-webext-2.2.1-firefox.xpi",
        update_hash="sha256:" + "0" * 64,
    )
    reloaded = json.loads(updates_json.read_text(encoding="utf-8"))
    versions = [e["version"] for e in reloaded["addons"]["gatecrasher-sync@kanso-project.github.io"]["updates"]]
    assert versions == ["2.2.0", "2.2.1"]

    # Chrome extension ID derivation + Omaha updates.xml
    app_id = upd_mod.chrome_extension_id_from_der_pubkey(b"sample-der-pubkey-bytes")
    assert len(app_id) == 32
    assert set(app_id).issubset(set("abcdefghijklmnop"))

    updates_xml = tmp_path / "updates.xml"
    upd_mod.update_chrome_manifest(
        updates_xml_path=updates_xml,
        app_id=app_id,
        version="2.2.0",
        codebase="https://github.com/Kanso-Project/gatecrasher-webext/releases/download/v2.2.0/gatecrasher-webext-2.2.0-chrome.crx",
    )
    root = ET.fromstring(updates_xml.read_text(encoding="utf-8"))
    assert root.attrib["protocol"] == "2.0"
    app_el = root.find("{http://www.google.com/update2/response}app")
    assert app_el is not None and app_el.attrib["appid"] == app_id


def test_repo_root_updates_json_and_package_version_match():
    base = json.loads((REPO_ROOT / "src" / "manifest.base.json").read_text(encoding="utf-8"))
    pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
    assert base["version"] == pkg["version"]

    root_updates = json.loads((REPO_ROOT / "updates.json").read_text(encoding="utf-8"))
    assert "gatecrasher-sync@kanso-project.github.io" in root_updates["addons"]
    assert isinstance(root_updates["addons"]["gatecrasher-sync@kanso-project.github.io"]["updates"], list)
