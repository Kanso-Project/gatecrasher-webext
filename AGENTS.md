# `gatecrasher-webext` Agent Rules (`AGENTS.md`)

> **Master Rules:** Follow `development.kanso/AGENTS.md` ([GitHub](https://github.com/Kanso-Project/development.kanso/blob/main/AGENTS.md)) for Kanso-Project hygiene and portability standards.

## 1. Local Verification Commands

```bash
python3 -m pytest -v tests
python3 scripts/build.py
node --check src/popup.js
npx --yes web-ext@latest lint --self-hosted --source-dir dist/firefox --warnings-as-errors
```

## 2. Architecture & Release Rules

- **Dual-browser MV3 source (`src/`):** Keep shared extension logic in `src/popup.html`, `src/popup.js`, `src/icons/`, and `src/manifest.base.json`. Keep Firefox-only keys (`browser_specific_settings.gecko` with `update_url` and `data_collection_permissions`, plus `gecko_android`) exclusively in `src/manifest.firefox.json` and Chrome-only keys exclusively in `src/manifest.chrome.json`.
- **Self-hosted Firefox updates:** `update_url` MUST stay `https://raw.githubusercontent.com/Kanso-Project/gatecrasher-webext/main/updates.json` and Gecko ID MUST stay `gatecrasher-sync@kanso-project.github.io` so existing installations auto-update seamlessly.
- **No secrets or private keys in Git:** Never commit `AMO_JWT_ISSUER`, `AMO_JWT_SECRET`, or `*.pem` Chrome CRX signing keys.
- **Portability & Hygiene:** UNIX LF line endings, no UTF-8 BOM, zero hardcoded local paths or RFC 1918 LAN IPs in committed files/docs/tests.
- **Git Signing:** Pass `--no-gpg-sign` on `git commit` and `--no-sign` on `git tag` in automated environments without GPG access.
