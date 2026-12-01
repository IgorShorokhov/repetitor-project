"""Health check API endpoint."""

from pathlib import Path

from backend.db.connection import get_connection
from backend.router import JsonResponse, RequestContext, Router


def register_health_routes(router: Router, db_path: Path) -> None:
    def health(ctx: RequestContext) -> JsonResponse:
        with get_connection(db_path) as conn:
            conn.execute("SELECT 1").fetchone()
        return JsonResponse(200, {"status": "ok", "service": "repetitor-studio"})

    router.get("/api/v1/health", health)
