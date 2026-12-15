"""Isolated, approval-driven browser automation for VICE.

Playwright is an optional dependency. The adapter never attaches to the user's
personal browser profile. By default it uses an in-memory browser context.
Persistent cookies/storage are used only after an explicit opt-in and only in
VICE's own profile directory.
"""
from pathlib import Path
from urllib.parse import urlparse
import os
import json
import threading
import re
import time

from .browser import validate_public_url
from .pinned_proxy import PinnedHTTPProxy

MAX_NAVIGATIONS = 20
MAX_REDIRECTS = 5
MAX_ELEMENTS = 80
MAX_TYPED_CHARS = 500
NAVIGATION_TIMEOUT_MS = 15000
ACTION_TIMEOUT_MS = 8000

class BrowserAutomationError(RuntimeError):
    pass


class BrowserAutomation:
    """One serialized worker-thread-owned Playwright browser session."""

    def __init__(self, *, cancellation_event=None):
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._browser_engine = None
        self._persistent = False
        self._profile_path = self._default_profile_path()
        self._settings_path = self._profile_path.parent / "browser_settings.json"
        self._persistent = self._load_persistence_preference()
        self._allowed_domains = set()
        self._inventory = {}
        self._navigation_count = 0
        self._cancel = threading.Event()
        self._shared_cancel_event = cancellation_event
        self._owner_thread = None
        self._current_url = ""
        self._typed_data_entered = False
        self._approved_navigation = False
        self._network_proxy = None
        self._gfg_mode = False
        self._gfg_manual_auth_enabled = False
        self._gfg_join_approval = None
        self._gfg_permission_prompts_denied = False
        self._popup_policy = "close"
        self._unexpected_popups = []

    def _load_persistence_preference(self):
        try:
            data = json.loads(self._settings_path.read_text(encoding="utf-8"))
            return data.get("persistent_profile") is True
        except (OSError, ValueError, AttributeError):
            return False

    def _save_persistence_preference(self, enabled):
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self._settings_path.with_suffix(".tmp")
        temp.write_text(
            json.dumps({"persistent_profile": bool(enabled)}, indent=2),
            encoding="utf-8"
        )
        temp.replace(self._settings_path)

    @staticmethod
    def _default_profile_path():
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "ViceAI" / "browser-profile"
        return Path.home() / ".vice-ai" / "browser-profile"

    def _assert_owner(self):
        current = threading.get_ident()
        if self._owner_thread is None:
            self._owner_thread = current
        elif self._owner_thread != current:
            raise BrowserAutomationError("Browser session was called from an unexpected thread.")

    def set_cancellation_event(self, event):
        """Bind the event for the current shared VICE cancellation generation."""
        self._shared_cancel_event = event

    def _check_cancelled(self):
        if self._cancel.is_set() or (
            self._shared_cancel_event is not None and self._shared_cancel_event.is_set()
        ):
            raise BrowserAutomationError("Browser action cancelled by VICE Emergency Stop.")

    def cancel(self):
        # Thread-safe: the emergency-stop button can call this from the UI thread.
        self._cancel.set()

    def resume(self):
        self._cancel.clear()

    def _load_playwright(self):
        self._assert_owner()
        if self._playwright is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise BrowserAutomationError(
                "Browser automation is not installed. Run install_browser.bat, "
                "then restart VICE."
            ) from exc
        self._playwright = sync_playwright().start()

    def _guard_route(self, route):
        try:
            self._check_cancelled()
            request = route.request
            redirect_count = 0
            previous = request.redirected_from
            while previous is not None and redirect_count <= MAX_REDIRECTS:
                redirect_count += 1
                previous = previous.redirected_from
            if redirect_count > MAX_REDIRECTS:
                route.abort()
                return
            parsed = urlparse(request.url)
            if parsed.scheme.lower() not in {"http", "https"}:
                route.abort()
                return
            safe_url = validate_public_url(request.url)
            host = (urlparse(safe_url).hostname or "").lower().rstrip(".")
            resource_type = request.resource_type
            is_main_frame = False
            try:
                is_main_frame = request.is_navigation_request() and request.frame.parent_frame is None
            except Exception:
                is_main_frame = request.is_navigation_request()

            method = request.method.upper()
            if method not in {"GET", "HEAD", "OPTIONS"}:
                auth_approved = self._consume_gfg_auth_approval(
                    request, host, is_main_frame, method
                )
                join_approved = (
                    False if auth_approved else
                    self._consume_gfg_join_approval(request, host, method)
                )
                if not auth_approved and not join_approved:
                    route.abort()
                    return
            if is_main_frame:
                if host not in self._allowed_domains and not (self._gfg_mode and self._is_gfg_host(host)):
                    route.abort()
                    return
                current = self._page.url if self._page else ""
                current_host = (urlparse(current).hostname or "").lower().rstrip(".")
                if self._typed_data_entered and not self._approved_navigation:
                    route.abort()
                    return
                if self._typed_data_entered and current_host and host != current_host:
                    route.abort()
                    return
                if current.startswith("https://") and safe_url.startswith("http://"):
                    route.abort()
                    return
            else:
                current_host = (urlparse(self._page.url).hostname or "").lower().rstrip(".") if self._page else ""
                if resource_type == "websocket" or (self._typed_data_entered and host != current_host):
                    route.abort()
                    return
            route.continue_()
        except Exception:
            try:
                route.abort()
            except Exception:
                pass

    def _browser_launch_args(self):
        # These two flags protect the pinned loopback proxy for every browser
        # session. GFG adds a third flag to deny all permission prompts.
        args = [
            "--disable-quic",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
        ]
        if self._gfg_mode:
            args.append("--deny-permission-prompts")
        return args

    def _ensure_browser(self):
        self._assert_owner()
        self._check_cancelled()
        if self._context is not None and self._page is not None and not self._page.is_closed():
            return
        if self._context is not None:
            allowed_domains = set(self._allowed_domains)
            navigation_count = self._navigation_count
            gfg_mode = self._gfg_mode
            popup_policy = self._popup_policy
            self.close()
            self._allowed_domains = allowed_domains
            self._navigation_count = navigation_count
            self._gfg_mode = gfg_mode
            self._popup_policy = popup_policy if gfg_mode else "close"
        self._load_playwright()
        chromium = self._playwright.chromium
        self._network_proxy = PinnedHTTPProxy()
        proxy = {"server": self._network_proxy.start(), "bypass": ""}
        browser_args = self._browser_launch_args()
        try:
            if self._persistent:
                self._profile_path.mkdir(parents=True, exist_ok=True)
                # GFG uses the user's installed Google Chrome binary, but
                # always with VICE's own profile and the same pinned proxy,
                # route guard, permission denial and media-capture protections.
                # Never attach to an already-running personal Chrome process.
                launch_options = {}
                if self._gfg_mode:
                    launch_options["channel"] = "chrome"
                launch_settings = {
                    "headless": False,
                    "accept_downloads": False,
                    "ignore_https_errors": False,
                    "service_workers": "block",
                    "viewport": {"width": 1280, "height": 850},
                    "proxy": proxy,
                    "args": browser_args,
                }
                if launch_options:
                    try:
                        self._context = chromium.launch_persistent_context(
                            str(self._profile_path), **launch_settings, **launch_options
                        )
                        self._browser_engine = "chrome"
                    except Exception as chrome_error:
                        detail = str(chrome_error).casefold()
                        chrome_missing = any(marker in detail for marker in (
                            "chromium distribution 'chrome' is not found",
                            'executable doesn\'t exist',
                            "chrome is not installed",
                            "could not find chrome",
                        ))
                        if not chrome_missing:
                            raise
                        # Keep the pre-existing Playwright Chromium path as a
                        # compatibility fallback when Google Chrome is absent.
                        self._context = chromium.launch_persistent_context(
                            str(self._profile_path), **launch_settings
                        )
                        self._browser_engine = "chromium-fallback"
                else:
                    self._context = chromium.launch_persistent_context(
                        str(self._profile_path), **launch_settings
                    )
                    self._browser_engine = "chromium"
                self._browser = None
            else:
                self._browser = chromium.launch(
                    headless=False, proxy=proxy, args=browser_args
                )
                self._browser_engine = "chromium"
                self._context = self._browser.new_context(
                    accept_downloads=False,
                    ignore_https_errors=False,
                    service_workers="block",
                    viewport={"width": 1280, "height": 850},
                )
        except Exception as exc:
            if self._browser is not None:
                try:
                    self._browser.close()
                except Exception:
                    pass
                self._browser = None
            if self._network_proxy is not None:
                self._network_proxy.stop()
                self._network_proxy = None
            detail = str(exc).casefold()
            if self._persistent and any(
                marker in detail for marker in (
                    "user data directory is already in use",
                    "profile is in use",
                    "processsingleton",
                    "singletonlock",
                )
            ):
                raise BrowserAutomationError(
                    "The VICE-only GFG browser profile is already open in another process. "
                    "Close the VICE-managed browser with /gfg close, then retry."
                ) from exc
            raise
        self._gfg_permission_prompts_denied = bool(self._gfg_mode)
        self._context.route("**/*", self._guard_route)
        self._context.add_init_script("""
            (() => {
              document.addEventListener('submit', event => {
                const form = event.target;
                const action = form && form.getAttribute ? new URL(form.getAttribute('action') || location.href, location.href) : null;
                const safeSearch = form && form.getAttribute('data-vice-safe-search') === 'true' &&
                  (form.method || 'get').toLowerCase() === 'get' && action && action.origin === location.origin &&
                  ['google.com','www.google.com','bing.com','www.bing.com','duckduckgo.com','www.duckduckgo.com'].includes(location.hostname.toLowerCase());
                const manualGfgAuth = form && event.isTrusted && window.__VICE_GFG_MANUAL_AUTH === true &&
                  (form.method || 'get').toLowerCase() === 'post' && action && action.origin === location.origin &&
                  /(^|\\.)geeksforgeeks\\.org$/i.test(location.hostname) &&
                  !!form.querySelector('input[type="password"]');
                if (safeSearch || manualGfgAuth) {
                  if (manualGfgAuth) window.__VICE_GFG_TRUSTED_SUBMIT = {action: action.href, at: Date.now()};
                  return;
                }
                event.preventDefault();
                event.stopImmediatePropagation();
              }, true);
              document.addEventListener('click', event => {
                const submit = event.target && event.target.closest
                  ? event.target.closest('button[type=submit],input[type=submit],input[type=image]')
                  : null;
                const form = submit && submit.closest('form');
                let action = null;
                try { action = form ? new URL(form.getAttribute('action') || location.href, location.href) : null; } catch (_) {}
                const submitLabel = submit
                  ? (submit.getAttribute('aria-label') || submit.innerText || submit.value || '')
                      .replace(/\\s+/g, ' ').trim()
                  : '';
                const allowedManualGfgLogin = submit && event.isTrusted &&
                  window.__VICE_GFG_MANUAL_AUTH === true && form &&
                  (form.method || 'get').toLowerCase() === 'post' && action &&
                  action.origin === location.origin &&
                  /(^|\\.)geeksforgeeks\\.org$/i.test(location.hostname) &&
                  !!form.querySelector('input[type="password"]');
                const allowedGfgJoin = submit && event.isTrusted &&
                  window.__VICE_GFG_JOIN_APPROVAL === true &&
                  /^(join|join now|join class|join live class|join session|enter class|enter classroom|start class)$/i.test(submitLabel) &&
                  /(^|\\.)geeksforgeeks\\.org$/i.test(location.hostname);
                if (allowedGfgJoin) window.__VICE_GFG_JOIN_APPROVAL = false;
                if (submit && !allowedManualGfgLogin && !allowedGfgJoin) {
                  event.preventDefault();
                  event.stopImmediatePropagation();
                }
              }, true);
            })();
        """)
        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        self._page.set_default_timeout(ACTION_TIMEOUT_MS)
        if self._gfg_mode:
            self._apply_gfg_privacy_guards()
        self._page.on("download", lambda download: download.cancel())
        self._page.on("popup", self._handle_popup)


    @staticmethod
    def _is_gfg_host(host):
        value = str(host or "").lower().rstrip(".")
        return value == "geeksforgeeks.org" or value.endswith(".geeksforgeeks.org")

    def _handle_popup(self, popup):
        try:
            if self._popup_policy == "report":
                parsed = urlparse(popup.url)
                safe_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}" if parsed.scheme and parsed.netloc else ""
                self._unexpected_popups.append({"url": safe_url[:500]})
                return
            popup.close()
        except Exception:
            pass

    def _consume_gfg_auth_approval(self, request, host, is_main_frame, method):
        if not (self._gfg_mode and self._gfg_manual_auth_enabled and method == "POST"
                and is_main_frame and self._is_gfg_host(host)):
            return False
        try:
            current_url = urlparse(self._page.url)
            request_url = urlparse(request.url)
            current_host = (current_url.hostname or "").lower().rstrip(".")
            if not self._is_gfg_host(current_host) or request_url.scheme != "https":
                return False
            if request_url.netloc.lower() != current_url.netloc.lower():
                return False
            # GFG's first-party auth service may POST to its root or a
            # non-/login endpoint. The approval remains one-use, time-limited,
            # same-origin, HTTPS, main-frame and tied to a trusted password-form
            # submission; do not guess endpoint path names.
            approval = self._page.evaluate("""() => {
                const value = window.__VICE_GFG_TRUSTED_SUBMIT;
                window.__VICE_GFG_TRUSTED_SUBMIT = null;
                if (!value || !value.action || !value.at || Date.now() - value.at > 10000) return null;
                return value.action;
            }""")
            return approval == request.url
        except Exception:
            return False

    def _consume_gfg_join_approval(self, request, host, method):
        """Consume one short-lived, same-site POST approval for an exact GFG Join click."""
        approval = self._gfg_join_approval
        if not (
            self._gfg_mode and approval and method == "POST"
            and time.monotonic() <= approval.get("expires_at", 0)
            and self._is_gfg_host(host)
        ):
            return False
        try:
            request_url = urlparse(request.url)
            if request_url.scheme != "https" or not self._is_gfg_host(request_url.hostname):
                return False
            if approval.get("form_action") and request.url != approval["form_action"]:
                return False
            if not re.search(r"(join|attendance|session|class)", request_url.path, re.I):
                return False
            self._gfg_join_approval = None
            return True
        except Exception:
            return False


    def _apply_gfg_privacy_guards(self):
        if not self._gfg_mode or self._context is None:
            return
        script = """(() => {
          const denied = () => Promise.reject(new DOMException(
            'VICE blocks camera, microphone and screen capture during GFG class sessions.',
            'NotAllowedError'
          ));
          let blocked = true;
          const media = navigator.mediaDevices;
          if (media) {
            try { Object.defineProperty(media, 'getUserMedia', {value: denied, configurable: false, writable: false}); }
            catch (_) { blocked = false; }
            try { Object.defineProperty(media, 'getDisplayMedia', {value: denied, configurable: false, writable: false}); }
            catch (_) { blocked = false; }
          }
          try { Object.defineProperty(navigator, 'getUserMedia', {value: denied, configurable: false, writable: false}); }
          catch (_) {}
          try { Object.defineProperty(navigator, 'webkitGetUserMedia', {value: denied, configurable: false, writable: false}); }
          catch (_) {}
          window.__VICE_GFG_MEDIA_BLOCKED = blocked;
        })();"""
        # Clear any previously granted site permissions in VICE's isolated context.
        self._context.clear_permissions()
        self._context.add_init_script(script)
        if self._page is not None and not self._page.is_closed():
            self._page.evaluate(script)

    def set_gfg_mode(self, enabled=True):
        self._assert_owner()
        self._gfg_mode = bool(enabled)
        self._gfg_manual_auth_enabled = False
        self._unexpected_popups.clear()
        if self._gfg_mode:
            self._allowed_domains.add("geeksforgeeks.org")
            self._popup_policy = "report"
            self._apply_gfg_privacy_guards()
        else:
            self._popup_policy = "close"
        return self._gfg_mode

    def enable_gfg_manual_auth(self):
        """Permit only a trusted user-submitted same-origin POST password form."""
        self._assert_owner()
        if not self._gfg_mode or self._page is None or self._page.is_closed():
            raise BrowserAutomationError("Open a GFG page in GFG mode before enabling manual login.")
        host = (urlparse(self._page.url).hostname or "").lower().rstrip(".")
        if not self._is_gfg_host(host) or not self._page.url.startswith("https://"):
            raise BrowserAutomationError("Manual login is restricted to HTTPS GeeksforGeeks pages.")
        form = self._page.evaluate("""() => {
            const forms = Array.from(document.forms).filter(form =>
                (form.method || "get").toLowerCase() === "post" &&
                !!form.querySelector('input[type="password"]')
            );
            if (forms.length !== 1) return null;
            const form = forms[0];
            const action = new URL(form.getAttribute("action") || location.href, location.href);
            if (action.origin !== location.origin) return null;
            return {action: action.pathname, host: location.hostname};
        }""")
        if not form:
            raise BrowserAutomationError(
                "A single same-origin password form using POST was not found. "
                "VICE will not enable broad form submission."
            )
        # The official GFG auth host uses a first-party password form whose
        # endpoint is not guaranteed to contain the word "login". Safety is
        # enforced by exact same-origin form action + trusted user click + one-use
        # approval, rather than a brittle path-name guess.
        self._context.add_init_script("window.__VICE_GFG_MANUAL_AUTH = true;")
        self._page.evaluate("window.__VICE_GFG_MANUAL_AUTH = true;")
        self._gfg_manual_auth_enabled = True
        return {"host": form["host"], "path": form["action"], "credentials_read_by_vice": False}

    def unexpected_popups(self):
        self._assert_owner()
        return list(self._unexpected_popups)

    @property
    def current_url(self):
        return self._current_url

    def is_domain_allowed(self, domain):
        return str(domain).strip().lower().rstrip(".") in self._allowed_domains

    def status(self):
        self._assert_owner()
        return {
            "open": self._context is not None and self._page is not None and not self._page.is_closed(),
            "url": self._page.url if self._page and not self._page.is_closed() else "",
            "persistent": self._persistent,
            "allowed_domains": sorted(self._allowed_domains),
            "navigations": self._navigation_count,
            "unexpected_popups": list(self._unexpected_popups),
            "gfg_mode": self._gfg_mode,
            "browser_engine": self._browser_engine,
        }

    def navigate(self, url):
        self._assert_owner()
        self._check_cancelled()
        safe = validate_public_url(url)
        host = (urlparse(safe).hostname or "").lower().rstrip(".")
        if self._allowed_domains and host not in self._allowed_domains and not (self._gfg_mode and self._is_gfg_host(host)):
            raise BrowserAutomationError(
                f"{host} is not on this browser session's domain allowlist. "
                f"Approve /browser allow {host} first."
            )
        if not self._allowed_domains:
            self._allowed_domains.add(host)
        if self._navigation_count >= MAX_NAVIGATIONS:
            raise BrowserAutomationError("Browser session navigation limit reached. Close and start a new session.")
        self._ensure_browser()
        self._check_cancelled()
        self._navigation_count += 1
        self._typed_data_entered = False
        self._approved_navigation = True
        try:
            response = self._page.goto(safe, wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
        finally:
            self._approved_navigation = False
        self._check_cancelled()
        self._inventory.clear()
        self._typed_data_entered = False
        self._current_url = self._page.url
        title = self._page.title()[:300]
        return {
            "url": self._page.url,
            "title": title,
            "status": response.status if response else None,
            "message": "Page loaded in VICE's isolated browser context.",
        }

    def inspect_optional(self):
        self._assert_owner()
        if self._page is None or self._page.is_closed():
            return None
        return self.inspect()

    def inspect(self):
        self._assert_owner()
        self._check_cancelled()
        if self._page is None:
            raise BrowserAutomationError("No VICE browser page is open. Use /browser open <URL> first.")
        items = self._page.locator(
            "a,button,input:not([type=file]),textarea,select,[role=button]"
        ).evaluate_all("""elements => {
            const visible = el => {
              const r = el.getBoundingClientRect();
              const s = getComputedStyle(el);
              return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
            };
            const labelFor = el => {
              const aria = el.getAttribute('aria-label');
              const title = el.getAttribute('title');
              const placeholder = el.getAttribute('placeholder');
              const text = ['input','textarea'].includes(el.tagName.toLowerCase()) ? '' : (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
              return (aria || text || placeholder || title || el.getAttribute('name') || '').slice(0, 160);
            };
            return elements.filter(visible).slice(0, 80).map((el, index) => {
              const id = 'v' + (index + 1);
              el.setAttribute('data-vice-element-id', id);
              const tag = el.tagName.toLowerCase();
              const type = (el.getAttribute('type') || '').toLowerCase();
              const label = labelFor(el);
              const name = el.getAttribute('name') || '';
              const href = tag === 'a' ? (el.href || '') : '';
              const risky = /password|passcode|otp|secret|token|payment|checkout|purchase|buy now|add to cart|place order|delete|remove|unsubscribe|sign in|log in|register|account|transfer|withdraw|bank|card|cvv|confirm|submit|save|update|edit|change|proceed|continue|accept|agree|authorize|enable|upload|download|subscribe|send message/i.test(label + ' ' + name);
              const targetBlank = tag === 'a' && (el.target === '_blank' || el.hasAttribute('download'));
              const safeButton = /^(menu|search|show more|show less|expand|collapse|next|previous|prev|filter|sort|refresh|open menu|close menu|view details|tab|tabs)$/i.test(label.trim());
              const clickAllowed = !risky && !targetBlank &&
                ((tag === 'a' && /^https?:/i.test(href)) ||
                 ((tag === 'button' || el.getAttribute('role') === 'button') && type === 'button' && safeButton));
              const sensitive = /password|pass|secret|token|auth|otp|code|email|e-mail|phone|mobile|card|cvv|cvc|ssn|bank|account|address|payment|user.?name/i.test(label + ' ' + name);
              const typeAllowed = !risky && !sensitive && !el.readOnly &&
                ((tag === 'input' && ['text','search'].includes(type)) || tag === 'textarea');
              const host = location.hostname.toLowerCase();
              const searchHost = ['google.com','www.google.com','bing.com','www.bing.com','duckduckgo.com','www.duckduckgo.com'].includes(host);
              const form = el.closest('form');
              let formAction = null;
              try { formAction = form ? new URL(form.getAttribute('action') || location.href, location.href) : null; } catch (_) {}
              const searchAllowed = typeAllowed && tag === 'input' && searchHost &&
                ['q','query'].includes(name.toLowerCase()) && form &&
                (form.method || 'get').toLowerCase() === 'get' &&
                formAction && formAction.origin === location.origin;
              return {
                id, tag, type, label, name: name.slice(0, 80),
                search_allowed: !!searchAllowed,
                href: href.slice(0, 500),
                disabled: !!el.disabled,
                click_allowed: clickAllowed && !el.disabled,
                type_allowed: typeAllowed && !el.disabled
              };
            });
        }""")
        self._inventory = {item["id"]: dict(item) for item in items}
        self._current_url = self._page.url
        title = self._page.title()[:300]
        text = self._page.locator("body").inner_text(timeout=ACTION_TIMEOUT_MS)[:12000]
        return {
            "url": self._page.url,
            "title": title,
            "text": text,
            "elements": [dict(item) for item in items],
            "truncated": len(items) >= MAX_ELEMENTS,
        }

    @staticmethod
    def _live_descriptor(locator):
        return locator.evaluate(r"""el => {
          const aria = el.getAttribute('aria-label');
          const title = el.getAttribute('title');
          const placeholder = el.getAttribute('placeholder');
          const tag = el.tagName.toLowerCase();
          const text = ['input','textarea'].includes(tag) ? '' : (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
          const label = (aria || text || placeholder || title || el.getAttribute('name') || '').slice(0, 160);
          const type = (el.getAttribute('type') || '').toLowerCase();
          const name = el.getAttribute('name') || '';
          const href = tag === 'a' ? (el.href || '') : '';
          const risky = /password|passcode|otp|secret|token|payment|checkout|purchase|buy now|add to cart|place order|delete|remove|unsubscribe|sign in|log in|register|account|transfer|withdraw|bank|card|cvv|confirm|submit|save|update|edit|change|proceed|continue|accept|agree|authorize|enable|upload|download|subscribe|send message/i.test(label + ' ' + name);
          const safeButton = /^(menu|search|show more|show less|expand|collapse|next|previous|prev|filter|sort|refresh|open menu|close menu|view details|tab|tabs)$/i.test(label.trim());
          const sensitive = /password|pass|secret|token|auth|otp|code|email|e-mail|phone|mobile|card|cvv|cvc|ssn|bank|account|address|payment|user.?name/i.test(label + ' ' + name);
          const host = location.hostname.toLowerCase();
          const searchHost = ['google.com','www.google.com','bing.com','www.bing.com','duckduckgo.com','www.duckduckgo.com'].includes(host);
          const form = el.closest('form');
          let formAction = null;
          try { formAction = form ? new URL(form.getAttribute('action') || location.href, location.href) : null; } catch (_) {}
          const searchAllowed = tag === 'input' && ['text','search'].includes(type) &&
            !risky && !sensitive && !el.readOnly && searchHost &&
            ['q','query'].includes(name.toLowerCase()) && form &&
            (form.method || 'get').toLowerCase() === 'get' &&
            formAction && formAction.origin === location.origin;
          const visible = (() => {
            const r = el.getBoundingClientRect();
            const s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
          })();
          return {
            tag, type, label, name, href,
            disabled: !!el.disabled,
            readonly: !!el.readOnly,
            target_blank: tag === 'a' && (el.target === '_blank' || el.hasAttribute('download')),
            visible,
            click_allowed: !risky && visible && !el.disabled &&
              !(tag === 'a' && (el.target === '_blank' || el.hasAttribute('download'))) &&
              ((tag === 'a' && /^https?:/i.test(href)) ||
               ((tag === 'button' || el.getAttribute('role') === 'button') && type === 'button' && safeButton)),
            type_allowed: !risky && !sensitive && visible && !el.disabled && !el.readOnly &&
              ((tag === 'input' && ['text','search'].includes(type)) || tag === 'textarea'),
            search_allowed: !!searchAllowed && visible && !el.disabled
          };
        }""")

    def describe_element(self, element_id):
        # Cached, plain data only; safe to read from the UI thread.
        item = self._inventory.get(str(element_id))
        return dict(item) if item else None

    def allow_domain(self, domain):
        self._assert_owner()
        host = str(domain).strip().lower().rstrip(".")
        if not host or len(host) > 253 or "/" in host or ":" in host or "@" in host:
            raise BrowserAutomationError("Enter a hostname only, such as example.com.")
        safe = validate_public_url("https://" + host + "/")
        canonical = (urlparse(safe).hostname or "").lower().rstrip(".")
        self._allowed_domains.add(canonical)
        return canonical

    def click(self, element_id, expected_label, expected_href):
        self._assert_owner()
        self._check_cancelled()
        if self._page is None:
            raise BrowserAutomationError("No browser page is open.")
        if self._page.url != self._current_url:
            self._inventory.clear()
            self._current_url = self._page.url
            raise BrowserAutomationError("The page changed after inspection. Inspect it again before clicking.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("click_allowed"):
            raise BrowserAutomationError("That element is not in the latest safe-click inventory. Inspect the page again.")
        if item["label"] != expected_label or item["href"] != expected_href:
            raise BrowserAutomationError("The page element changed after approval. Inspect and approve it again.")
        if expected_href:
            safe = validate_public_url(expected_href)
            host = (urlparse(safe).hostname or "").lower().rstrip(".")
            if host not in self._allowed_domains and not (self._gfg_mode and self._is_gfg_host(host)):
                raise BrowserAutomationError(f"{host} is not allowed. Approve /browser allow {host} first.")
        locator = self._page.locator(f'[data-vice-element-id="{str(element_id)}"]')
        if locator.count() != 1 or not locator.is_visible() or locator.is_disabled():
            raise BrowserAutomationError("The approved page element is no longer available.")
        live = self._live_descriptor(locator)
        if not live.get("click_allowed") or live.get("label") != expected_label or live.get("href") != expected_href:
            raise BrowserAutomationError("The live page element no longer matches the approved safe element.")
        if expected_href and self._navigation_count >= MAX_NAVIGATIONS:
            raise BrowserAutomationError("Browser session navigation limit reached. Close and start a new session.")
        self._approved_navigation = True
        try:
            locator.click(timeout=ACTION_TIMEOUT_MS)
            if expected_href:
                self._navigation_count += 1
            self._check_cancelled()
            try:
                self._page.wait_for_load_state("domcontentloaded", timeout=4000)
            except Exception:
                pass
        finally:
            self._approved_navigation = False
        self._inventory.clear()
        self._current_url = self._page.url
        return {"url": self._page.url, "title": self._page.title()[:300]}

    def join_gfg_class(self, expected_title):
        """Click exactly one visible GFG Join control with a one-use network approval."""
        self._assert_owner()
        self._check_cancelled()
        if not self._gfg_mode or self._page is None or self._page.is_closed():
            raise BrowserAutomationError("Open the scheduled class in GFG mode before joining.")
        current = urlparse(self._page.url)
        if current.scheme != "https" or not self._is_gfg_host(current.hostname):
            raise BrowserAutomationError("GFG joining is restricted to HTTPS GeeksforGeeks pages.")
        if self._page.url != self._current_url:
            self._inventory.clear()
            self._current_url = self._page.url
            raise BrowserAutomationError("The class page changed after inspection. Inspect it again before joining.")
        title = str(expected_title or "").strip()
        if not title or len(title) > 200:
            raise ValueError("A verified class title is required before joining.")
        body = self._page.locator("body").inner_text(timeout=ACTION_TIMEOUT_MS)
        if not re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", body, re.I):
            raise BrowserAutomationError("The expected class title is no longer visible; Join was not clicked.")

        controls = self._page.locator("button, a, [role='button'], input[type='button'], input[type='submit']")
        join_pattern = re.compile(
            r"^(join|join now|join class|join live class|join session|"
            r"enter class|enter classroom|start class)$", re.I
        )
        wait_seconds = 300
        poll_seconds = 30
        deadline = time.monotonic() + wait_seconds
        selected = None
        while True:
            self._check_cancelled()
            if self._page.url != self._current_url:
                self._inventory.clear()
                self._current_url = self._page.url
                raise BrowserAutomationError("The GFG page changed while waiting for Join. Inspect it again; no class action was taken.")
            candidates = controls.evaluate_all("""(elements, expectedTitle) => {
              const norm = value => (value || '').replace(/\\s+/g, ' ').trim();
              const isJoin = el => /^(join|join now|join class|join live class|join session|enter class|enter classroom|start class)$/i
                .test(norm(el.getAttribute('aria-label') || el.innerText || el.textContent || el.value || el.getAttribute('title')));
              const visible = el => {
                const r = el.getBoundingClientRect(), s = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
              };
              const found = [];
              elements.forEach((el, index) => {
                if (!visible(el) || el.disabled || (el.tagName.toLowerCase() === 'a' &&
                    (el.target === '_blank' || el.hasAttribute('download')))) return;
                if (!isJoin(el)) return;
                let node = el;
                for (let depth = 0; node && depth < 10; depth++, node = node.parentElement) {
                  if (!norm(node.innerText || node.textContent).includes(expectedTitle)) continue;
                  const scoped = Array.from(node.querySelectorAll(
                    'button, a, [role="button"], input[type="button"], input[type="submit"]'
                  )).filter(candidate => visible(candidate) && !candidate.disabled && isJoin(candidate));
                  if (scoped.length === 1 && scoped[0] === el) {
                    const form = el.closest('form');
                    let action = null;
                    try { action = form ? new URL(form.getAttribute('action') || location.href, location.href).href : null; } catch (_) {}
                    found.push({
                      index, depth, tag: el.tagName.toLowerCase(),
                      label: norm(el.getAttribute('aria-label') || el.innerText || el.textContent || el.value || el.getAttribute('title')).slice(0,120),
                      href: el.tagName.toLowerCase() === 'a' ? (el.href || '') : '',
                      disabled: !!el.disabled, visible: true,
                      targetBlank: el.tagName.toLowerCase() === 'a' && (el.target === '_blank' || el.hasAttribute('download')),
                      formMethod: form ? (form.method || 'get').toLowerCase() : '',
                      formAction: action
                    });
                    break;
                  }
                }
              });
              return found;
            }""", title)
            if len(candidates) > 1:
                raise BrowserAutomationError(
                    "More than one class-scoped Join control matches the exact lecture title. No class action was taken."
                )
            if len(candidates) == 1:
                selected = candidates[0]
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise BrowserAutomationError(
                    "The exact lecture is visible, but its class-scoped Join control did not appear within five minutes. No class action was taken."
                )
            self._page.wait_for_timeout(min(poll_seconds, max(1, int(remaining))) * 1000)
            self._check_cancelled()
        if selected is None:
            raise BrowserAutomationError("No unique Join control was verified for the scheduled lecture.")

        if selected["tag"] == "a":
            destination = urlparse(selected["href"])
            if destination.scheme != "https" or not self._is_gfg_host(destination.hostname):
                raise BrowserAutomationError("The Join link is not an HTTPS GeeksforGeeks destination.")
        form_action = selected["formAction"] if selected["formMethod"] == "post" else None
        if form_action:
            action = urlparse(form_action)
            if action.scheme != "https" or not self._is_gfg_host(action.hostname):
                raise BrowserAutomationError("The Join form submits outside the HTTPS GeeksforGeeks domain.")
            if not re.search(r"(join|attendance|session|class)", action.path, re.I):
                raise BrowserAutomationError("The Join form action is not a recognized class-join endpoint.")
        self._gfg_join_approval = {
            "form_action": form_action,
            "expires_at": time.monotonic() + 10.0,
        }
        try:
            self._page.evaluate("window.__VICE_GFG_JOIN_APPROVAL = true;")
            locator = controls.nth(int(selected["index"]))
            self._approved_navigation = True
            try:
                locator.click(timeout=ACTION_TIMEOUT_MS)
                try:
                    self._page.wait_for_load_state("domcontentloaded", timeout=4000)
                except Exception:
                    pass
                self._page.wait_for_timeout(1200)
                self._check_cancelled()
            finally:
                self._approved_navigation = False
            self._inventory.clear()
            self._current_url = self._page.url
            return {
                "clicked": True,
                "label": selected["label"],
                "page_title": self._page.title()[:300],
            }
        finally:
            self._gfg_join_approval = None
            try:
                if self._page is not None and not self._page.is_closed():
                    self._page.evaluate("window.__VICE_GFG_JOIN_APPROVAL = false;")
            except Exception:
                pass

    def inspect_gfg_scheduled_class(self, expected_title, date_tokens, time_tokens):
        """Verify title, date and time inside one bounded class-card ancestor."""
        self._assert_owner()
        self._check_cancelled()
        if not self._gfg_mode or self._page is None or self._page.is_closed():
            raise BrowserAutomationError("A live GFG page is required for scheduled-class inspection.")
        current = urlparse(self._page.url)
        if current.scheme != "https" or not self._is_gfg_host(current.hostname):
            raise BrowserAutomationError("Scheduled-class inspection is restricted to HTTPS GeeksforGeeks pages.")
        title = str(expected_title or "").strip()
        if not title or len(title) > 200:
            raise ValueError("A verified class title is required.")
        dates = [str(value).casefold() for value in date_tokens if str(value)]
        times = [str(value).casefold() for value in time_tokens if str(value)]
        if not dates or not times:
            raise ValueError("Explicit date and time tokens are required.")
        return self._page.evaluate("""({title, dates, times}) => {
          const norm = value => (value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
          const elements = Array.from(document.querySelectorAll('body *'));
          const titleNodes = elements.filter(el => {
            const value = norm(el.innerText || el.textContent);
            if (!value.includes(norm(title))) return false;
            return !Array.from(el.children).some(child =>
              norm(child.innerText || child.textContent).includes(norm(title))
            );
          });
          for (const leaf of titleNodes) {
            let node = leaf;
            for (let depth = 0; node && depth <= 6; depth++, node = node.parentElement) {
              const value = norm(node.innerText || node.textContent);
              if (!value.includes(norm(title))) continue;
              const dateMatches = dates.filter(token => value.includes(token));
              const timeMatches = times.filter(token => value.includes(token));
              if (dateMatches.length && timeMatches.length) {
                return {matched: true, date_matches: dateMatches, time_matches: timeMatches, ancestor_depth: depth};
              }
            }
          }
          return {matched: false, date_matches: [], time_matches: [], ancestor_depth: null};
        }""", {"title": title, "dates": dates, "times": times})

    def inspect_gfg_privacy(self):
        """Verify that VICE's page-level camera, microphone and screen-capture deny guard is active."""
        self._assert_owner()
        self._check_cancelled()
        if not self._gfg_mode or self._page is None or self._page.is_closed():
            raise BrowserAutomationError("A live GFG page is required for the privacy check.")
        page_guard = self._page.evaluate(
            "() => window.__VICE_GFG_MEDIA_BLOCKED === true"
        ) is True
        blocked = page_guard and self._gfg_permission_prompts_denied is True
        return {
            "camera_enabled": not blocked,
            "microphone_muted": blocked,
            "media_access_blocked": blocked,
            "screen_capture_blocked": blocked,
        }

    def inspect_gfg_session(self, expected_title):
        """Return independent, read-only evidence for joined state and class completion."""
        self._assert_owner()
        self._check_cancelled()
        if not self._gfg_mode or self._page is None or self._page.is_closed():
            raise BrowserAutomationError("A live GFG page is required for session inspection.")
        current = urlparse(self._page.url)
        if current.scheme != "https" or not self._is_gfg_host(current.hostname):
            raise BrowserAutomationError("GFG session inspection is restricted to HTTPS GeeksforGeeks pages.")
        title = str(expected_title or "").strip()
        if not title or len(title) > 200:
            raise ValueError("A verified class title is required for session inspection.")
        body = self._page.locator("body").inner_text(timeout=ACTION_TIMEOUT_MS)
        title_match = bool(re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", body, re.I))
        signals = self._page.evaluate("""() => {
          const visible = el => {
            const r = el.getBoundingClientRect(), s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
          };
          const videos = Array.from(document.querySelectorAll('video')).filter(visible);
          const playerActive = videos.some(v => !v.paused && v.readyState >= 2 && !v.ended);
          const playerCompleted = videos.some(v => v.ended);
          const room = Array.from(document.querySelectorAll(
            '[class*="classroom" i], [id*="classroom" i], [data-testid*="classroom" i], ' +
            '[class*="meeting" i], [id*="meeting" i], video, ' +
            'iframe[title*="class" i], iframe[title*="live" i], ' +
            'iframe[src*="class" i], iframe[src*="live" i], iframe[src*="meeting" i]'
          )).some(visible);
          const controls = Array.from(document.querySelectorAll(
            'button, a, [role="button"], input[type="button"], input[type="submit"]'
          )).filter(visible);
          const joinPattern = /^(join|join now|join class|join live class|join session|enter class|enter classroom|start class)$/i;
          const joinVisible = controls.some(el => {
            const label = (el.getAttribute('aria-label') || el.innerText ||
              el.textContent || el.value || el.getAttribute('title') || '')
              .replace(/\\s+/g, ' ').trim();
            return joinPattern.test(label);
          });
          const text = (document.body && document.body.innerText || '').toLowerCase();
          const sessionIndicator = /\\b(joined|in progress|live now|session started|class started|you are in|you're in)\\b/.test(text);
          const endedMessage = /\\b(class|lecture|session)\\s+(has\\s+)?(ended|finished|completed)\\b/.test(text);
          const endedVideo = playerCompleted;
          return {
            roomVisible: room,
            playerActive,
            playerCompleted: endedVideo,
            joinVisible,
            sessionIndicator,
            endedMessage
          };
        }""")
        room_visible = title_match and bool(signals.get("roomVisible"))
        session_indicator = bool(signals.get("sessionIndicator"))
        player_active = bool(signals.get("playerActive"))
        # A generic "class ended" string or completed video elsewhere on the
        # GFG site is not proof that this scheduled class ended. Bind every
        # end signal to the exact expected title before the runner can finalize.
        class_end_verified = title_match and bool(
            signals.get("endedMessage") or signals.get("playerCompleted")
        )
        return {
            "room_visible": room_visible,
            "session_indicator": session_indicator,
            "join_control_gone": room_visible and not bool(signals.get("joinVisible")),
            "player_active": player_active,
            "class_ended_message": class_end_verified and bool(signals.get("endedMessage")),
            "session_ended": class_end_verified and bool(signals.get("endedMessage")),
            "player_completed": class_end_verified and bool(signals.get("playerCompleted")),
            "page_completed": class_end_verified and bool(signals.get("endedMessage")),
            "title_match": title_match,
        }

    def type_text(self, element_id, expected_label, text):
        self._assert_owner()
        self._check_cancelled()
        value = str(text)
        if not value or len(value) > MAX_TYPED_CHARS:
            raise BrowserAutomationError(f"Text must contain 1–{MAX_TYPED_CHARS} characters.")
        if self._page is None:
            raise BrowserAutomationError("No browser page is open.")
        if self._page.url != self._current_url:
            self._inventory.clear()
            self._current_url = self._page.url
            raise BrowserAutomationError("The page changed after inspection. Inspect it again before entering text.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("type_allowed") or item["label"] != expected_label:
            raise BrowserAutomationError("That field is not in the latest safe text-field inventory. Inspect the page again.")
        locator = self._page.locator(f'[data-vice-element-id="{str(element_id)}"]')
        if locator.count() != 1 or not locator.is_visible() or locator.is_disabled():
            raise BrowserAutomationError("The approved text field is no longer available.")
        live = self._live_descriptor(locator)
        if not live.get("type_allowed") or live.get("label") != expected_label:
            raise BrowserAutomationError("The live field is sensitive or no longer matches the approved text field.")
        self._typed_data_entered = True
        locator.fill(value, timeout=ACTION_TIMEOUT_MS)
        self._check_cancelled()
        self._inventory.clear()
        self._current_url = self._page.url
        return f"Text entered into '{expected_label}'. VICE did not press Enter or submit a form."

    def search(self, element_id, expected_label, text):
        self._assert_owner()
        self._check_cancelled()
        value = str(text).strip()
        if not value or len(value) > 300:
            raise BrowserAutomationError("Search text must contain 1–300 characters.")
        if self._page is None or self._page.url != self._current_url:
            raise BrowserAutomationError("Inspect the current search page again before searching.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("search_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("Only a verified GET search field on a supported search engine can be submitted.")
        locator = self._page.locator(f'[data-vice-element-id="{str(element_id)}"]')
        if locator.count() != 1 or not locator.is_visible() or locator.is_disabled():
            raise BrowserAutomationError("The approved search field is no longer available.")
        live = self._live_descriptor(locator)
        if not live.get("search_allowed") or live.get("label") != expected_label:
            raise BrowserAutomationError("The live search field no longer meets VICE's search-only rules.")
        form = locator.locator("xpath=ancestor::form[1]")
        if form.count() != 1:
            raise BrowserAutomationError("Search form is no longer available.")
        form.evaluate("el => el.setAttribute('data-vice-safe-search', 'true')")
        self._typed_data_entered = True
        self._approved_navigation = True
        try:
            locator.fill(value, timeout=ACTION_TIMEOUT_MS)
            locator.press("Enter", timeout=ACTION_TIMEOUT_MS)
            self._page.wait_for_load_state("domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
        finally:
            self._approved_navigation = False
        self._check_cancelled()
        self._navigation_count += 1
        self._inventory.clear()
        self._typed_data_entered = False
        self._current_url = self._page.url
        return {"url": self._page.url, "title": self._page.title()[:300]}

    def history(self, operation):
        self._assert_owner()
        self._check_cancelled()
        if self._page is None:
            raise BrowserAutomationError("No browser page is open.")
        if self._page.url != self._current_url:
            self._current_url = self._page.url
            self._inventory.clear()
            raise BrowserAutomationError("The page changed after approval was prepared. Request the navigation action again.")
        if self._navigation_count >= MAX_NAVIGATIONS:
            raise BrowserAutomationError("Browser session navigation limit reached. Close and start a new session.")
        self._approved_navigation = True
        try:
            if operation == "back":
                self._page.go_back(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            elif operation == "forward":
                self._page.go_forward(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            elif operation == "reload":
                self._page.reload(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            else:
                raise BrowserAutomationError("Unsupported browser navigation operation.")
        finally:
            self._approved_navigation = False
        self._check_cancelled()
        self._navigation_count += 1
        self._inventory.clear()
        self._current_url = self._page.url
        return {"url": self._page.url, "title": self._page.title()[:300]}

    def set_persistence(self, enabled):
        self._assert_owner()
        self.close()
        self._persistent = bool(enabled)
        self._save_persistence_preference(self._persistent)
        return self._persistent

    def close(self):
        self._assert_owner()
        try:
            if self._context is not None:
                self._context.close()
        finally:
            try:
                if self._browser is not None:
                    self._browser.close()
            finally:
                self._context = None
                self._page = None
                self._browser = None
                self._browser_engine = None
                proxy = self._network_proxy
                self._network_proxy = None
                if proxy is not None:
                    proxy.stop()
            self._inventory.clear()
            self._current_url = ""
            self._typed_data_entered = False
            self._approved_navigation = False
            self._navigation_count = 0
            self._allowed_domains.clear()
            self._gfg_mode = False
            self._gfg_manual_auth_enabled = False
            self._gfg_join_approval = None
            self._gfg_permission_prompts_denied = False
            self._popup_policy = "close"
            self._unexpected_popups.clear()

    def clear_persistent_profile(self):
        self._assert_owner()
        if self._persistent or self._context is not None:
            raise BrowserAutomationError("Close the browser and turn session persistence off before clearing its profile.")
        import shutil
        if self._profile_path.exists():
            shutil.rmtree(self._profile_path)
        return str(self._profile_path)

    def shutdown(self):
        self._assert_owner()
        self.close()
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
