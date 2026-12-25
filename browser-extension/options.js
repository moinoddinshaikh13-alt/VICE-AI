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
  if (enabled.checked && value.length < 48) {
    status.textContent = "Paste the complete bridge token before enabling the connection.";
    return;
  }
  if (enabled.checked) {
    let granted = await chrome.permissions.contains(websiteAccess);
    if (!granted) {
      status.textContent = "Chrome or Edge will ask you to grant website access.";
      granted = await chrome.permissions.request(websiteAccess);
    }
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
