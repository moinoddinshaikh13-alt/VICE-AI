"""Isolated, approval-driven browser automation for VICE.

Playwright is an optional dependency. The adapter never attaches to the user's
personal browser profile. By default it uses an in-memory browser context.
Persistent cookies/storage are used only after an explicit opt-in and only in
VICE's own profile directory.
"""
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import os
import json
import threading
import re
import tempfile
import time

from .browser import validate_public_url
from .pinned_proxy import PinnedHTTPProxy

MAX_NAVIGATIONS = 20
MAX_REDIRECTS = 5
MAX_ELEMENTS = 80
MAX_TYPED_CHARS = 500
NAVIGATION_TIMEOUT_MS = 15000
ACTION_TIMEOUT_MS = 8000
SEARCH_RESULTS_TIMEOUT_MS = 8000
_SEARCH_ENGINE_QUERY_KEYS = {
    "google.com": "q",
    "bing.com": "q",
    "duckduckgo.com": "q",
    "youtube.com": "search_query",
}
_SEARCH_ENGINE_RESULT_SELECTORS = {
    "google.com": "#search .MjjYud, #search a h3",
    "bing.com": "#b_results .b_algo",
    "duckduckgo.com": "[data-testid='result'], .result",
    "youtube.com": "ytd-video-renderer, ytd-rich-item-renderer",
}
_HOST_REDIRECT_ALIASES = {
    "youtube.com": frozenset({"youtube.com", "www.youtube.com"}),
    "google.com": frozenset({
        "google.com", "www.google.com",
        "google.co.in", "www.google.co.in",
        "google.co.uk", "www.google.co.uk",
        "google.ca", "www.google.ca",
        "google.com.au", "www.google.com.au",
        "google.de", "www.google.de",
        "google.fr", "www.google.fr",
        "google.co.jp", "www.google.co.jp",
    }),
    "github.com": frozenset({"github.com", "www.github.com"}),
    "bing.com": frozenset({"bing.com", "www.bing.com"}),
    "duckduckgo.com": frozenset({"duckduckgo.com", "www.duckduckgo.com"}),
}

class BrowserAutomationError(RuntimeError):
    pass


class BrowserAutomation:
    """One serialized worker-thread-owned Playwright browser session."""

    def __init__(self, *, cancellation_event=None):
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._persistent = False
        self._profile_path = self._default_profile_path()
        self._settings_path = self._profile_path.parent / "browser_settings.json"
        self._cleanup_stale_settings_temp()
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






    def _load_persistence_preference(self):
        try:
            data = json.loads(self._settings_path.read_text(encoding="utf-8"))
            return data.get("persistent_profile") is True
        except (OSError, ValueError, AttributeError):
            return False

    def _cleanup_stale_settings_temp(self, max_age_seconds=24 * 60 * 60):
        """Remove only stale VICE browser-preference temp files after a prior crash."""
        folder = self._settings_path.parent
        if folder.is_symlink() or not folder.is_dir():
            return 0
        cutoff = time.time() - max(60, int(max_age_seconds))
        candidates = [folder / "browser_settings.tmp"]
        candidates.extend(folder.glob(".browser_settings-*.tmp"))
        removed = 0
        for candidate in candidates:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            try:
                if candidate.stat().st_mtime >= cutoff:
                    continue
                candidate.unlink()
                removed += 1
            except OSError:
                continue
        return removed

    def _save_persistence_preference(self, enabled):
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=".browser_settings-", suffix=".tmp",
            dir=str(self._settings_path.parent),
        )
        temp = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"persistent_profile": bool(enabled)}, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self._settings_path)
        except BaseException:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
            raise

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
                route.abort()
                return
            if is_main_frame:
                if not self.is_domain_allowed(host):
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

    def _block_websocket(self, websocket_route):
        """Close every page-created WebSocket before it can reach the network."""
        self._check_cancelled()
        # Context.route() does not provide reliable WebSocket interception.
        # Use Playwright's dedicated route_web_socket API; do not connect the
        # routed socket to its server-side peer.
        websocket_route.close(
            code=1008,
            reason="VICE browser policy blocks WebSocket connections.",
        )

    def _browser_launch_args(self):
        # Keep browser traffic on the pinned proxy and prevent non-proxied WebRTC.
        return [
            "--disable-quic",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
        ]

    def _ensure_browser(self):
        self._assert_owner()
        self._check_cancelled()
        if self._context is not None and self._page is not None and not self._page.is_closed():
            return
        if self._context is not None:
            allowed_domains = set(self._allowed_domains)
            navigation_count = self._navigation_count


            self.close()
            self._allowed_domains = allowed_domains
            self._navigation_count = navigation_count


        self._load_playwright()
        chromium = self._playwright.chromium
        self._network_proxy = PinnedHTTPProxy()
        proxy = {"server": self._network_proxy.start(), "bypass": ""}
        browser_args = self._browser_launch_args()
        try:
            if self._persistent:
                self._profile_path.mkdir(parents=True, exist_ok=True)
                self._context = chromium.launch_persistent_context(
                    str(self._profile_path),
                    headless=False,
                    accept_downloads=False,
                    ignore_https_errors=False,
                    service_workers="block",
                    viewport={"width": 1280, "height": 850},
                    proxy=proxy,
                    args=browser_args,
                )
                self._browser = None
            else:
                self._browser = chromium.launch(
                    headless=False, proxy=proxy, args=browser_args
                )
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
                    "The VICE-only browser profile is already open in another process. "
                    "Close the VICE Browser workspace, then retry."
                ) from exc
            raise

        # Register the dedicated WebSocket route before creating or navigating
        # any page. HTTPS CONNECT is opaque to the proxy, so this browser-level
        # control is required in addition to the pinned public-IP proxy.
        self._context.route_web_socket("**/*", self._block_websocket)
        self._context.route("**/*", self._guard_route)
        self._context.add_init_script("""
            (() => {
              document.addEventListener('submit', event => {
                const form = event.target;
                const action = form && form.getAttribute
                  ? new URL(form.getAttribute('action') || location.href, location.href)
                  : null;
                const safeSearch = form &&
                  form.getAttribute('data-vice-safe-search') === 'true' &&
                  (form.method || 'get').toLowerCase() === 'get' &&
                  action && action.origin === location.origin &&
                  ['google.com','www.google.com','bing.com','www.bing.com',
                   'duckduckgo.com','www.duckduckgo.com'].includes(location.hostname.toLowerCase());
                if (safeSearch) return;
                event.preventDefault();
                event.stopImmediatePropagation();
              }, true);
              document.addEventListener('click', event => {
                const submit = event.target && event.target.closest
                  ? event.target.closest('button[type=submit],input[type=submit],input[type=image]')
                  : null;
                if (submit) {
                  event.preventDefault();
                  event.stopImmediatePropagation();
                }
              }, true);
            })();
        """)
        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        self._page.set_default_timeout(ACTION_TIMEOUT_MS)
        self._page.on("download", lambda download: download.cancel())
        self._page.on("popup", self._handle_popup)


    def _handle_popup(self, popup):
        # VICE closes unsolicited popups; users can explicitly navigate to approved domains.
        try:
            popup.close()
        except Exception:
            pass

    @property
    def current_url(self):
        return self._current_url

    @staticmethod
    def _host_alias_group(host):
        normalized = str(host or "").strip().lower().rstrip(".")
        for canonical, aliases in _HOST_REDIRECT_ALIASES.items():
            if normalized in aliases:
                return canonical
        return normalized

    def is_domain_allowed(self, domain):
        host = str(domain).strip().lower().rstrip(".")
        if not host:
            return False
        group = self._host_alias_group(host)
        return any(self._host_alias_group(allowed) == group for allowed in self._allowed_domains)

    def _verify_search_results(self, query):
        """Verify both the exact submitted query and visible results on the final page."""
        self._check_cancelled()
        final_url = validate_public_url(self._page.url)
        parsed = urlparse(final_url)
        host = (parsed.hostname or "").lower().rstrip(".")
        group = self._host_alias_group(host)
        query_key = _SEARCH_ENGINE_QUERY_KEYS.get(group)
        selectors = _SEARCH_ENGINE_RESULT_SELECTORS.get(group)
        if not query_key or not selectors:
            raise BrowserAutomationError(
                "VICE cannot verify results on this unsupported search destination."
            )
        actual_queries = parse_qs(parsed.query, keep_blank_values=True).get(query_key, [])
        if not actual_queries or actual_queries[0] != query:
            raise BrowserAutomationError(
                "The browser did not reach a results URL containing the exact requested search query."
            )
        try:
            self._page.wait_for_selector(
                selectors, state="visible", timeout=SEARCH_RESULTS_TIMEOUT_MS
            )
            visible_results = self._page.locator(selectors).count()
        except Exception as exc:
            raise BrowserAutomationError(
                "The search page loaded, but VICE could not verify that visible results appeared."
            ) from exc
        if visible_results < 1:
            raise BrowserAutomationError(
                "The search page loaded, but no visible results were found."
            )
        self._check_cancelled()
        return {"url": final_url, "result_count": visible_results}

    def status(self):
        self._assert_owner()
        return {
            "open": self._context is not None and self._page is not None and not self._page.is_closed(),
            "url": self._page.url if self._page and not self._page.is_closed() else "",
            "persistent": self._persistent,
            "allowed_domains": sorted(self._allowed_domains),
            "navigations": self._navigation_count,
        }

    def navigate(self, url):
        self._assert_owner()
        self._check_cancelled()
        safe = validate_public_url(url)
        host = (urlparse(safe).hostname or "").lower().rstrip(".")
        if self._allowed_domains and not self.is_domain_allowed(host):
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
        final_url = validate_public_url(self._page.url)
        final_host = (urlparse(final_url).hostname or "").lower().rstrip(".")
        if (
            not self.is_domain_allowed(final_host)
            or self._host_alias_group(final_host) != self._host_alias_group(host)
        ):
            raise BrowserAutomationError(
                "The browser redirected away from the requested website's approved hostname group."
            )
        if response is not None and int(response.status) >= 400:
            raise BrowserAutomationError(
                f"The requested page returned HTTP {int(response.status)}; navigation was not verified."
            )
        final_parsed = urlparse(final_url)
        final_group = self._host_alias_group(final_parsed.hostname or "")
        search_key = _SEARCH_ENGINE_QUERY_KEYS.get(final_group)
        search_values = parse_qs(final_parsed.query, keep_blank_values=True).get(search_key, []) if search_key else []
        search_verification = (
            self._verify_search_results(search_values[0])
            if search_values else None
        )
        self._inventory.clear()
        self._typed_data_entered = False
        self._current_url = final_url
        title = self._page.title()[:300]
        requested_parsed = urlparse(safe)
        requested_query = parse_qs(requested_parsed.query, keep_blank_values=True)
        final_query = parse_qs(final_parsed.query, keep_blank_values=True)
        query_preserved = all(
            all(value in final_query.get(key, []) for value in values)
            for key, values in requested_query.items()
        )
        destination_verified = (
            final_group == self._host_alias_group(host)
            and requested_parsed.path.rstrip("/") == final_parsed.path.rstrip("/")
            and query_preserved
        )
        result = {
            "url": final_url,
            "title": title,
            "status": response.status if response else None,
            "message": "Page loaded in VICE's isolated browser context.",
            "destination_verified": destination_verified,
        }
        if search_verification is not None:
            result.update({
                "query_verified": True,
                "result_count": search_verification["result_count"],
            })
        return result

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
              const searchHost = ['google.com','www.google.com','google.co.in','www.google.co.in','google.co.uk','www.google.co.uk','google.ca','www.google.ca','google.com.au','www.google.com.au','google.de','www.google.de','google.fr','www.google.fr','google.co.jp','www.google.co.jp','youtube.com','www.youtube.com','bing.com','www.bing.com','duckduckgo.com','www.duckduckgo.com'].includes(host);
              const form = el.closest('form');
              let formAction = null;
              try { formAction = form ? new URL(form.getAttribute('action') || location.href, location.href) : null; } catch (_) {}
              const searchAllowed = typeAllowed && tag === 'input' && searchHost &&
                ['q','query','search_query'].includes(name.toLowerCase()) && form &&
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
          const searchHost = ['google.com','www.google.com','google.co.in','www.google.co.in','google.co.uk','www.google.co.uk','google.ca','www.google.ca','google.com.au','www.google.com.au','google.de','www.google.de','google.fr','www.google.fr','google.co.jp','www.google.co.jp','youtube.com','www.youtube.com','bing.com','www.bing.com','duckduckgo.com','www.duckduckgo.com'].includes(host);
          const form = el.closest('form');
          let formAction = null;
          try { formAction = form ? new URL(form.getAttribute('action') || location.href, location.href) : null; } catch (_) {}
          const searchAllowed = tag === 'input' && ['text','search'].includes(type) &&
            !risky && !sensitive && !el.readOnly && searchHost &&
            ['q','query','search_query'].includes(name.toLowerCase()) && form &&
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
            if not self.is_domain_allowed(host):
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
        final_url = validate_public_url(self._page.url)
        destination_verified = False
        if expected_href:
            expected = urlparse(validate_public_url(expected_href))
            actual = urlparse(final_url)
            destination_verified = (
                self._host_alias_group(expected.hostname or "")
                == self._host_alias_group(actual.hostname or "")
                and expected.path.rstrip("/") == actual.path.rstrip("/")
                and expected.query == actual.query
            )
        self._inventory.clear()
        self._current_url = final_url
        return {
            "url": final_url,
            "title": self._page.title()[:300],
            "destination_verified": destination_verified,
            "navigation_attempted": bool(expected_href),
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
        source_group = self._host_alias_group(urlparse(self._current_url).hostname or "")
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
        verification = self._verify_search_results(value)
        final_group = self._host_alias_group(urlparse(verification["url"]).hostname or "")
        if final_group != source_group:
            raise BrowserAutomationError("The search form redirected to a different search provider.")
        self._navigation_count += 1
        self._inventory.clear()
        self._typed_data_entered = False
        self._current_url = verification["url"]
        return {
            "url": verification["url"],
            "title": self._page.title()[:300],
            "result_count": verification["result_count"],
            "query_verified": True,
            "destination_verified": True,
        }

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
        previous_url = self._page.url
        self._approved_navigation = True
        try:
            if operation == "back":
                response = self._page.go_back(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            elif operation == "forward":
                response = self._page.go_forward(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            elif operation == "reload":
                response = self._page.reload(wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
            else:
                raise BrowserAutomationError("Unsupported browser navigation operation.")
        finally:
            self._approved_navigation = False
        self._check_cancelled()
        if response is not None and int(response.status) >= 400:
            raise BrowserAutomationError(
                f"The browser history destination returned HTTP {int(response.status)}."
            )
        final_url = validate_public_url(self._page.url)
        final_host = (urlparse(final_url).hostname or "").lower().rstrip(".")
        if not self.is_domain_allowed(final_host):
            raise BrowserAutomationError("Browser history moved to a domain outside the approved allowlist.")
        self._navigation_count += 1
        self._inventory.clear()
        self._current_url = final_url
        return {
            "url": final_url,
            "title": self._page.title()[:300],
            "destination_verified": operation == "reload" or final_url != previous_url,
        }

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
