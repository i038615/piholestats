from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import Settings

ALLOWED_STATUSES = (2, 3, 12, 13, 14, 17)
BLOCKED_STATUSES = (1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18)
TIME_RANGES_SECONDS = {
    "1h": 3600,
    "24h": 86400,
    "7d": 604800,
    "30d": 2592000,
    "all": None,
}
SUPPORTED_LIMITS = (10, 25, 50)


def min_timestamp_for_range(range_name: str, now: int | None = None) -> int | None:
    seconds = TIME_RANGES_SECONDS.get(range_name)
    if seconds is None:
        return None
    epoch_now = int(time.time()) if now is None else now
    return epoch_now - seconds


def build_top_domains_query(
    client_id: str,
    statuses: tuple[int, ...],
    min_timestamp: int | None,
    limit: int,
) -> tuple[str, list[Any]]:
    status_placeholders = ", ".join("?" for _ in statuses)
    clauses = [
        "client = ?",
        "domain IS NOT NULL",
        "domain != ''",
        f"status IN ({status_placeholders})",
    ]
    params: list[Any] = [client_id, *statuses]

    if min_timestamp is not None:
        clauses.append('"timestamp" >= ?')
        params.append(min_timestamp)

    sql = f"""
        SELECT domain, COUNT(domain) AS hits
        FROM queries
        WHERE {' AND '.join(clauses)}
        GROUP BY domain
        ORDER BY hits DESC
        LIMIT ?
    """
    params.append(limit)
    return sql, params


def build_top_clients_for_domain_query(
    domain: str,
    min_timestamp: int | None,
    limit: int,
) -> tuple[str, list[Any]]:
    allowed_placeholders = ", ".join("?" for _ in ALLOWED_STATUSES)
    blocked_placeholders = ", ".join("?" for _ in BLOCKED_STATUSES)
    clauses = [
        "domain = ?",
        "client IS NOT NULL",
        "client != ''",
    ]
    where_params: list[Any] = [domain]

    if min_timestamp is not None:
        clauses.append('"timestamp" >= ?')
        where_params.append(min_timestamp)

    sql = f"""
        SELECT
            client,
            COUNT(*) AS total_calls,
            SUM(CASE WHEN status IN ({allowed_placeholders}) THEN 1 ELSE 0 END) AS allowed_calls,
            SUM(CASE WHEN status IN ({blocked_placeholders}) THEN 1 ELSE 0 END) AS blocked_calls
        FROM queries
        WHERE {' AND '.join(clauses)}
        GROUP BY client
        ORDER BY total_calls DESC
        LIMIT ?
    """
    params: list[Any] = [
        *ALLOWED_STATUSES,
        *BLOCKED_STATUSES,
        *where_params,
    ]
    params.append(limit)
    return sql, params


@dataclass
class DBSnapshotManager:
    settings: Settings

    def __post_init__(self) -> None:
        self._lock = threading.Lock()
        self._last_refresh = 0.0

    @property
    def snapshot_path(self) -> Path:
        return Path(self.settings.snapshot_path)

    def _refresh_snapshot_if_needed(self) -> None:
        now = time.time()
        if self.snapshot_path.exists() and (now - self._last_refresh) < self.settings.refresh_seconds:
            return

        with self._lock:
            now = time.time()
            if self.snapshot_path.exists() and (now - self._last_refresh) < self.settings.refresh_seconds:
                return

            self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            source_uri = f"file:{self.settings.db_path}?mode=ro"

            with sqlite3.connect(source_uri, uri=True, timeout=5) as source_conn:
                with sqlite3.connect(self.snapshot_path, timeout=5) as snapshot_conn:
                    source_conn.backup(snapshot_conn)

            self._last_refresh = now

    def connect(self) -> sqlite3.Connection:
        self._refresh_snapshot_if_needed()
        conn = sqlite3.connect(f"file:{self.snapshot_path}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def get_clients(self) -> list[dict[str, Any]]:
        sql = """
            SELECT client, COUNT(*) AS total_queries
            FROM queries
            WHERE client IS NOT NULL AND client != ''
            GROUP BY client
            ORDER BY total_queries DESC
        """
        with self.connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [{"client": row["client"], "total_queries": row["total_queries"]} for row in rows]

    def get_top_domains(
        self,
        client_id: str,
        range_name: str,
        limit: int,
        statuses: tuple[int, ...],
    ) -> list[dict[str, Any]]:
        min_timestamp = min_timestamp_for_range(range_name)
        sql, params = build_top_domains_query(
            client_id=client_id,
            statuses=statuses,
            min_timestamp=min_timestamp,
            limit=limit,
        )
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [{"domain": row["domain"], "hits": row["hits"]} for row in rows]

    def get_domains(self, range_name: str, limit: int = 200) -> list[dict[str, Any]]:
        min_timestamp = min_timestamp_for_range(range_name)
        clauses = [
            "domain IS NOT NULL",
            "domain != ''",
        ]
        params: list[Any] = []
        if min_timestamp is not None:
            clauses.append('"timestamp" >= ?')
            params.append(min_timestamp)
        params.append(limit)
        sql = f"""
            SELECT domain, COUNT(*) AS total_queries
            FROM queries
            WHERE {' AND '.join(clauses)}
            GROUP BY domain
            ORDER BY total_queries DESC
            LIMIT ?
        """
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [{"domain": row["domain"], "total_queries": row["total_queries"]} for row in rows]

    def get_domain_client_stats(
        self,
        domain: str,
        range_name: str,
        limit: int,
    ) -> tuple[list[dict[str, Any]], dict[str, float]]:
        min_timestamp = min_timestamp_for_range(range_name)
        sql, params = build_top_clients_for_domain_query(
            domain=domain,
            min_timestamp=min_timestamp,
            limit=limit,
        )
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        data: list[dict[str, Any]] = []
        total_calls_sum = 0
        total_allowed_sum = 0
        total_blocked_sum = 0

        for row in rows:
            total_calls = int(row["total_calls"] or 0)
            allowed_calls = int(row["allowed_calls"] or 0)
            blocked_calls = int(row["blocked_calls"] or 0)
            total_calls_sum += total_calls
            total_allowed_sum += allowed_calls
            total_blocked_sum += blocked_calls
            allowed_pct = round((allowed_calls / total_calls) * 100, 2) if total_calls else 0.0
            blocked_pct = round((blocked_calls / total_calls) * 100, 2) if total_calls else 0.0
            data.append(
                {
                    "client": row["client"],
                    "total_calls": total_calls,
                    "allowed_calls": allowed_calls,
                    "blocked_calls": blocked_calls,
                    "allowed_pct": allowed_pct,
                    "blocked_pct": blocked_pct,
                }
            )

        summary_total_pct_base = total_calls_sum if total_calls_sum else 1
        summary = {
            "total_calls": total_calls_sum,
            "allowed_calls": total_allowed_sum,
            "blocked_calls": total_blocked_sum,
            "allowed_pct": round((total_allowed_sum / summary_total_pct_base) * 100, 2),
            "blocked_pct": round((total_blocked_sum / summary_total_pct_base) * 100, 2),
        }
        return data, summary
