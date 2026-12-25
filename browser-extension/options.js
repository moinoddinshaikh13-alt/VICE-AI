const token = document.getElementById("token");
const enabled = document.getElementById("enabled");
const status = document.getElementById("status");
const websiteAccess = {origins: ["http://*/*", "https://*/*"]};

chrome.storage.local.get({token:"",enabled:false}).then(value => {
  token.value = value.token;
  enabled.checked = value.enabled;
});

document.getElementById("save").addEventListener("click", async () => {
  const value = token.value.trim();
  if (!enabled.checked) {
    await chrome.storage.local.set({token:value,enabled:false});
    let removed = false;
    try {
      removed = await chrome.permissions.remove(websiteAccess);
    } catch (_) {}
    status.textContent = removed
      ? "Browser connection disabled and optional website access revoked."
      : "Browser connection disabled. Optional website access was not present or could not be revoked.";
    return;
  }
  if (enabled.checked && value.length < 48) {
    status.textContent = "Paste the complete bridge token before enabling the connection.";
    return;
  }
  if (enabled.checked) {
    status.textContent = "Chrome or Edge may ask you to grant website access.";
    let granted = false;
    try {
      granted = await chrome.permissions.request(websiteAccess);
    } catch (_) {}
    if (!granted) {
      status.textContent = "Website access was not granted. VICE remains disconnected.";
      await chrome.storage.local.set({token:value,enabled:false});
      enabled.checked = false;
      return;
    }
  }
  await chrome.storage.local.set({token:value,enabled:enabled.checked});
  status.textContent = enabled.checked
    ? "Connection enabled. VICE can inspect and operate websites in this browser profile."
    : "Browser connection disabled.";
});
