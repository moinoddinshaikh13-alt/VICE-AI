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
    const removed = await chrome.permissions.remove(websiteAccess);
    await chrome.storage.local.set({token:value,enabled:false});
    status.textContent = removed
      ? "Browser connection disabled and optional website access revoked."
      : "Browser connection disabled. No optional website access remained to revoke.";
    return;
  }
  if (enabled.checked && value.length < 48) {
    status.textContent = "Paste the complete bridge token before enabling the connection.";
    return;
  }
  if (enabled.checked) {
    status.textContent = "Chrome or Edge may ask you to grant website access.";
    const granted = await chrome.permissions.request(websiteAccess);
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
