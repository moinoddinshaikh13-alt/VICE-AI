const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "..", "browser-extension", "service_worker.js"),
  "utf8"
);

function loadWorker(document, {tabs = [], focusedTabId = null} = {}) {
  const noOpEvent = {addListener() {}};
  const chrome = {
    tabs: {
      query: async query => query.lastFocusedWindow
        ? tabs.filter(tab => tab.id === focusedTabId)
        : tabs
    },
    storage: {
      local: {
        get: async defaults => ({...defaults}),
        set: async () => {}
      },
      onChanged: noOpEvent
    },
    alarms: {create() {}, onAlarm: noOpEvent},
    runtime: {onStartup: noOpEvent, onInstalled: noOpEvent}
  };
  const context = {
    chrome,
    crypto: {randomUUID: () => "01234567-89ab-cdef-0123-456789abcdef"},
    URL,
    CSS: {escape: value => String(value)},
    document,
    location: {
      href: "https://example.com/form",
      origin: "https://example.com",
      hostname: "example.com",
      pathname: "/form"
    },
    navigator: {userAgent: "Chrome"},
    setTimeout,
    clearTimeout,
    console
  };
  vm.createContext(context);
  vm.runInContext(source, context, {filename: "service_worker.js"});
  return context;
}

test("submit controls cannot bypass the separately approved form-submit path", () => {
  let clicked = false;
  let submitted = false;
  const form = {
    method: "post",
    getAttribute: name => name === "action" ? "/submit" : null,
    querySelector: () => null,
    requestSubmit: () => { submitted = true; }
  };
  const submitButton = {
    tagName: "BUTTON",
    innerText: "Submit application",
    textContent: "Submit application",
    labels: [],
    value: "",
    disabled: false,
    readOnly: false,
    getAttribute: name => name === "type" ? "submit" : null,
    closest: () => form,
    hasAttribute: () => false,
    click: () => { clicked = true; }
  };
  const context = loadWorker({
    querySelector: () => submitButton
  });

  assert.throws(
    () => context.actOnPage("click", {
      elementId: "v1",
      expectedLabel: "Submit application",
      expectedHref: ""
    }),
    /separately approved submit action/
  );
  assert.equal(clicked, false);
  assert.equal(submitted, false);
});

test("approved form submission rejects submitter-level external destinations and new-window targets", () => {
  const context = loadWorker({});
  const form = {
    method: "post",
    getAttribute: name => name === "action" ? "/submit" : null,
    querySelector: () => null
  };
  const submitter = overrides => ({
    getAttribute: name => overrides[name] ?? null
  });

  const external = context.getFormSubmissionDetails(
    submitter({"formaction": "https://outside.example/collect"}), form
  );
  assert.equal(external.allowed, false);

  const newWindow = context.getFormSubmissionDetails(
    submitter({"formtarget": "_blank"}), form
  );
  assert.equal(newWindow.allowed, false);

  const sensitiveQueryForm = {
    method: "post",
    getAttribute: name => name === "action"
      ? "/submit?recipient=person%40example.com" : null,
    querySelector: () => null
  };
  assert.equal(
    context.getFormSubmissionDetails(submitter({}), sensitiveQueryForm).allowed,
    false
  );

  const disabled = context.getFormSubmissionDetails({
    disabled: true,
    getAttribute: () => null
  }, form);
  assert.equal(disabled.allowed, false);

  const sameOrigin = context.getFormSubmissionDetails(submitter({}), form);
  assert.equal(sameOrigin.allowed, true);
  assert.equal(sameOrigin.action.href, "https://example.com/submit");
});


test("tab inventory selects the active tab in the last-focused window and redacts webmail identity", async () => {
  const tabs = [
    {
      id: 1, title: "Inbox person@example.com",
      url: "https://mail.google.com/mail/u/0/#inbox/private-subject",
      active: true, windowId: 1
    },
    {
      id: 2, title: "Search for person@example.com",
      url: "https://example.com/search", active: true, windowId: 2
    },
    {
      id: 3, title: "tax-return.pdf",
      url: "file:///C:/Users/Person/Documents/tax-return.pdf",
      active: false, windowId: 3
    }
  ];
  const context = loadWorker({}, {tabs, focusedTabId: 2});
  const result = await context.runCommand({operation: "tabs.list"});
  assert.equal(result.tabs[0].focused, false);
  assert.equal(result.tabs[1].focused, true);
  assert.equal(result.tabs[0].title, "Mail site (content hidden)");
  assert.equal(result.tabs[0].url, "https://mail.google.com/");
  assert.equal(result.tabs[1].title, "Search for [email redacted]");
  assert.equal(result.tabs[2].url, "");
  assert.equal(result.tabs[2].title, "Restricted browser page");
});

test("local files and browser-internal URLs are not exposed to the bridge", () => {
  const context = loadWorker({});
  assert.equal(
    context.sanitizeUrl("file:///C:/Users/Person/Documents/tax-return.pdf"),
    ""
  );
  assert.equal(
    context.sanitizeTitle("tax-return.pdf", "file:///C:/Users/Person/Documents/tax-return.pdf"),
    "Restricted browser page"
  );
  assert.equal(context.sanitizeUrl("chrome://settings/"), "");
  assert.equal(context.sanitizeTitle("Settings", "chrome://settings/"), "Restricted browser page");
  assert.equal(context.sanitizeUrl("about:blank"), "about:blank");
  assert.equal(context.sanitizeTitle("", "about:blank"), "Blank tab");
});

test("form eligibility honors the document base URL and inherited target", () => {
  const crossOriginContext = loadWorker({
    baseURI: "https://outside.example/base/",
    querySelector: () => null
  });
  const form = {
    method: "post",
    getAttribute: name => name === "action" ? "/submit" : null,
    querySelector: () => null
  };
  const submitter = {disabled: false, getAttribute: () => null};
  const baseRedirect = crossOriginContext.getFormSubmissionDetails(submitter, form);
  assert.equal(baseRedirect.action.origin, "https://outside.example");
  assert.equal(baseRedirect.allowed, false);

  const baseTargetContext = loadWorker({
    baseURI: "https://example.com/",
    querySelector: selector => selector === "base[target]"
      ? {getAttribute: () => "_blank"} : null
  });
  const inheritedNewWindow = baseTargetContext.getFormSubmissionDetails(submitter, form);
  assert.equal(inheritedNewWindow.target, "_blank");
  assert.equal(inheritedNewWindow.allowed, false);
});

test("URL metadata redacts personal data inside generic query values", () => {
  const context = loadWorker({});
  const emailUrl = new URL(context.sanitizeUrl(
    "https://example.com/search?q=person%40example.com"
  ));
  assert.equal(emailUrl.searchParams.get("q"), "[redacted]");

  const phoneUrl = new URL(context.sanitizeUrl(
    "https://example.com/lookup?ref=%2B14155550123"
  ));
  assert.equal(phoneUrl.searchParams.get("ref"), "[redacted]");

  const ordinary = new URL(context.sanitizeUrl(
    "https://example.com/search?q=Manchester%20United"
  ));
  assert.equal(ordinary.searchParams.get("q"), "Manchester United");
});

test("submission eligibility includes controls associated through the form attribute", () => {
  const context = loadWorker({});
  const submitter = {disabled: false, getAttribute: () => null};
  const base = {
    method: "post",
    getAttribute: name => name === "action" ? "/submit" : null
  };
  const associatedPassword = context.getFormSubmissionDetails(submitter, {
    ...base,
    elements: [{type: "password", name: "accountPassword"}]
  });
  assert.equal(associatedPassword.allowed, false);

  const associatedApiKey = context.getFormSubmissionDetails(submitter, {
    ...base,
    elements: [{type: "text", name: "api_key"}]
  });
  assert.equal(associatedApiKey.allowed, false);

  const associatedContactOnGet = context.getFormSubmissionDetails(submitter, {
    ...base,
    method: "get",
    elements: [{type: "email", name: "contactEmail"}]
  });
  assert.equal(associatedContactOnGet.allowed, false);

  const ordinaryPost = context.getFormSubmissionDetails(submitter, {
    ...base,
    elements: [{type: "text", name: "comment"}]
  });
  assert.equal(ordinaryPost.allowed, true);
});

test("tab and page titles hide webmail identity and redact common personal data", () => {
  const context = loadWorker({});
  assert.equal(
    context.sanitizeTitle("Receipt for person@example.com", "https://example.com/"),
    "Receipt for [email redacted]"
  );
  assert.equal(
    context.sanitizeTitle("Private message subject", "https://mail.google.com/mail/u/0/"),
    "Mail site (content hidden)"
  );
});

test("multi-tab commands create, activate, navigate and close the exact Chrome tab", async () => {
  const tabState = new Map([
    [7, {id: 7, windowId: 1, url: "https://example.com/start", title: "Start", status: "complete"}],
    [8, {id: 8, windowId: 1, url: "https://youtube.com/", title: "YouTube", status: "complete"}]
  ]);
  let nextId = 9;
  const calls = [];
  const context = loadWorker({});
  context.chrome.tabs = {
    query: async () => Array.from(tabState.values()),
    get: async id => {
      const tab = tabState.get(Number(id));
      if (!tab) throw new Error("No such tab");
      return {...tab};
    },
    create: async options => {
      const tab = {
        id: nextId++, windowId: 1, url: options.url || "about:blank",
        title: "Created tab", status: "complete", active: options.active !== false
      };
      tabState.set(tab.id, tab);
      calls.push(["create", tab.id, options.url]);
      return {...tab};
    },
    update: async (id, changes) => {
      const tab = tabState.get(Number(id));
      if (!tab) throw new Error("No such tab");
      Object.assign(tab, changes);
      if (changes.url) tab.status = "complete";
      calls.push(["update", Number(id), changes]);
      return {...tab};
    },
    remove: async id => {
      if (!tabState.has(Number(id))) throw new Error("No such tab");
      tabState.delete(Number(id));
      calls.push(["remove", Number(id)]);
    },
    onUpdated: {addListener() {}, removeListener() {}}
  };
  context.chrome.windows = {
    update: async (id, changes) => {
      calls.push(["focus-window", id, changes]);
      return {id, ...changes};
    }
  };

  const created = await context.runCommand({
    operation: "tabs.create", params: {url: "https://www.google.com/", active: true}
  });
  assert.equal(created.tabId, 9);
  assert.equal(created.url, "https://www.google.com/");

  const activated = await context.runCommand({
    operation: "tabs.activate", params: {tabId: 8}
  });
  assert.equal(activated.activated, true);
  assert.equal(activated.tabId, 8);
  assert.ok(calls.some(call => call[0] === "focus-window" && call[1] === 1));

  const navigated = await context.runCommand({
    operation: "tabs.navigate", params: {tabId: 9, url: "https://www.google.com/search?q=nature"}
  });
  assert.equal(navigated.tabId, 9);
  assert.equal(navigated.url, "https://www.google.com/search?q=nature");
  assert.equal(navigated.status, "complete");

  const closed = await context.runCommand({
    operation: "tabs.close", params: {tabId: 9}
  });
  assert.equal(closed.closed, true);
  assert.equal(tabState.has(9), false);
  assert.equal(tabState.has(7), true);
  assert.equal(tabState.has(8), true);
  assert.deepEqual(
    calls.filter(call => call[0] === "remove"),
    [["remove", 9]]
  );
});

test("multi-tab navigation rejects non-HTTP destinations before changing the tab", async () => {
  const tabState = new Map([
    [4, {id: 4, windowId: 1, url: "https://example.com/", title: "Example", status: "complete"}]
  ]);
  let updates = 0;
  const context = loadWorker({});
  context.chrome.tabs = {
    get: async id => ({...tabState.get(Number(id))}),
    update: async (id, changes) => {
      updates += 1;
      Object.assign(tabState.get(Number(id)), changes);
      return {...tabState.get(Number(id))};
    },
    onUpdated: {addListener() {}, removeListener() {}}
  };
  await assert.rejects(
    context.runCommand({
      operation: "tabs.navigate", params: {tabId: 4, url: "file:///C:/private.txt"}
    }),
    /Only HTTP and HTTPS/
  );
  assert.equal(updates, 0);
  assert.equal(tabState.get(4).url, "https://example.com/");
});

test("page inspection is self-contained in Chrome's injected isolated world and inventories Google search", () => {
  const worker = loadWorker({});
  const form = {
    method: "get",
    getAttribute: () => null
  };
  const searchInput = {
    tagName: "INPUT",
    type: "text",
    name: "q",
    value: "",
    labels: [],
    disabled: false,
    readOnly: false,
    isContentEditable: false,
    target: "",
    getBoundingClientRect: () => ({width: 420, height: 40}),
    setAttribute: () => {},
    getAttribute: name => ({
      type: "text",
      name: "q",
      placeholder: "Search",
      "aria-label": "Search"
    })[name] || null,
    hasAttribute: () => false,
    closest: selector => selector === "form" ? form : null
  };
  const submitButton = {
    tagName: "INPUT",
    type: "submit",
    name: "submit",
    value: "Google Search",
    labels: [],
    disabled: false,
    readOnly: false,
    isContentEditable: false,
    target: "",
    getBoundingClientRect: () => ({width: 90, height: 32}),
    setAttribute: () => {},
    getAttribute: name => ({type: "submit", name: "submit"})[name] || null,
    hasAttribute: () => false,
    closest: selector => selector === "form" ? form : null
  };
  form.elements = [];
  const document = {
    title: "Google",
    baseURI: "https://www.google.com/",
    body: {innerText: "Google Search"},
    forms: [],
    querySelectorAll: selector => {
      if (selector.startsWith("a,button,input")) return [searchInput, submitButton];
      return [];
    }
  };
  const isolatedWorld = {
    document,
    location: {
      href: "https://www.google.com/",
      hostname: "www.google.com",
      origin: "https://www.google.com"
    },
    URL,
    getComputedStyle: () => ({display: "block", visibility: "visible"})
  };

  // Chrome serializes the injected function; deliberately do not copy any
  // service-worker helper functions into this isolated execution context.
  const snapshot = vm.runInNewContext(
    "(" + worker.inspectPage.toString() + ")()",
    isolatedWorld
  );

  assert.equal(snapshot.url, "https://www.google.com/");
  assert.equal(snapshot.title, "Google");
  assert.match(snapshot.text, /Google Search/);
  assert.equal(snapshot.elements.length, 2);
  assert.equal(snapshot.elements[0].name, "q");
  assert.equal(snapshot.elements[0].type_allowed, true);
  assert.equal(snapshot.elements[0].search_allowed, true);
  assert.equal(snapshot.elements[1].submit_allowed, true);
  assert.equal(snapshot.elements[1].requires_approval, true);
});

