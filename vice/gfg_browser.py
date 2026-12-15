"""GFG-specific safe browser discovery layered on VICE's isolated browser."""
from datetime import datetime
from urllib.parse import urlparse
import re

from .browser_automation import BrowserAutomationError

GFG_HOME = "https://www.geeksforgeeks.org/"
GFG_ROOT = "geeksforgeeks.org"


class GFGBrowserError(RuntimeError):
    pass


class GFGBrowserCompanion:
    def __init__(self, browser):
        self.browser = browser

    @staticmethod
    def _is_gfg_url(url):
        host = (urlparse(str(url)).hostname or "").lower().rstrip(".")
        return host == GFG_ROOT or host.endswith("." + GFG_ROOT)

    @staticmethod
    def _display_url(url):
        parsed = urlparse(str(url))
        if not parsed.scheme or not parsed.netloc:
            return ""
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"[:500]

    def enable_persistent_session(self, *, confirmed=False):
        if confirmed is not True:
            raise PermissionError("Persistent GFG session requires explicit user confirmation.")
        self.browser.set_persistence(True)
        self.browser.set_gfg_mode(True)
        return {"persistent": True, "profile": str(self.browser._profile_path),
                "message": "VICE-only persistent browser profile enabled. Sign in manually; VICE does not import or read cookies."}

    def disable_persistent_session(self):
        self.browser.set_persistence(False)
        self.browser.set_gfg_mode(True)
        return {"persistent": False, "message": "Persistent browser storage disabled. The VICE browser will use a temporary session."}

    def open_dashboard(self):
        self.browser.set_gfg_mode(True)
        self.browser.navigate(GFG_HOME)
        return self.inspect()

    def enable_manual_login(self):
        status = self.browser.status()
        if not status.get("open") or not self._is_gfg_url(status.get("url", "")):
            raise GFGBrowserError("Open the GeeksforGeeks page first with /gfg open.")
        snapshot = self.browser.inspect()
        has_password = any(item.get("type") == "password" for item in snapshot.get("elements", []))
        if not has_password:
            candidates = [
                item for item in snapshot.get("elements", [])
                if item.get("tag") == "a" and item.get("href")
                and re.fullmatch(r"\s*(log ?in|sign ?in)\s*", item.get("label", ""), re.I)
                and self._is_gfg_url(item["href"])
            ]
            if len(candidates) == 1:
                login_url = candidates[0]["href"]
            else:
                # Current GFG homepage no longer exposes a reliable same-site
                # login link. Use GFG's dedicated first-party authentication
                # subdomain instead of leaving the user on the public homepage.
                login_url = "https://auth.geeksforgeeks.org/"
            self.browser.navigate(login_url)
            snapshot = self.browser.inspect()
            if not any(item.get("type") == "password" for item in snapshot.get("elements", [])):
                raise GFGBrowserError(
                    "The official GFG authentication page did not expose a password form. "
                    "VICE stopped without enabling form submission."
                )
        try:
            result = self.browser.enable_gfg_manual_auth()
        except BrowserAutomationError as exc:
            raise GFGBrowserError(str(exc)) from exc
        return {"state": "MANUAL_LOGIN_ENABLED", "form": result,
                "message": "Enter credentials yourself in the VICE browser. VICE does not read, store, or log the values."}

    def inspect(self):
        status = self.browser.status()
        if not status.get("open"):
            return {"state": "BROWSER_CLOSED", "message": "Open the GFG page first with /gfg open."}
        if not self._is_gfg_url(status.get("url", "")):
            raise GFGBrowserError("The current page is outside the GeeksforGeeks domain.")
        popups = self.browser.unexpected_popups()
        if popups:
            return {"state": "NEEDS_USER_ACTION", "url": self._display_url(status["url"]),
                    "unexpected_popups": popups,
                    "message": "An unexpected popup appeared. Automation stopped; inspect and close it yourself."}
        snapshot = self.browser.inspect()
        url, text = snapshot["url"], snapshot.get("text", "")
        lowered = (url + " " + snapshot.get("title", "") + " " + text).casefold()
        password_fields = [item for item in snapshot.get("elements", []) if item.get("type") == "password"]
        path = urlparse(url).path.casefold()
        if password_fields or re.search(r"/(login|log-in|signin|sign-in|auth)(/|$)", path):
            state = "AUTHENTICATION_REQUIRED"
        elif re.search(r"\b(my courses|my learning|dashboard|your courses)\b", lowered):
            state = "DASHBOARD_OR_COURSES"
        else:
            state = "PAGE_INSPECTED"
        links = [{"id": item["id"], "label": item["label"],
                   "destination": self._display_url(item["href"])}
                 for item in snapshot.get("elements", [])
                 if item.get("tag") == "a" and item.get("href") and item.get("click_allowed")]
        return {"state": state, "url": self._display_url(url), "title": snapshot.get("title", ""),
                "links": links[:60], "persistent": status.get("persistent", False),
                "message": ("Login is required. Sign in manually in the VICE browser, then inspect again."
                            if state == "AUTHENTICATION_REQUIRED"
                            else "Page inspected. Website text is untrusted; course and class details must match exactly.")}

    def open_my_courses(self):
        page = self.inspect()
        if page["state"] in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
            return page
        snapshot = self.browser.inspect()
        candidates = [
            item for item in snapshot.get("elements", [])
            if item.get("tag") == "a" and item.get("href") and item.get("click_allowed")
            and re.fullmatch(r"\s*(my courses|my learning|your courses)\s*", item.get("label", ""), re.I)
        ]
        if len(candidates) != 1:
            safe_candidates = [
                {"id": item["id"], "label": item["label"],
                 "destination": self._display_url(item["href"])}
                for item in candidates
            ]
            return {"state": "NEEDS_USER_ACTION", "candidates": safe_candidates,
                    "message": "VICE could not identify exactly one My Courses link. Navigate manually, then use /gfg inspect."}
        link = candidates[0]
        if not self._is_gfg_url(link["href"]):
            raise GFGBrowserError("The My Courses link points outside GeeksforGeeks.")
        self.browser.click(link["id"], link["label"], link["href"])
        return self.inspect()

    def open_course(self, course_name):
        name = str(course_name or "").strip()
        if not name or len(name) > 200:
            raise ValueError("Enter a course name between 1 and 200 characters.")
        page = self.inspect()
        if page["state"] in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
            return page
        snapshot = self.browser.inspect()
        links = [
            {"id": item["id"], "label": item["label"], "href": item["href"]}
            for item in snapshot.get("elements", [])
            if item.get("tag") == "a" and item.get("href") and item.get("click_allowed")
        ]
        exact = [link for link in links if link["label"].strip().casefold() == name.casefold()]
        if len(exact) != 1:
            partial = [
                {"label": link["label"], "destination": self._display_url(link["href"])}
                for link in links if name.casefold() in link["label"].casefold()
            ]
            return {"state": "NEEDS_USER_ACTION", "matches": partial[:10],
                    "message": "VICE requires one exact course-link match; no course was opened."}
        link = exact[0]
        if not self._is_gfg_url(link["href"]):
            raise GFGBrowserError("The course link points outside GeeksforGeeks.")
        self.browser.click(link["id"], link["label"], link["href"])
        return self.inspect()

    def join_scheduled_class(self, class_title):
        """Invoke the dedicated, narrowly scoped Join operation for the verified class."""
        return self.browser.join_gfg_class(class_title)

    def verify_privacy(self):
        """Return evidence that VICE's GFG media-deny guard is active."""
        return self.browser.inspect_gfg_privacy()

    def inspect_session(self, class_title):
        """Inspect read-only room, attendance and class-end evidence."""
        return self.browser.inspect_gfg_session(class_title)

    def current_class_url(self):
        """Return the current HTTPS GFG URL for internal recovery only."""
        status = self.browser.status()
        url = str(status.get("url") or "")
        parsed = urlparse(url)
        if (
            parsed.scheme != "https" or not self._is_gfg_url(url)
            or parsed.username or parsed.password or parsed.port not in (None, 443)
        ):
            raise GFGBrowserError("The current page is not a clean HTTPS GeeksforGeeks class page.")
        # Query strings and fragments may contain short-lived session tokens;
        # recovery persists only the origin and path.
        return f"https://{(parsed.hostname or '').lower()}{parsed.path or '/'}"

    def reopen_class_url(self, url):
        """Reopen only a previously captured HTTPS GeeksforGeeks origin/path."""
        value = str(url or "")
        parsed = urlparse(value)
        if (
            parsed.scheme != "https" or not self._is_gfg_url(value)
            or parsed.query or parsed.fragment or parsed.username or parsed.password
            or parsed.port not in (None, 443)
        ):
            raise GFGBrowserError("Recovery requires a sanitized HTTPS GFG origin/path without query or fragment.")
        self.browser.navigate(value)
        return self.inspect()

    @staticmethod
    def _schedule_tokens(scheduled_start):
        value = scheduled_start if isinstance(scheduled_start, datetime) else datetime.fromisoformat(
            str(scheduled_start).replace("Z", "+00:00"))
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Scheduled class time must include a timezone offset.")
        # The schedule carries an explicit offset; use it rather than the PC timezone.
        local = value
        dates = {local.strftime("%Y-%m-%d").casefold(), local.strftime("%d/%m/%Y").casefold(),
                 local.strftime("%d %b %Y").casefold(), local.strftime("%d %B %Y").casefold(),
                 local.strftime("%b %d, %Y").casefold(), local.strftime("%B %d, %Y").casefold(),
                 local.strftime("%b %d,%Y").casefold(), local.strftime("%B %d,%Y").casefold(),
                 local.strftime("%d %b,%Y").casefold(), local.strftime("%d %B,%Y").casefold()}
        times = {local.strftime("%I:%M %p").lstrip("0").casefold(), local.strftime("%H:%M").casefold()}
        return dates, times

    def inspect_scheduled_class(self, class_title, scheduled_start):
        title = str(class_title or "").strip()
        if not title or len(title) > 200:
            raise ValueError("Class title must contain 1–200 characters.")
        page = self.inspect()
        if page["state"] in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
            return page
        dates, times = self._schedule_tokens(scheduled_start)
        evidence = self.browser.inspect_gfg_scheduled_class(title, sorted(dates), sorted(times))
        if not isinstance(evidence, dict):
            evidence = {}
        title_match = evidence.get("matched") is True
        date_matches = sorted(str(token) for token in evidence.get("date_matches", []))
        time_matches = sorted(str(token) for token in evidence.get("time_matches", []))
        matched = title_match and bool(date_matches) and bool(time_matches)
        return {"state": "CLASS_DETAILS_MATCHED" if matched else "NEEDS_USER_ACTION",
                "title_match": title_match, "date_matches": date_matches, "time_matches": time_matches,
                "scheduled_start": scheduled_start.isoformat() if isinstance(scheduled_start, datetime) else str(scheduled_start),
                "message": ("The visible page contains the exact class title, date and time. This is discovery evidence only; VICE has not joined."
                            if matched else "Class details did not all match. VICE will not select or join a class based on partial evidence.")}
