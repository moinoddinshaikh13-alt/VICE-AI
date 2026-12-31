# VICE Real Browser Control extension

This extension is the bridge to the user's **existing Chrome or Edge profile**. It
does not launch another Chromium instance and does not read browser profile files.

## Install (developer/unpacked)

1. Keep VICE stopped while installing the extension.
2. Open `chrome://extensions` in Chrome or `edge://extensions` in Edge.
3. Enable **Developer mode**.
4. Select **Load unpacked** and choose this repository's `browser-extension` folder.
5. Start VICE and open Skills → Browser Automation. Copy the setup token shown there.
6. Open the extension's **Details → Extension options**, paste the token, enable
   the connection, and save.
7. Return to VICE. The Browser workspace should show that the normal browser is
   connected.

Install and enable the extension in **one browser profile at a time**. Choose
your Windows default browser (Chrome or Edge). If you want to switch browsers,
disable the extension in the first browser before enabling it in the other;
both browser instances must not poll the same VICE command queue concurrently.

## What the extension can access

The extension controls the active tab in the last-focused Chrome/Edge window; it does not guess between active tabs in other windows. Tab titles and visible page metadata are redacted for common private webmail sites. The extension requests tabs, windows, scripting, storage and alarms permissions. The windows permission is used only to focus the selected tab's browser window when you explicitly switch tabs. HTTP/HTTPS
website access is an optional permission requested only after you enable the
connection and press Save in the extension options. Chrome/Edge displays the
website-access permission prompt; if you deny it, VICE stays disconnected.
Install it only in the browser profile that you explicitly want VICE to control.
Disable the connection in extension options to disconnect VICE; the extension
also revokes its optional website access when you save the disabled state.

The bridge listens only on loopback (127.0.0.1), uses a random bearer token
stored under the VICE local application-data directory, and accepts browser
extension origins only. The token is shown in VICE's Browser workspace for
manual pairing; do not share it.

VICE receives tab IDs, titles and URLs (with sensitive query parameters
redacted), visible page text, headings, table rows, form metadata and inspected
interactive controls. It does not send field values, password fields or saved
credentials to the planner. Sensitive controls are excluded from automatic
typing. Common webmail page content (Gmail, Outlook, Yahoo Mail and Proton Mail) remains hidden by default. The extension does not
access saved passwords, export cookies, or read the browser profile database.

## Browser Agent capabilities and boundaries

VICE now uses the connected real-browser session for its browser-agent workflow.
The agent plans one action at a time, inspects the page again after each action,
and uses a bounded 40-action workflow budget.

Supported interaction primitives include:
- Open, list, activate, switch and close tabs; navigate and use browser history.
- Inspect visible text, headings, tables, forms, links and common interactive controls.
- Click eligible links and controls; fill eligible non-sensitive text fields without
  submitting. Explicitly supplied contact details can be entered only after approval
  and are never read back to the planner.
- Submit eligible same-origin forms only after explicit approval. Password/file forms
  and GET forms that could place contact details in the URL are excluded. VICE reports
  success only when the resulting page displays a recognized confirmation.
- Select enabled dropdown options; toggle eligible checkboxes, radio buttons and
  ARIA switches; scroll; use a restricted keyboard-navigation key set.
- Wait briefly for dynamic pages, then reinspect.
- Search supported public search engines and verify query/results.
- Pause risky actions for approval and automatically resume the original workflow
  after approval; Emergency Stop cancels the workflow.

The interaction layer is intentionally bounded. Browser-internal pages, inaccessible
cross-origin frames, CAPTCHA and other anti-bot challenges, password entry, private
Gmail content, arbitrary file upload/download, and unapproved form submission are
not automatically operated. Websites can also implement custom controls in ways
that require additional site-specific support. VICE must report these boundaries
rather than claim a task succeeded.

This is not yet physical-device acceptance. Test the extension on the target
Windows laptop across ordinary websites, forms, tables, dynamic content, multi-tab
tasks, approvals, denied permissions and Emergency Stop before marking the Browser
Agent complete.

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
