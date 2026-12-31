const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "..", "browser-extension", "options.js"),
  "utf8"
);

async function loadOptions(initial, permissionApi = {}) {
  let saveHandler = null;
  const elements = {
    token: {value: "",},
    enabled: {checked: false},
    status: {textContent: ""},
    save: {addEventListener: (_event, handler) => { saveHandler = handler; }}
  };
  const stored = {...initial};
  const chrome = {
    storage: {
      local: {
        get: async defaults => ({...defaults, ...stored}),
        set: async value => Object.assign(stored, value)
      }
    },
    permissions: {
      request: permissionApi.request || (async () => true),
      remove: permissionApi.remove || (async () => true)
    }
  };
  vm.runInNewContext(source, {
    chrome,
    document: {getElementById: id => elements[id]}
  });
  await Promise.resolve();
  await Promise.resolve();
  return {
    elements,
    stored,
    save: async () => {
      assert.equal(typeof saveHandler, "function");
      await saveHandler();
    }
  };
}

test("disabling the browser connection remains disabled even if permission revocation fails", async () => {
  const options = await loadOptions(
    {token: "t".repeat(64), enabled: true},
    {remove: async () => { throw new Error("permission API unavailable"); }}
  );
  options.elements.enabled.checked = false;
  await options.save();
  assert.equal(options.stored.enabled, false);
  assert.match(options.elements.status.textContent, /Browser connection disabled/);
});

test("a failed website permission request leaves browser control disabled", async () => {
  const options = await loadOptions(
    {token: "t".repeat(64), enabled: false},
    {request: async () => { throw new Error("permission prompt failed"); }}
  );
  options.elements.enabled.checked = true;
  await options.save();
  assert.equal(options.stored.enabled, false);
  assert.equal(options.elements.enabled.checked, false);
  assert.match(options.elements.status.textContent, /Website access was not granted/);
});

test("the extension only enables after optional website access is granted", async () => {
  const options = await loadOptions(
    {token: "t".repeat(64), enabled: false},
    {request: async () => true}
  );
  options.elements.enabled.checked = true;
  await options.save();
  assert.equal(options.stored.enabled, true);
  assert.match(options.elements.status.textContent, /Connection enabled/);
});
