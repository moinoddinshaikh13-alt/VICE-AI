# VICE Real Browser Control extension

This extension is the bridge to the user's **existing Chrome or Edge profile**. It
does not launch another Chromium instance and does not read browser profile files.

## Install (developer/unpacked)

1. Keep VICE stopped while installing the extension.
2. Open `chrome://extensions` in Chrome or `edge://extensions` in Edge.
3. Enable **Developer mode**.
4. Select **Load unpacked** and choose this repository's `browser-extension` folder.
5. Start VICE and open Skills → Browser. Copy the setup token shown there.
6. Open the extension's **Details → Extension options**, paste the token, enable
   the connection, and save.
7. Return to VICE. The Browser workspace should show that the normal browser is
   connected.

Install and enable the extension in **one browser profile at a time**. Choose
your Windows default browser (Chrome or Edge). If you want to switch browsers,
disable the extension in the first browser before enabling it in the other;
both browser instances must not poll the same VICE command queue concurrently.

## What the extension can access

The extension requests the tabs and scripting permissions and HTTP/HTTPS host
access so it can operate the pages the user asks VICE to control. Chrome/Edge
will show the permissions during installation. Install it only in the browser
profile that you explicitly want VICE to control. Disable it in extension
settings to disconnect it.

The bridge listens only on loopback (127.0.0.1), uses a random bearer token
stored under the VICE local application-data directory, and accepts browser
extension origins only. The token is shown in VICE's Browser workspace for
manual pairing; do not share it.

VICE receives tab IDs, titles and URLs (with sensitive query parameters
redacted), plus visible page text and safe element descriptions when a page is
inspected. Password fields and sensitive text-entry fields are excluded.
Gmail page content is hidden by default. The extension does not access saved
passwords, export cookies, or read the browser profile database.

## Current implementation boundary

This package provides the real-profile connection, tab inventory, tab creation,
activation, closing, navigation, inspection, safe click/type/search and history
commands. Multi-tab natural-language planning and end-to-end approval behavior
must be validated with the VICE integration tests and then on the target Windows
device. It must not be described as complete until those checks pass.

## Troubleshooting

- If VICE says the extension is disconnected, check that VICE is running, the
  extension is enabled, and the exact current setup token was saved.
- If the bridge token changes after a local reset, replace it in extension
  options.
- If a page is not inspectable, check whether the browser blocks extension
  access to that page (browser internal pages and restricted pages cannot be
  scripted).
- Browser permission prompts, autoplay restrictions and website security
  controls remain controlled by Chrome/Edge and may require a direct user click.
