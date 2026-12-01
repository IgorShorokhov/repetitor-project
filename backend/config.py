"""Application configuration loaded from environment variables with sensible defaults."""

from dataclasses import dataclass
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    base_dir: Path
    frontend_dir: Path
    storage_dir: Path
    db_path: Path
    archives_dir: Path
    submissions_dir: Path
    host: str
    port: int
    max_upload_bytes: int


def get_config() -> Config:
    storage_dir = Path(os.environ.get("REPETITOR_STORAGE_DIR", str(BASE_DIR / "storage"))).resolve()
    db_path = Path(os.environ.get("REPETITOR_DB_PATH", str(storage_dir / "app.db"))).resolve()
    archives_dir = storage_dir / "uploads" / "archives"
    submissions_dir = storage_dir / "uploads" / "submissions"
    return Config(
        base_dir=BASE_DIR,
        frontend_dir=BASE_DIR / "frontend",
        storage_dir=storage_dir,
        db_path=db_path,
        archives_dir=archives_dir,
        submissions_dir=submissions_dir,
        host=os.environ.get("REPETITOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("REPETITOR_PORT", "8080")),
        max_upload_bytes=int(os.environ.get("REPETITOR_MAX_UPLOAD_MB", "25")) * 1024 * 1024,
    )
