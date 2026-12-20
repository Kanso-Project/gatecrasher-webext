# Kanso Gatecrasher Session Sync (`gatecrasher-webext`)

Companion Manifest V3 browser extension for **Firefox (Desktop & Android)** and **Chrome / Chromium / Edge / Brave** that syncs an active browser tab's `HttpOnly` cookies (including `cf_clearance` and partitioned/apex cookies), `User-Agent`, and `Sec-CH-UA` Client Hints to [`service.kanso.gatecrasher`](https://github.com/Kanso-Project/service.kanso.gatecrasher) in one click.

Distributed **exclusively via GitHub Releases** using this repository as the self-hosted auto-update manifest (`updates.json` for Firefox, optional `updates.xml` for Chrome CRX3).

---

## Installation

### Firefox (Desktop & Android — Signed & Auto-Updating)
1. Open the latest release on [**GitHub Releases**](https://github.com/Kanso-Project/gatecrasher-webext/releases/latest).
2. Download and install `gatecrasher-webext-<version>-firefox.xpi` (signed via Mozilla AMO's unlisted self-distribution channel).
3. Firefox automatically checks [`updates.json`](https://raw.githubusercontent.com/Kanso-Project/gatecrasher-webext/main/updates.json) for future signed `.xpi` releases — no Mozilla Store listing required.
4. In Firefox **Add-ons -> Kanso Gatecrasher Session Sync -> Permissions**, allow access for sites you want to sync (or approve the prompt on first click).

### Chrome / Edge / Brave / Chromium
1. **Unpacked install:** Download `gatecrasher-webext-<version>-chrome.zip` from [**GitHub Releases**](https://github.com/Kanso-Project/gatecrasher-webext/releases/latest), extract it, open `chrome://extensions` (or `edge://extensions`), enable **Developer mode**, click **Load unpacked**, and select the extracted folder containing `manifest.json`.
2. **Signed CRX3 & Self-Hosted Auto-Updates (`updates.xml`):** Every GitHub Release also publishes a persistently signed `gatecrasher-webext-<version>-chrome.crx` (Extension ID: `koeboceeengeeimjgknaklflaeilgfgi`) with its auto-update feed hosted at [`updates.xml`](https://raw.githubusercontent.com/Kanso-Project/gatecrasher-webext/main/updates.xml).

---

## Usage with `service.kanso.gatecrasher`

1. In Kodi, ensure `service.kanso.gatecrasher` is running (`Bind Address = 0.0.0.0` if syncing from another phone/PC on your LAN).
2. Open the protected site in your browser and complete any interactive check.
3. Click the **Kanso Gatecrasher Session Sync** toolbar icon:
   - Enter your Gatecrasher base URL (e.g. `http://127.0.0.1:8191` or `http://192.0.2.10:8191`) or paste the full Kodi QR `/ui?token=...` URL.
   - Leave **LAN PIN / Pairing Token** blank if no LAN PIN is configured in Kodi.
   - Click **Test Service** to verify connectivity, then **Sync Active Tab**.

---

## Automated GitHub Signing & Release Setup

Pushing a version tag matching `src/manifest.base.json` (e.g. `v2.2.0`) triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which:
1. Validates `src/popup.js`, runs `pytest`, builds `dist/firefox` and `dist/chrome`, and lints the Firefox package with `web-ext lint`.
2. Submits `dist/firefox` to Mozilla AMO with `web-ext sign --channel=unlisted` and downloads the signed `.xpi`.
3. Updates `updates.json` with the GitHub Release download URL and `sha256:` `update_hash`, commits it back to `main` (`[skip ci]`), and publishes the GitHub Release with:
   - `gatecrasher-webext-<version>-firefox.xpi` (Mozilla AMO signed)
   - `gatecrasher-webext-<version>-chrome.zip` (Chrome / Edge / Brave MV3 package)
   - `gatecrasher-webext-<version>-chrome.crx` (optional, when `CHROME_CRX_PRIVATE_KEY` is configured)
   - `SHA256SUMS.txt`

### Required Repository Secrets (`Settings -> Secrets and variables -> Actions`)

| Secret | Required? | Where to Obtain |
| :--- | :---: | :--- |
| `AMO_JWT_ISSUER` | **Required (Firefox signing)** | [Mozilla Add-on Developer Hub API Keys](https://addons.mozilla.org/developers/addon/api/key/) (`JWT issuer`) |
| `AMO_JWT_SECRET` | **Required (Firefox signing)** | [Mozilla Add-on Developer Hub API Keys](https://addons.mozilla.org/developers/addon/api/key/) (`JWT secret`) |
| `CHROME_CRX_PRIVATE_KEY` | Optional (Chrome `.crx` + `updates.xml`) | Persistent RSA-2048 PEM key (`openssl genrsa 2048`) — keep the same key across releases so Chrome preserves the extension ID |

### Cutting a Release

```bash
# 1. Bump "version" in src/manifest.base.json and package.json (e.g. 2.2.0)
# 2. Verify locally
python3 -m pytest tests
python3 scripts/build.py

# 3. Commit, tag, and push
git commit -am "Release v2.2.0"
git tag -a v2.2.0 -m "Kanso Gatecrasher Session Sync v2.2.0"
git push origin main v2.2.0
```

---

## Local Development

```bash
# Build dist/firefox, dist/chrome, and ZIPs
python3 scripts/build.py

# Run unit tests
python3 -m pytest -v tests

# Lint Firefox package (requires Node.js / npx)
npx --yes web-ext@latest lint --self-hosted --source-dir dist/firefox --warnings-as-errors
```

## License

Licensed under the **MIT License** (see [LICENSE](LICENSE)).
