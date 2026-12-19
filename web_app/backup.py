"""PostgreSQL database backup utility using pg_dump."""

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from database import get_db_config


BACKUP_DIR = Path(__file__).resolve().parent.parent / "backups"


def create_backup():
    """Create a timestamped SQL dump in backups/. Returns (success, message, filename)."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if not shutil.which("pg_dump"):
        return False, "Утиліту pg_dump не знайдено у PATH.", None

    cfg = get_db_config()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"autocare_backup_{timestamp}.sql"
    target = BACKUP_DIR / filename

    env = os.environ.copy()
    env["PGPASSWORD"] = cfg["password"]

    cmd = [
        "pg_dump",
        "-h", cfg["host"],
        "-p", str(cfg["port"]),
        "-U", cfg["user"],
        "-d", cfg["database"],
        "--clean",
        "--if-exists",
        "-f", str(target),
    ]
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            return False, result.stderr.strip() or "Помилка виконання pg_dump", None
        size_kb = target.stat().st_size / 1024
        return True, f"Резервну копію створено ({size_kb:.1f} КБ): {filename}", filename
    except Exception as exc:
        return False, str(exc), None


def list_backups():
    """Return metadata for existing SQL backups sorted newest first."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(BACKUP_DIR.glob("*.sql"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        files.append({
            "name": p.name,
            "size_kb": round(st.st_size / 1024, 1),
            "created_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })
    return files
