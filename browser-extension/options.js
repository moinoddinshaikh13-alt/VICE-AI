const token = document.getElementById("token");
const enabled = document.getElementById("enabled");
const status = document.getElementById("status");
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
  await chrome.storage.local.set({token:value,enabled:enabled.checked});
  status.textContent = enabled.checked ? "Connection settings saved. Keep VICE running." : "Browser connection disabled.";
});
