"""Privacy-conscious rotating local runtime log. Chat contents and secrets are never logged."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from .config import ROOT


def configure_logging():
    folder = ROOT / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("vice")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(folder / "vice-runtime.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger.addHandler(handler)
    logger.propagate = False
    return logger
