"""Privacy-conscious rotating local runtime log.

Runtime diagnostics deliberately exclude exception messages, credentials, private
content and machine-specific paths. Chat contents and secrets are never logged.
"""
import copy
import logging
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import ROOT
from .windows_acl import WindowsACLUnavailable, secure_current_user_acl


_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(password|passwd|token|api[_-]?key|secret|authorization|cookie)"
    r"(\s*[:=]\s*)(""[^""]*""|'[^']*'|[^\s,;]+)"
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_URL_CREDENTIALS = re.compile(r"(?i)(https?://)[^/@\s]+:[^/@\s]+@")
_URL_QUERY = re.compile(r"(https?://[^\s?#]+)\?[^\s#]*")
_POSIX_USER_PATH = re.compile(r"(?<![\w])/(?:home|Users)/[^\r\n,;""']+")
_PRIVATE_PATH = re.compile(r"(?i)\b[A-Z]:\\[^\r\n,;""']+")
_WINDOWS_SLASH_PATH = re.compile(r"(?i)\b[A-Z]:/[^\r\n,;""']+")
_UNC_PATH = re.compile(r"(?<![\w])\\\\[^\r\n,;""']+")


def _redact_message(value):
    """Remove common secret-bearing fields and personal machine paths."""
    text = str(value)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    text = _SECRET_ASSIGNMENT.sub(r"\1\2[REDACTED]", text)
    text = _URL_CREDENTIALS.sub(r"\1[REDACTED]@", text)
    text = _URL_QUERY.sub(r"\1?[REDACTED]", text)
    # Consume complete paths, including spaces, before narrower matchers can
    # leave the user's directory or filename visible in the diagnostic.
    text = _UNC_PATH.sub("[NETWORK-PATH]", text)
    text = _PRIVATE_PATH.sub("[LOCAL-PATH]", text)
    text = _WINDOWS_SLASH_PATH.sub("[LOCAL-PATH]", text)
    text = _POSIX_USER_PATH.sub("[USER-PATH]", text)
    return text


class _PrivacyFormatter(logging.Formatter):
    """Format a sanitized copy so other handlers never see mutated records."""

    def format(self, record):
        safe_record = copy.copy(record)
        safe_record.msg = _redact_message(record.getMessage())
        safe_record.args = ()
        # A different handler may already have populated exc_text with an
        # unsanitized traceback. Force this formatter's redacted implementation.
        safe_record.exc_text = None
        return super().format(safe_record)

    def formatException(self, exc_info):
        exception_type = getattr(exc_info[0], "__name__", "Exception")
        return f"{exception_type}: [exception details redacted]"


def configure_logging():
    """Configure bounded local rotation and private Windows ACLs."""
    logger = logging.getLogger("vice")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    folder = ROOT / "logs"
    log_path = folder / "vice-runtime.log"
    handler = next(
        (
            item for item in logger.handlers
            if isinstance(item, RotatingFileHandler)
            and isinstance(item.formatter, _PrivacyFormatter)
            and Path(item.baseFilename) == log_path.resolve()
        ),
        None,
    )
    # The VICE namespace must never retain a plain StreamHandler or an
    # unredacted file handler alongside the privacy formatter.
    for existing in list(logger.handlers):
        if existing is not handler:
            logger.removeHandler(existing)
            try:
                existing.close()
            except Exception:
                pass

    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        secure_current_user_acl(folder, is_directory=True)
        if log_path.is_symlink():
            raise WindowsACLUnavailable("The runtime log path must not be a symbolic link.")
        for candidate in folder.glob("vice-runtime.log*"):
            if candidate == log_path:
                continue
            if candidate.is_symlink():
                raise WindowsACLUnavailable(
                    "Rotated runtime log paths must not be symbolic links."
                )
            if candidate.is_file():
                secure_current_user_acl(candidate, is_directory=False)

    if handler is None:
        handler = RotatingFileHandler(
            log_path,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(_PrivacyFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s"
        ))
        if sys.platform == "win32":
            try:
                secure_current_user_acl(Path(handler.baseFilename), is_directory=False)
            except Exception:
                handler.close()
                raise
        logger.addHandler(handler)
    elif sys.platform == "win32":
        secure_current_user_acl(Path(handler.baseFilename), is_directory=False)

    return logger
