"""Hard local BYOK budget reservations and privacy-minimal usage ledger."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3
import threading
import uuid

_LEDGER_LOCK = threading.RLock()
_TABLE = """
CREATE TABLE IF NOT EXISTS vice_byok_usage (
 id TEXT PRIMARY KEY, provider_id TEXT NOT NULL, model_id TEXT NOT NULL,
 created_at TEXT NOT NULL, input_tokens INTEGER NOT NULL, output_token_limit INTEGER NOT NULL,
 reserved_microusd INTEGER NOT NULL, actual_microusd INTEGER,
 input_tokens_actual INTEGER, output_tokens_actual INTEGER,
 status TEXT NOT NULL, provider_request_id TEXT
)
"""

@contextmanager
def _default_db():
    from .database import _db
    with _db() as conn:
        yield conn

class BudgetExceeded(RuntimeError):
    pass

class UsageLedger:
    def __init__(self, *, db_context=None, daily_limit_microusd=1_000_000, monthly_limit_microusd=5_000_000, per_request_limit_microusd=100_000):
        for value in (daily_limit_microusd, monthly_limit_microusd, per_request_limit_microusd):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("Budget limits must be positive integer micro-USD values.")
        self._db_context = db_context or _default_db
        self.daily_limit = daily_limit_microusd
        self.monthly_limit = monthly_limit_microusd
        self.per_request_limit = per_request_limit_microusd
        self.initialize()

    def initialize(self):
        with _LEDGER_LOCK, self._db_context() as db:
            db.execute(_TABLE)

    @staticmethod
    def estimate_microusd(input_tokens, output_tokens, price):
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
               for value in (input_tokens, output_tokens)):
            raise ValueError("Token estimates must be non-negative integers.")
        numerator = (
            input_tokens * price.input_microusd_per_million
            + output_tokens * price.output_microusd_per_million
        )
        # Exact integer ceiling of 1.5x the standard-rate estimate.
        return (numerator * 3 + 1_999_999) // 2_000_000

    def reserve(self, provider_id, model_id, input_tokens, output_tokens, price, *, now=None):
        timestamp = datetime.fromtimestamp(now, timezone.utc) if now is not None else datetime.now(timezone.utc)
        created = timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")
        day, month = timestamp.strftime("%Y-%m-%d"), timestamp.strftime("%Y-%m")
        estimate = self.estimate_microusd(input_tokens, output_tokens, price)
        if estimate <= 0 or estimate > self.per_request_limit:
            raise BudgetExceeded("The estimated request cost exceeds the per-request ceiling.")
        request_id = str(uuid.uuid4())
        with _LEDGER_LOCK, self._db_context() as db:
            db.execute(_TABLE)
            db.execute("BEGIN IMMEDIATE")
            day_total = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN actual_microusd IS NULL THEN reserved_microusd ELSE actual_microusd END),0) FROM vice_byok_usage WHERE substr(created_at,1,10)=?",
                (day,),
            ).fetchone()[0]
            month_total = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN actual_microusd IS NULL THEN reserved_microusd ELSE actual_microusd END),0) FROM vice_byok_usage WHERE substr(created_at,1,7)=?",
                (month,),
            ).fetchone()[0]
            if day_total + estimate > self.daily_limit or month_total + estimate > self.monthly_limit:
                raise BudgetExceeded("The configured daily or monthly BYOK spending limit would be exceeded.")
            db.execute(
                "INSERT INTO vice_byok_usage(id,provider_id,model_id,created_at,input_tokens,output_token_limit,reserved_microusd,status) VALUES(?,?,?,?,?,?,?,?)",
                (request_id, provider_id, model_id, created, input_tokens, output_tokens, estimate, "reserved"),
            )
        return request_id, estimate

    def settle(self, request_id, *, input_tokens=None, output_tokens=None, price=None, provider_request_id="", ambiguous=False):
        if ambiguous or input_tokens is None or output_tokens is None or price is None:
            status, actual = "ambiguous", None
        else:
            if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
                   for value in (input_tokens, output_tokens)):
                raise ValueError("Provider token usage must be non-negative integers.")
            numerator = (
                input_tokens * price.input_microusd_per_million
                + output_tokens * price.output_microusd_per_million
            )
            actual = (numerator + 999_999) // 1_000_000
            status = "settled"
        safe_request_id = str(provider_request_id or "")
        import re
        if not re.fullmatch(r"req_[A-Za-z0-9_-]{1,120}", safe_request_id):
            safe_request_id = ""
        with _LEDGER_LOCK, self._db_context() as db:
            cursor = db.execute(
                "UPDATE vice_byok_usage SET actual_microusd=?,input_tokens_actual=?,output_tokens_actual=?,status=?,provider_request_id=? WHERE id=? AND status='reserved'",
                (actual, input_tokens, output_tokens, status, safe_request_id, request_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("BYOK usage reservation was missing or already finalized.")
        return actual

    def snapshot(self, *, now=None):
        timestamp = datetime.fromtimestamp(now, timezone.utc) if now is not None else datetime.now(timezone.utc)
        day, month = timestamp.strftime("%Y-%m-%d"), timestamp.strftime("%Y-%m")
        with _LEDGER_LOCK, self._db_context() as db:
            db.execute(_TABLE)
            day_row = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN actual_microusd IS NULL THEN reserved_microusd ELSE actual_microusd END),0) FROM vice_byok_usage WHERE substr(created_at,1,10)=?",
                (day,),
            ).fetchone()
            month_row = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN actual_microusd IS NULL THEN reserved_microusd ELSE actual_microusd END),0) FROM vice_byok_usage WHERE substr(created_at,1,7)=?",
                (month,),
            ).fetchone()
            rows = db.execute(
                "SELECT provider_id,model_id,created_at,input_tokens,output_token_limit,reserved_microusd,actual_microusd,status FROM vice_byok_usage WHERE substr(created_at,1,7)=? ORDER BY created_at DESC LIMIT 100",
                (month,),
            ).fetchall()
        used_day = int(day_row[0] or 0)
        used_month = int(month_row[0] or 0)
        return {
            "daily_used_microusd": used_day, "monthly_used_microusd": used_month,
            "daily_limit_microusd": self.daily_limit, "monthly_limit_microusd": self.monthly_limit,
            "entries": [{"provider_id":r[0],"model_id":r[1],"created_at":r[2],"input_tokens":r[3],
                         "output_token_limit":r[4],"estimated_or_actual_microusd":r[6] if r[6] is not None else r[5],
                         "status":r[7]} for r in rows],
        }
