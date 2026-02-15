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

