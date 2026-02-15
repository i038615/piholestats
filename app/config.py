from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("PIHOLE_DB_PATH", "/etc/pihole/pihole-FTL.db")
    snapshot_path: str = os.getenv(
        "PIHOLESTATS_SNAPSHOT_PATH",
        "/tmp/piholestats/pihole-FTL-copy.db",
    )
    refresh_seconds: int = int(os.getenv("PIHOLESTATS_REFRESH_SECONDS", "15"))
    host: str = os.getenv("PIHOLESTATS_HOST", "127.0.0.1")
    port: int = int(os.getenv("PIHOLESTATS_PORT", "8088"))

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parent.parent

