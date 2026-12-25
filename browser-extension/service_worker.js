const DEFAULT_BRIDGE = "http://127.0.0.1:47831";
let polling = false;

async function settings() {
  const cfg = await chrome.storage.local.get({
    bridgeUrl: DEFAULT_BRIDGE, token: "", enabled: false, clientId: ""
  });
  if (!cfg.clientId) {
    cfg.clientId = crypto.randomUUID();
    await chrome.storage.local.set({clientId: cfg.clientId});
  }
  return cfg;
}

function containsSensitiveQueryValue(value) {
  const text = String(value || "");
  return /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i.test(text) ||
    /\b(?:\+?\d[\d ().-]{8,}\d)\b/.test(text) ||
    /\b(?:\d[ -]*?){13,19}\b/.test(text);
}

function sanitizeUrl(raw) {
  try {
    const u = new URL(raw);
    if (u.protocol === "about:" && u.href === "about:blank") return "about:blank";
    if (u.protocol !== "http:" && u.protocol !== "https:") return "";
    if (MAIL_HOSTS.has(u.hostname.toLowerCase())) return u.origin + "/";
    for (const [key, value] of [...u.searchParams.entries()]) {
      if (/token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key) ||
          containsSensitiveQueryValue(value))
        u.searchParams.set(key, "[redacted]");
    }
    u.username = ""; u.password = "";
    return u.href.slice(0, 1000);
  } catch (_) { return ""; }
}

const MAIL_HOSTS = new Set([
  "mail.google.com", "gmail.com", "outlook.live.com", "outlook.office.com",
  "outlook.office365.com", "mail.yahoo.com", "proton.me", "mail.proton.me",
  "protonmail.com", "mail.protonmail.com"
]);

function sanitizeTitle(raw, rawUrl) {
  let host = "";
  try { host = new URL(rawUrl).hostname.toLowerCase(); } catch (_) {}
  let protocol = "";
  try { protocol = new URL(rawUrl).protocol; } catch (_) {}
  if (protocol === "about:" && String(rawUrl) === "about:blank") return "Blank tab";
  if (protocol !== "http:" && protocol !== "https:") return "Restricted browser page";
  if (MAIL_HOSTS.has(host)) return "Mail site (content hidden)";
  return String(raw || "")
    .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[email redacted]")
    .replace(/\b(?:\+?\d[\d ().-]{8,}\d)\b/g, "[phone or account number redacted]")
    .replace(/\b(?:\d[ -]*?){13,19}\b/g, "[card number redacted]")
    .slice(0, 200);
}

async function bridgeFetch(path, options = {}) {
  const cfg = await settings();
  if (!cfg.enabled || !cfg.token) throw new Error("VICE browser bridge is not configured.");
  const response = await fetch(cfg.bridgeUrl + path, {
    ...options,
    headers: {
      "Authorization": "Bearer " + cfg.token,
      "Content-Type": "application/json",
      "X-VICE-Client": cfg.clientId,
      "X-VICE-Browser": navigator.userAgent.includes("Edg/") ? "Edge" : "Chrome",
      ...(options.headers || {})
    },
    cache: "no-store"
  });
  if (response.status === 204) return null;
  if (!response.ok) throw new Error("VICE bridge returned HTTP " + response.status);
  return await response.json();
}

function isPrivateMailHost(host) {
  return MAIL_HOSTS.has(String(host || "").toLowerCase());
}
function getFormSubmissionDetails(submitter, form) {
  if (!submitter || !form) return {allowed: false, action: null, method: "", target: ""};
  let action = null;
  try {
    const rawAction = submitter.getAttribute("formaction") ||
      form.getAttribute("action") || location.href;
    action = new URL(rawAction, document.baseURI || location.href);
  } catch (_) {}
  const method = String(
    submitter.getAttribute("formmethod") || form.method || "get"
  ).toLowerCase();
  const target = String(
    submitter.getAttribute("formtarget") || form.getAttribute("target") ||
      document.querySelector?.("base[target]")?.getAttribute?.("target") || "_self"
  ).toLowerCase();
  const sensitiveAction = action && (
    [...action.searchParams.keys()].some(key =>
      /token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key)) ||
    [...action.searchParams.values()].some(value =>
      /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i.test(value) ||
      /\b(?:\+?\d[\d ().-]{8,}\d)\b/.test(value) ||
      /\b(?:\d[ -]*?){13,19}\b/.test(value))
  );
  // form.elements includes controls associated through the HTML form= attribute,
  // even when those controls are not descendants of the form element.
  const associatedFields = Array.from(form.elements || []);
  const hasBlockedField = associatedFields.some(field => {
    const type = String(field.type || field.getAttribute?.("type") || "").toLowerCase();
    const name = String(field.name || field.getAttribute?.("name") || "");
    const autocomplete = String(field.autocomplete || field.getAttribute?.("autocomplete") || "");
    return ["password", "file"].includes(type) ||
      /password|passcode|one[-_ ]?time|otp|secret|api[_-]?key|credit[_-]?card|cvv|cvc|bank[_-]?account|ssn/i
        .test(name + " " + autocomplete);
  });
  const sensitiveGet = method === "get" && associatedFields.some(field => {
    const type = String(field.type || field.getAttribute?.("type") || "").toLowerCase();
    const name = String(field.name || field.getAttribute?.("name") || "");
    return ["email", "tel"].includes(type) ||
      /email|e-mail|phone|mobile|telephone|address/i.test(name);
  });
  const allowed = !!(
    action && action.origin === location.origin &&
    !submitter.disabled &&
    ["get", "post"].includes(method) &&
    (!target || target === "_self") &&
    !sensitiveAction && !hasBlockedField && !sensitiveGet
  );
  return {allowed, action, method, target};
}

function inspectPage() {
  // chrome.scripting.executeScript serializes this function into the page's
  // isolated world. It cannot access service-worker lexical helpers, so keep
  // every helper used by the injected function inside this function.
  const privateMailHosts = new Set([
    "mail.google.com", "gmail.com", "outlook.live.com", "outlook.office.com",
    "outlook.office365.com", "mail.yahoo.com", "proton.me", "mail.proton.me",
    "protonmail.com", "mail.protonmail.com"
  ]);
  const containsSensitiveQueryValue = value => {
    const text = String(value || "");
    return /\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b/i.test(text) ||
      /\\b(?:\\+?\\d[\\d ().-]{8,}\\d)\\b/.test(text) ||
      /\\b(?:\\d[ -]*?){13,19}\\b/.test(text);
  };
  const sanitizeUrl = raw => {
    try {
      const url = new URL(raw);
      if (url.protocol === "about:" && url.href === "about:blank") return "about:blank";
      if (url.protocol !== "http:" && url.protocol !== "https:") return "";
      if (privateMailHosts.has(url.hostname.toLowerCase())) return url.origin + "/";
      for (const [key, value] of [...url.searchParams.entries()]) {
        if (/token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key) ||
            containsSensitiveQueryValue(value)) url.searchParams.set(key, "[redacted]");
      }
      url.username = ""; url.password = "";
      return url.href.slice(0, 1000);
    } catch (_) { return ""; }
  };
  const sanitizeTitle = (raw, rawUrl) => {
    let host = "";
    let protocol = "";
    try {
      const url = new URL(rawUrl);
      host = url.hostname.toLowerCase();
      protocol = url.protocol;
    } catch (_) {}
    if (protocol === "about:" && String(rawUrl) === "about:blank") return "Blank tab";
    if (protocol !== "http:" && protocol !== "https:") return "Restricted browser page";
    if (privateMailHosts.has(host)) return "Mail site (content hidden)";
    return String(raw || "")
      .replace(/\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b/gi, "[email redacted]")
      .replace(/\\b(?:\\+?\\d[\\d ().-]{8,}\\d)\\b/g, "[phone or account number redacted]")
      .replace(/\\b(?:\\d[ -]*?){13,19}\\b/g, "[card number redacted]")
      .slice(0, 200);
  };
  const isPrivateMailHost = host => privateMailHosts.has(String(host || "").toLowerCase());
function inspectPage() {
  // chrome.scripting.executeScript serializes this function into the page's
  // isolated world. It cannot access service-worker lexical helpers, so keep
  // every helper used by the injected function inside this function.
  const privateMailHosts = new Set([
    "mail.google.com", "gmail.com", "outlook.live.com", "outlook.office.com",
    "outlook.office365.com", "mail.yahoo.com", "proton.me", "mail.proton.me",
    "protonmail.com", "mail.protonmail.com"
  ]);
  const containsSensitiveQueryValue = value => {
    const text = String(value || "");
    return /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i.test(text) ||
      /\b(?:\+?\d[\d ().-]{8,}\d)\b/.test(text) ||
      /\b(?:\d[ -]*?){13,19}\b/.test(text);
  };
  const sanitizeUrl = raw => {
    try {
      const url = new URL(raw);
      if (url.protocol === "about:" && url.href === "about:blank") return "about:blank";
      if (url.protocol !== "http:" && url.protocol !== "https:") return "";
      if (privateMailHosts.has(url.hostname.toLowerCase())) return url.origin + "/";
      for (const [key, value] of [...url.searchParams.entries()]) {
        if (/token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key) ||
            containsSensitiveQueryValue(value)) url.searchParams.set(key, "[redacted]");
      }
      url.username = ""; url.password = "";
      return url.href.slice(0, 1000);
    } catch (_) { return ""; }
  };
  const sanitizeTitle = (raw, rawUrl) => {
    let host = "";
    let protocol = "";
    try {
      const url = new URL(rawUrl);
      host = url.hostname.toLowerCase();
      protocol = url.protocol;
    } catch (_) {}
    if (protocol === "about:" && String(rawUrl) === "about:blank") return "Blank tab";
    if (protocol !== "http:" && protocol !== "https:") return "Restricted browser page";
    if (privateMailHosts.has(host)) return "Mail site (content hidden)";
    return String(raw || "")
      .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[email redacted]")
      .replace(/\b(?:\+?\d[\d ().-]{8,}\d)\b/g, "[phone or account number redacted]")
      .replace(/\b(?:\d[ -]*?){13,19}\b/g, "[card number redacted]")
      .slice(0, 200);
  };
  const isPrivateMailHost = host => privateMailHosts.has(String(host || "").toLowerCase());
  const safePageUrl = () => sanitizeUrl(location.href);
  if (isPrivateMailHost(location.hostname)) {
    return {url: safePageUrl(), title: sanitizeTitle(document.title, location.href),
      text: "Private email content is hidden by VICE's browser privacy guard.",
      elements: []};
  }
  const visible = el => {
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return rect.width > 0 && rect.height > 0 &&
      style.display !== "none" && style.visibility !== "hidden";
  };
  const labelOf = el => {
    const tag = el.tagName.toLowerCase();
    const text = ["input", "textarea", "select"].includes(tag) ? "" :
      (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    const associated = el.labels ? Array.from(el.labels).map(item => item.innerText || item.textContent || "").join(" ") : "";
    const value = tag === "input" && ["button", "submit"].includes((el.getAttribute("type") || "").toLowerCase()) ? el.value : "";
    return (el.getAttribute("aria-label") || associated || text || value ||
      el.getAttribute("placeholder") || el.getAttribute("title") ||
      el.getAttribute("name") || "").replace(/\s+/g, " ").trim().slice(0, 160);
  };
  const sensitiveValues = Array.from(document.querySelectorAll(
    "input,textarea,select,[contenteditable=true],[role=textbox]"
  )).filter(el => /password|passcode|otp|secret|token|email|e-mail|phone|mobile|telephone|address|card|cvv|bank|account|ssn|message/i
    .test(labelOf(el) + " " + (el.getAttribute("name") || "") + " " + (el.getAttribute("type") || "")))
    .map(el => {
      if (el.tagName.toLowerCase() === "select") return el.selectedOptions?.[0]?.textContent || "";
      return el.value || el.innerText || el.textContent || "";
    }).map(value => String(value).trim()).filter(value => value.length >= 3 && value.length <= 2000);
  const redactText = value => {
    let output = String(value || "");
    for (const secret of sensitiveValues) output = output.split(secret).join("[sensitive value redacted]");
    output = output.replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[email redacted]");
    output = output.replace(/\b(?:\+?\d[\d ().-]{8,}\d)\b/g, "[phone or account number redacted]");
    output = output.replace(/\b(?:\d[ -]*?){13,19}\b/g, "[card number redacted]");
    return output.replace(/[ \t]+/g, " ").trim();
  };
  const nodes = Array.from(document.querySelectorAll(
    "a,button,input:not([type=file]):not([type=password]),textarea,select," +
    "[role=button],[role=checkbox],[role=radio],[role=switch],[role=combobox]," +
    "[role=option],[role=menuitem],[role=tab],[role=textbox],[contenteditable=true]"
  )).filter(visible).slice(0, 80);
  const elements = nodes.map((el, index) => {
    const id = "v" + (index + 1);
    el.setAttribute("data-vice-element-id", id);
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute("type") || "").toLowerCase();
    const name = el.getAttribute("name") || "";
    const label = labelOf(el);
    const rawHref = tag === "a" ? (el.href || "") : "";
    let sensitiveHref = false;
    try {
      const linkUrl = new URL(rawHref);
      sensitiveHref = [...linkUrl.searchParams.entries()].some(([key, value]) =>
        /token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key) ||
        containsSensitiveQueryValue(value));
    } catch (_) {}
    const href = sensitiveHref ? "" : rawHref;
    const risky = /password|passcode|otp|secret|token|payment|checkout|purchase|buy now|delete|remove|unsubscribe|sign in|log in|register|account|transfer|withdraw|bank|card|cvv|confirm|submit|save|update|edit|change|proceed|continue|accept|agree|authorize|enable|upload|download|subscribe|send message|post|publish|follow|unfollow|like|share|comment|invite|block|report|connect|disconnect|revoke|subscription|membership|plan|renewal/i.test(label + " " + name);
    const sensitive = /password|pass|secret|token|auth|otp|code|email|e-mail|phone|mobile|card|cvv|cvc|ssn|bank|account|address|payment|user.?name/i.test(label + " " + name);
    const safeButton = /^(menu|search|show more|show less|expand|collapse|next|previous|prev|filter|sort|refresh|open menu|close menu|view details|play(?:\s+video)?(?:\s+\([^)]+\))?|pause(?:\s+video)?(?:\s+\([^)]+\))?|your location|current location|tab|tabs)$/i.test(label.trim());
    const searchHost = /(^|\.)(google\.[a-z.]+|youtube\.com|bing\.com|duckduckgo\.com)$/.test(location.hostname);
    const form = el.closest("form");
    let action = null;
    try { action = form ? new URL(form.getAttribute("action") || location.href, document.baseURI || location.href) : null; } catch (_) {}
    const editable = el.isContentEditable || el.getAttribute("role") === "textbox";
    const typeAllowed = !risky && !sensitive && !el.disabled && !el.readOnly &&
      ((tag === "input" && ["text", "search"].includes(type)) || tag === "textarea" || editable);
    const sensitiveTypeAllowed = sensitive && !el.disabled && !el.readOnly &&
      tag === "input" && ["email", "tel", "text"].includes(type) &&
      /email|e-mail|phone|mobile|telephone|address|first.?name|last.?name|full.?name/i.test(label + " " + name) &&
      !/password|otp|secret|token|card|cvv|bank|account|ssn|payment/i.test(label + " " + name);
    const searchAllowed = typeAllowed && tag === "input" && searchHost &&
      ["q", "query", "search_query"].includes(name.toLowerCase()) && form &&
      (form.method || "get").toLowerCase() === "get" && action && action.origin === location.origin;
    const targetBlank = tag === "a" && (el.target === "_blank" || el.hasAttribute("download"));
    const role = (el.getAttribute("role") || "").toLowerCase();
    const isButton = tag === "button" ||
      ["button", "menuitem", "tab", "option", "combobox"].includes(role) ||
      (tag === "input" && ["button", "submit"].includes(type));
    const submitControl = (tag === "button" && type === "submit") ||
      (tag === "input" && type === "submit");
    const clickAllowed = !submitControl && !sensitiveHref && !targetBlank && !el.disabled &&
      ((tag === "a" && /^https?:/i.test(href)) || isButton);
    const selectAllowed = tag === "select" && !sensitive && !el.disabled;
    const formMethod = form ? (form.method || "get").toLowerCase() : "";
    const submitDetails = submitControl ? getFormSubmissionDetails(el, form) : null;
    const submitAllowed = !!submitDetails?.allowed;
    const toggleAllowed = (
      (tag === "input" && ["checkbox", "radio"].includes(type)) ||
      ["checkbox", "radio", "switch"].includes(role)
    ) && !sensitive && !el.disabled;
    const requiresApproval = !!(risky || (isButton && !safeButton) || submitControl || (tag === "a" && targetBlank));
    const options = selectAllowed ? Array.from(el.options).slice(0, 80).map(option => ({
      label: redactText(option.label || option.textContent || "").replace(/\s+/g, " ").trim().slice(0, 120),
      value: redactText(String(option.value)).slice(0, 120),
      selected: !!option.selected,
      disabled: !!option.disabled
    })) : [];
    return {id, tag, type, role: (el.getAttribute("role") || "").slice(0, 40),
      label: redactText(label).slice(0, 160), name: name.slice(0, 80), href: href.slice(0, 500),
      click_allowed: !!clickAllowed, requires_approval: requiresApproval,
      type_allowed: !!typeAllowed, sensitive_type_allowed: !!sensitiveTypeAllowed,
      search_allowed: !!searchAllowed,
      select_allowed: !!selectAllowed, submit_allowed: !!submitAllowed,
      form_action: submitAllowed ? sanitizeUrl(submitDetails.action.href) : "",
      form_method: submitAllowed ? submitDetails.method : "",
      toggle_allowed: !!toggleAllowed,
      checked: toggleAllowed ? (typeof el.checked === "boolean" ? !!el.checked : el.getAttribute("aria-checked") === "true") : false,
      editable, options, disabled: !!el.disabled};
  });
  const headings = Array.from(document.querySelectorAll("h1,h2,h3,h4,h5,h6"))
    .filter(visible).slice(0, 30).map(el => ({
      level: Number(el.tagName.slice(1)),
      text: redactText(el.innerText || el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 240)
    })).filter(item => item.text);
  const tables = Array.from(document.querySelectorAll("table")).filter(visible).slice(0, 8).map(table => ({
    caption: redactText(table.caption?.innerText || "").replace(/\s+/g, " ").trim().slice(0, 160),
    rows: Array.from(table.rows).slice(0, 12).map(row =>
      Array.from(row.cells).slice(0, 12).map(cell =>
        redactText(cell.innerText || cell.textContent || "").replace(/\s+/g, " ").trim().slice(0, 180)
      )
    )
  }));
  const forms = Array.from(document.forms).filter(visible).slice(0, 20).map(form => ({
    label: redactText(form.getAttribute("aria-label") || form.getAttribute("name") || form.innerText || "")
      .replace(/\s+/g, " ").trim().slice(0, 180),
    method: (form.method || "get").toLowerCase(),
    fields: Array.from(form.querySelectorAll("input,textarea,select"))
      .filter(visible).slice(0, 30).map(field => ({
        name: redactText(field.getAttribute("name") || "").slice(0, 80),
        type: (field.getAttribute("type") || field.tagName).toLowerCase(),
        label: redactText(field.getAttribute("aria-label") ||
          (field.labels ? Array.from(field.labels).map(label => label.innerText || label.textContent || "").join(" ") : "") ||
          field.getAttribute("placeholder") || field.getAttribute("name") || "").replace(/\s+/g, " ").trim().slice(0, 120),
        sensitive: /password|passcode|otp|secret|token|email|phone|mobile|address|username|user.?name|card|cvv|ssn|bank|account|payment/i
          .test((field.getAttribute("name") || "") + " " + (field.getAttribute("type") || "") + " " +
            (field.getAttribute("aria-label") || field.getAttribute("placeholder") || ""))
      }))
  }));
  return {
    url: safePageUrl(), title: sanitizeTitle(document.title, location.href),
    text: redactText(document.body?.innerText || "").slice(0, 12000),
    headings, tables, forms, elements
  };
}

function actOnPage(action, params) {
  const el = document.querySelector('[data-vice-element-id="' + CSS.escape(String(params.elementId || "")) + '"]');
  if (!el) throw new Error("The selected page element is no longer present. Inspect again.");
  const tag = el.tagName.toLowerCase();
  const type = (el.getAttribute("type") || "").toLowerCase();
  const name = el.getAttribute("name") || "";
  const text = ["input", "textarea", "select"].includes(tag) ? "" :
    (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
  const associated = el.labels ? Array.from(el.labels).map(item => item.innerText || item.textContent || "").join(" ") : "";
  const valueLabel = tag === "input" && ["button", "submit"].includes(type) ? el.value : "";
  const label = (el.getAttribute("aria-label") || associated || text || valueLabel ||
    el.getAttribute("placeholder") || el.getAttribute("title") ||
    name || "").replace(/\s+/g, " ").trim().slice(0, 160);
  const rawHref = tag === "a" ? (el.href || "") : "";
  let sensitiveHref = false;
  try {
    const linkUrl = new URL(rawHref);
    sensitiveHref = [...linkUrl.searchParams.entries()].some(([key, value]) =>
      /token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account/i.test(key) ||
      containsSensitiveQueryValue(value));
  } catch (_) {}
  const href = sensitiveHref ? "" : rawHref;
  const risky = /password|passcode|otp|secret|token|payment|checkout|purchase|buy now|delete|remove|unsubscribe|sign in|log in|register|account|transfer|withdraw|bank|card|cvv|confirm|submit|save|update|edit|change|proceed|continue|accept|agree|authorize|enable|upload|download|subscribe|send message|post|publish|follow|unfollow|like|share|comment|invite|block|report|connect|disconnect|revoke|subscription|membership|plan|renewal/i.test(label + " " + name);
  const sensitive = /password|pass|secret|token|auth|otp|code|email|e-mail|phone|mobile|card|cvv|cvc|ssn|bank|account|address|payment|user.?name/i.test(label + " " + name);
  const safeButton = /^(menu|search|show more|show less|expand|collapse|next|previous|prev|filter|sort|refresh|open menu|close menu|view details|play(?:\s+video)?(?:\s+\([^)]+\))?|pause(?:\s+video)?(?:\s+\([^)]+\))?|your location|current location|tab|tabs)$/i.test(label.trim());
  const searchHost = /(^|\.)(google\.[a-z.]+|youtube\.com|bing\.com|duckduckgo\.com)$/.test(location.hostname);
  const form = el.closest("form");
  let formAction = null;
  try { formAction = form ? new URL(form.getAttribute("action") || location.href, document.baseURI || location.href) : null; } catch (_) {}
  const role = (el.getAttribute("role") || "").toLowerCase();
  const editable = el.isContentEditable || role === "textbox";
  const typeAllowed = !risky && !sensitive && !el.disabled && !el.readOnly &&
    ((tag === "input" && ["text", "search"].includes(type)) || tag === "textarea" || editable);
  const sensitiveTypeAllowed = sensitive && !el.disabled && !el.readOnly &&
    tag === "input" && ["email", "tel", "text"].includes(type) &&
    /email|e-mail|phone|mobile|telephone|address|first.?name|last.?name|full.?name/i.test(label + " " + name) &&
    !/password|otp|secret|token|card|cvv|bank|account|ssn|payment/i.test(label + " " + name);
  const searchAllowed = typeAllowed && tag === "input" && searchHost &&
    ["q", "query", "search_query"].includes(name.toLowerCase()) && form &&
    (form.method || "get").toLowerCase() === "get" && formAction && formAction.origin === location.origin;
  const targetBlank = tag === "a" && (el.target === "_blank" || el.hasAttribute("download"));
  const isButton = tag === "button" ||
    ["button", "menuitem", "tab", "option", "combobox"].includes(role) ||
    (tag === "input" && ["button", "submit"].includes(type));
  const submitControl = (tag === "button" && type === "submit") ||
    (tag === "input" && type === "submit");
  const clickAllowed = !submitControl && !sensitiveHref && !targetBlank && !el.disabled &&
    ((tag === "a" && /^https?:/i.test(href)) || isButton);
  if (label !== params.expectedLabel) throw new Error("The live element no longer matches the inspected label.");
  if (action === "submit") {
    const fresh = inspectPage().elements.find(item => item.id === params.elementId);
    const submitDetails = getFormSubmissionDetails(el, form);
    if (!fresh?.submit_allowed || !submitDetails.allowed)
      throw new Error("This form is not eligible for explicit approved submission.");
    form.requestSubmit(el);
    return {submission_attempted: true, form_method: submitDetails.method,
      form_action: sanitizeUrl(submitDetails.action.href)};
  }
  if (action === "click") {
    if (submitControl) throw new Error("Form submit controls must use the separately approved submit action.");
    if (!clickAllowed || href !== params.expectedHref)
      throw new Error("The live element is not eligible for safe clicking.");
    el.click();
    return {clicked: true, href};
  }
  if (action === "type" || action === "type_sensitive" || action === "search") {
    const allowed = action === "search" ? searchAllowed :
      action === "type_sensitive" ? sensitiveTypeAllowed : typeAllowed;
    if (!allowed) throw new Error("The field is sensitive or no longer matches inspection.");
    el.focus();
    if (el.isContentEditable || el.getAttribute("role") === "textbox") {
      el.textContent = String(params.text || "");
    } else {
      const prototype = tag === "textarea" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setter = Object.getOwnPropertyDescriptor(prototype, "value")?.set;
      if (setter) setter.call(el, String(params.text || ""));
      else el.value = String(params.text || "");
    }
    el.dispatchEvent(new InputEvent("input", {bubbles: true, inputType: "insertText",
      data: String(params.text || "")}));
    el.dispatchEvent(new Event("change", {bubbles: true}));
    if (action === "search") {
      if (!form || formAction.origin !== location.origin || (form.method || "get").toLowerCase() !== "get")
        throw new Error("Only same-origin GET search forms may be submitted.");
      form.requestSubmit();
    }
    return {entered: true, sensitive_field: action === "type_sensitive",
      submitted: action === "search"};
  }
  if (action === "select") {
    const fresh = inspectPage().elements.find(item => item.id === params.elementId);
    if (!fresh?.select_allowed || tag !== "select" || !el.options)
      throw new Error("This dropdown is no longer eligible for selection.");
    const option = Array.from(el.options).find(item =>
      !item.disabled && (String(item.value) === String(params.value) ||
        (item.label || item.textContent || "").trim() === String(params.value)));
    if (!option) throw new Error("The requested dropdown option is not available.");
    const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set;
    if (setter) setter.call(el, option.value);
    else el.value = option.value;
    el.dispatchEvent(new Event("input", {bubbles: true}));
    el.dispatchEvent(new Event("change", {bubbles: true}));
    return {selected: true, selected_label: redactText(option.label || option.textContent || "").trim(),
      selected_value: redactText(String(option.value))};
  }
  if (action === "toggle") {
    const fresh = inspectPage().elements.find(item => item.id === params.elementId);
    const role = (el.getAttribute("role") || "").toLowerCase();
    if (!fresh?.toggle_allowed || !(["checkbox", "radio"].includes(type) ||
        ["checkbox", "radio", "switch"].includes(role)))
      throw new Error("This checkbox, radio or switch is no longer eligible.");
    const desired = !!params.checked;
    if ((type === "radio" || role === "radio") && !desired)
      throw new Error("A radio button cannot be unchecked independently.");
    const current = typeof el.checked === "boolean" ? !!el.checked : el.getAttribute("aria-checked") === "true";
    if (current !== desired) el.click();
    const checked = typeof el.checked === "boolean" ? !!el.checked : el.getAttribute("aria-checked") === "true";
    return {checked, toggled: checked === desired};
  }
  throw new Error("Unsupported page interaction.");
}

function scrollPage(direction, amount) {
  const distance = Math.max(100, Math.min(1200, Number(amount) || 600));
  if (direction === "top") window.scrollTo({top: 0, behavior: "instant"});
  else if (direction === "bottom") window.scrollTo({top: document.documentElement.scrollHeight, behavior: "instant"});
  else if (direction === "up") window.scrollBy({top: -distance, behavior: "instant"});
  else if (direction === "down") window.scrollBy({top: distance, behavior: "instant"});
  else throw new Error("Unsupported scroll direction.");
  return {scroll_y: window.scrollY, scroll_height: document.documentElement.scrollHeight};
}

function pressPageKey(key) {
  const allowed = new Set(["Tab", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"]);
  if (!allowed.has(key)) throw new Error("That keyboard key may submit or change data and is not available for automatic use.");
  const active = document.activeElement || document.body;
  const role = (active.getAttribute?.("role") || "").toLowerCase();
  const tag = (active.tagName || "").toLowerCase();
  const label = (active.getAttribute?.("aria-label") || active.name || active.tagName || "").slice(0, 100);
  if (key === "Tab") {
    const focusables = Array.from(document.querySelectorAll(
      'a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),textarea:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"]),[contenteditable="true"]'
    )).filter(el => el.tabIndex >= 0 && !!el.getClientRects().length);
    const index = focusables.indexOf(active);
    const next = focusables[index + 1] || focusables[0];
    if (!next) return {key_pressed: key, active_element: label, interaction_verified: false};
    next.focus();
    return {key_pressed: key, active_element: (next.getAttribute("aria-label") || next.name || next.tagName || "").slice(0, 100),
      focus_changed: document.activeElement === next, interaction_verified: document.activeElement === next};
  }
  if (key === "Escape") {
    active.dispatchEvent(new KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}));
    active.dispatchEvent(new KeyboardEvent("keyup", {key, bubbles: true, cancelable: true}));
    if (document.activeElement === active && typeof active.blur === "function") active.blur();
    const changed = document.activeElement !== active;
    return {key_pressed: key, active_element: label, focus_changed: changed, interaction_verified: changed};
  }
  if (tag === "select" && ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"].includes(key)) {
    const options = Array.from(active.options).map((option, index) => ({option, index}))
      .filter(item => !item.option.disabled);
    if (!options.length) return {key_pressed: key, active_element: label, interaction_verified: false};
    const current = options.findIndex(item => item.index === active.selectedIndex);
    let next = current < 0 ? 0 : current;
    if (key === "ArrowDown" || key === "ArrowRight") next = Math.min(options.length - 1, next + 1);
    else if (key === "ArrowUp" || key === "ArrowLeft") next = Math.max(0, next - 1);
    else if (key === "Home") next = 0;
    else if (key === "End") next = options.length - 1;
    const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set;
    if (setter) setter.call(active, options[next].option.value);
    else active.value = options[next].option.value;
    active.dispatchEvent(new Event("input", {bubbles: true}));
    active.dispatchEvent(new Event("change", {bubbles: true}));
    return {key_pressed: key, active_element: label, selected_index: options[next].index,
      interaction_verified: true};
  }
  if (tag === "input" && (active.type || "").toLowerCase() === "range" &&
      ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"].includes(key)) {
    const min = active.min !== "" && Number.isFinite(Number(active.min)) ? Number(active.min) : 0;
    const max = active.max !== "" && Number.isFinite(Number(active.max)) ? Number(active.max) : 100;
    const step = active.step === "any" ? 1 : Math.max(0.000001, Number(active.step) || 1);
    const current = Number(active.value);
    let value = Number.isFinite(current) ? current : min;
    if (key === "ArrowRight" || key === "ArrowUp") value += step;
    else if (key === "ArrowLeft" || key === "ArrowDown") value -= step;
    else if (key === "Home") value = min;
    else if (key === "End") value = max;
    value = Math.max(min, Math.min(max, value));
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
    if (setter) setter.call(active, String(value));
    else active.value = String(value);
    active.dispatchEvent(new Event("input", {bubbles: true}));
    active.dispatchEvent(new Event("change", {bubbles: true}));
    return {key_pressed: key, active_element: label, value, interaction_verified: true};
  }
  const before = active.getAttribute?.("aria-activedescendant") || "";
  active.dispatchEvent(new KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}));
  active.dispatchEvent(new KeyboardEvent("keyup", {key, bubbles: true, cancelable: true}));
  const after = active.getAttribute?.("aria-activedescendant") || "";
  return {key_pressed: key, active_element: label,
    interaction_verified: !!after && after !== before};
}

async function waitForTab(tabId, timeout = 15000) {
  const existing = await chrome.tabs.get(tabId);
  if (existing.status === "complete") return existing;
  return await new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      chrome.tabs.onUpdated.removeListener(listener);
      reject(new Error("Timed out waiting for the browser tab to finish loading."));
    }, timeout);
    const listener = (updatedId, info, tab) => {
      if (updatedId === tabId && info.status === "complete") {
        clearTimeout(timer);
        chrome.tabs.onUpdated.removeListener(listener);
        resolve(tab);
      }
    };
    chrome.tabs.onUpdated.addListener(listener);
  });
}

function navigationWaiter(tabId, previousUrl, timeout = 12000) {
  let sawLoading = false;
  let settled = false;
  let listener;
  let timer;
  let resolvePromise;
  const promise = new Promise(resolve => { resolvePromise = resolve; });
  const finish = async observed => {
    if (settled) return;
    settled = true;
    clearTimeout(timer);
    if (listener) chrome.tabs.onUpdated.removeListener(listener);
    let tab = null;
    try { tab = await chrome.tabs.get(tabId); } catch (_) {}
    resolvePromise({tab, observed, changed: !!tab && tab.url !== previousUrl});
  };
  listener = (updatedId, info) => {
    if (updatedId !== tabId) return;
    if (info.status === "loading") sawLoading = true;
    if (info.status === "complete" && sawLoading) finish(true);
  };
  chrome.tabs.onUpdated.addListener(listener);
  timer = setTimeout(() => finish(false), timeout);
  return {promise, cancel: () => {
    if (settled) return;
    settled = true;
    clearTimeout(timer);
    chrome.tabs.onUpdated.removeListener(listener);
  }};
}

async function runCommand(command) {
  const p = command.params || {};
  switch (command.operation) {
    case "tabs.list": {
      const tabs = await chrome.tabs.query({});
      const [focusedTab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
      return {tabs: tabs.map(t => ({
        id: t.id,
        title: sanitizeTitle(t.title, t.url || ""),
        url: sanitizeUrl(t.url || ""),
        active: !!t.active,
        focused: !!focusedTab && t.id === focusedTab.id,
        windowId: t.windowId,
        status: t.status
      }))};
    }
    case "tabs.create": {
      const tab = await chrome.tabs.create({url: p.url || "about:blank", active: p.active !== false});
      const loaded = p.url ? await waitForTab(tab.id) : tab;
      return {tabId: tab.id, url: sanitizeUrl(loaded.url || p.url || "about:blank"),
        title: sanitizeTitle(loaded.title, loaded.url || p.url || "about:blank")};
    }
    case "tabs.activate": {
      const tab = await chrome.tabs.get(Number(p.tabId));
      await chrome.tabs.update(tab.id, {active: true});
      await chrome.windows.update(tab.windowId, {focused: true});
      return {tabId: tab.id, url: sanitizeUrl(tab.url || ""), title: sanitizeTitle(tab.title, tab.url || ""), activated: true, focused: true};
    }
    case "tabs.close":
      await chrome.tabs.remove(Number(p.tabId));
      return {tabId: Number(p.tabId), closed: true};
    case "tabs.navigate": {
      const url = String(p.url || "");
      if (!/^https?:\/\//i.test(url)) throw new Error("Only HTTP and HTTPS navigation is supported.");
      const tabId = Number(p.tabId);
      await chrome.tabs.update(tabId, {url});
      const tab = await waitForTab(tabId);
      return {tabId, url: sanitizeUrl(tab.url || ""), title: sanitizeTitle(tab.title, tab.url || ""), status: "complete"};
    }
    case "page.inspect": {
      const tabId = Number(p.tabId);
      const [frameResult] = await chrome.scripting.executeScript({
        target: {tabId}, func: inspectPage
      });
      const snapshot = frameResult?.result;
      if (!snapshot || typeof snapshot !== "object" || Array.isArray(snapshot)) {
        throw new Error("The active tab did not return a valid page-inspection snapshot. Reload the page and inspect again.");
      }
      return snapshot;
    }
    case "page.click":
    case "page.type":
    case "page.type_sensitive":
    case "page.search": {
      const tabId = Number(p.tabId);
      const action = command.operation.split(".")[1];
      const beforeTab = await chrome.tabs.get(tabId);
      const waiter = navigationWaiter(tabId, beforeTab.url || "",
        action === "search" ? 15000 : 7000);
      let result;
      try {
        [result] = await chrome.scripting.executeScript({
          target: {tabId}, func: actOnPage, args: [action, p]
        });
      } catch (error) {
        waiter.cancel();
        throw error;
      }
      let navigation = null;
      if (action === "search" || (action === "click" && result.result?.href)) {
        navigation = await waiter.promise;
      } else {
        waiter.cancel();
      }
      const currentTab = await chrome.tabs.get(tabId);
      let media = {};
      if (action === "click" && !result.result?.href) {
        try {
          const [mediaResult] = await chrome.scripting.executeScript({
            target: {tabId},
            func: () => {
              const players = Array.from(document.querySelectorAll("video,audio"));
              return {media_count: players.length,
                media_playing: players.some(item => !item.paused && !item.ended && item.readyState >= 2)};
            }
          });
          media = mediaResult?.result || {};
        } catch (_) {}
      }
      return {tabId, url: sanitizeUrl(currentTab.url || ""), title: sanitizeTitle(currentTab.title, currentTab.url || ""),
        navigation_observed: !!(navigation?.observed || navigation?.changed),
        ...media, ...(result.result || {})};
    }
    case "page.select":
    case "page.toggle": {
      const tabId = Number(p.tabId);
      const action = command.operation.split(".")[1];
      const [result] = await chrome.scripting.executeScript({
        target: {tabId}, func: actOnPage, args: [action, p]
      });
      return {tabId, ...(result.result || {})};
    }
    case "page.scroll": {
      const tabId = Number(p.tabId);
      const [result] = await chrome.scripting.executeScript({
        target: {tabId}, func: scrollPage, args: [p.direction, p.amount]
      });
      return {tabId, ...(result.result || {})};
    }
    case "page.keypress": {
      const tabId = Number(p.tabId);
      const [result] = await chrome.scripting.executeScript({
        target: {tabId}, func: pressPageKey, args: [p.key]
      });
      return {tabId, ...(result.result || {})};
    }
    case "page.wait": {
      const milliseconds = Math.max(250, Math.min(10000, Number(p.milliseconds) || 1000));
      await new Promise(resolve => setTimeout(resolve, milliseconds));
      const tab = await chrome.tabs.get(Number(p.tabId));
      return {waited_ms: milliseconds, url: sanitizeUrl(tab.url || ""), title: sanitizeTitle(tab.title, tab.url || ""),
        wait_verified: true};
    }
    case "page.submit": {
      const tabId = Number(p.tabId);
      const beforeTab = await chrome.tabs.get(tabId);
      const waiter = navigationWaiter(tabId, beforeTab.url || "", 15000);
      let result;
      try {
        [result] = await chrome.scripting.executeScript({
          target: {tabId}, func: actOnPage, args: ["submit", p]
        });
      } catch (error) {
        waiter.cancel();
        throw error;
      }
      const navigation = await waiter.promise;
      const currentTab = navigation.tab || await chrome.tabs.get(tabId);
      return {
        tabId, url: sanitizeUrl(currentTab.url || ""),
        title: sanitizeTitle(currentTab.title, currentTab.url || ""),
        navigation_observed: !!(navigation.observed || navigation.changed),
        ...(result.result || {})
      };
    }
    case "page.geolocate": {
      const tabId = Number(p.tabId);
      const [result] = await chrome.scripting.executeScript({
        target: {tabId},
        func: () => new Promise(resolve => {
          if (!navigator.geolocation) {
            resolve({error: "This page does not support browser geolocation."});
            return;
          }
          navigator.geolocation.getCurrentPosition(
            position => resolve({
              latitude: position.coords.latitude,
              longitude: position.coords.longitude,
              accuracy_meters: position.coords.accuracy,
              location_verified: true
            }),
            error => resolve({error:
              error.code === 1 ? "Location permission was denied. Allow location for this website in Chrome or Edge and try again." :
              error.code === 2 ? "The browser could not determine your location." :
              "The browser location request timed out."}),
            {enableHighAccuracy: true, timeout: 15000, maximumAge: 0}
          );
        })
      });
      return result.result || {error: "The browser did not return location data."};
    }
    case "page.history": {
      const tabId = Number(p.tabId);
      const beforeTab = await chrome.tabs.get(tabId);
      const waiter = navigationWaiter(tabId, beforeTab.url || "", 10000);
      try {
        await chrome.scripting.executeScript({
          target: {tabId},
          func: direction => {
            if (direction === "back") history.back();
            else if (direction === "forward") history.forward();
            else if (direction === "reload") location.reload();
          },
          args: [p.direction]
        });
      } catch (error) {
        waiter.cancel();
        throw error;
      }
      const navigation = await waiter.promise;
      const tab = navigation.tab || await chrome.tabs.get(tabId);
      return {tabId, url: sanitizeUrl(tab.url || ""), title: sanitizeTitle(tab.title, tab.url || ""),
        destination_verified: !!(navigation.changed || navigation.observed)};
    }
    default:
      throw new Error("Unsupported VICE browser command.");
  }
}

async function poll() {
  if (polling) return;
  polling = true;
  try {
    while (true) {
      const cfg = await settings();
      if (!cfg.enabled || !cfg.token) break;
      await bridgeFetch("/v1/heartbeat", {method: "POST", body: "{}"});
      const command = await bridgeFetch("/v1/next");
      if (!command) continue;
      const claim = await bridgeFetch("/v1/claim", {
        method: "POST", body: JSON.stringify({id: command.id})
      });
      if (!claim?.claimed) continue;
      let result;
      try { result = await runCommand(command); }
      catch (error) { result = {error: String(error?.message || error).slice(0, 500)}; }
      await bridgeFetch("/v1/result", {method: "POST", body: JSON.stringify({id: command.id, result})});
    }
  } catch (error) {
    console.warn("VICE browser bridge:", error);
  } finally {
    polling = false;
  }
}

chrome.alarms.create("vice-reconnect", {periodInMinutes: 0.5});
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === "vice-reconnect") poll();
});
chrome.runtime.onStartup.addListener(() => poll());
chrome.runtime.onInstalled.addListener(() => poll());
chrome.storage.onChanged.addListener(() => poll());
poll();
