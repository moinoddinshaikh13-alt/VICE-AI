# VICE Google Connectors — setup and security

VICE's Gmail, Google Calendar and Google Drive connectors use Google's official OAuth 2.0 desktop-app flow. Each provider is authorized separately, so you can connect only the services you intend to use.

## One-time Google Cloud setup

1. Open the [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select a project for your personal VICE installation.
3. Enable the **Gmail API**, **Google Calendar API**, and **Google Drive API** for that project.
4. Configure the OAuth consent screen and add your own Google account as a test user while the application is in Testing.
5. Create an OAuth client ID with application type **Desktop app**.
6. Download the OAuth client JSON file. Keep it on your PC; do not paste its contents into chat or commit it to the repository.
7. In VICE, open **Connectors → Import Desktop OAuth JSON** and select that downloaded file.
8. Select Connect on Gmail, Google Calendar, or Google Drive and finish Google's sign-in and consent page in your browser.

The imported client configuration is copied into VICE's per-user local connector directory and protected with the current Windows account ACL. VICE does not contain a bundled client ID or client secret.

## Permissions requested

VICE requests scopes only for the provider you connect:

| Provider | Requested access | Current actions |
|---|---|---|
| Gmail | OpenID/email identity, Gmail read-only, Gmail compose | Search unread messages; create a draft after explicit approval |
| Google Calendar | OpenID/email identity, Calendar events and Calendar events free/busy | View upcoming events; inspect free/busy; create or update an event after explicit approval |
| Google Drive | OpenID/email identity, Drive read-only | Search filenames; read supported PDF, DOCX, XLSX and text documents |

Google's Gmail compose permission can grant API-level capabilities beyond draft creation. VICE's current UI does not expose a send-email action. It also does not expose Drive deletion or file modification.

Google may require additional consent-screen configuration, test-user enrollment, or OAuth verification depending on the account type, requested scopes and whether the app is distributed publicly. Drive read-only and Gmail scopes can trigger Google's sensitive/restricted-scope requirements. Personal testing is not equivalent to production verification.

## Local security behavior

- OAuth authorization uses a random state value, PKCE (S256), and an ephemeral callback listener bound only to `127.0.0.1`.
- Authorization codes are exchanged directly with Google's token endpoint.
- Refresh/access tokens are encrypted with AES-GCM using VICE's existing DPAPI-protected per-user master key.
- There is no plaintext token-storage fallback. If protected key storage cannot be opened, VICE fails closed.
- Provider API requests use HTTPS and bounded request timeouts.
- Disconnect asks Google to revoke the stored provider token and removes the local provider token record only after the revocation endpoint reports success or an already-invalid token.
- VICE does not send connector tokens or provider content to an external VICE server.
- Gmail draft creation and Calendar create/update operations require a one-use VICE approval. Email sending and Drive deletion are not implemented.

A network request already accepted by Google cannot be undone by Emergency Stop. If Emergency Stop occurs while a provider write is in flight, VICE reports that the change may have completed; verify the provider before retrying.

## Official Google documentation

- [OAuth 2.0 for Desktop Apps](https://developers.google.com/identity/protocols/oauth2/native-app)
- [OAuth 2.0 for Web Server Applications — offline access and refresh tokens](https://developers.google.com/identity/protocols/oauth2/web-server)
- [Gmail API](https://developers.google.com/workspace/gmail/api/reference/rest)
- [Google Calendar API](https://developers.google.com/calendar/api/v3/reference)
- [Google Drive API](https://developers.google.com/workspace/drive/api/reference/rest/v3)
