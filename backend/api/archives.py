"""REST API endpoints for PDF lesson archives."""

from backend.router import FileResponse, JsonResponse, RequestContext, Router
from backend.services.archive_service import ArchiveService
from backend.utils.validators import parse_positive_int


def register_archive_routes(router: Router, service: ArchiveService) -> None:
    def list_archives(ctx: RequestContext) -> JsonResponse:
        items = service.list_archives(
            subject=ctx.query.get("subject"),
            query=ctx.query.get("q"),
        )
        return JsonResponse(200, {"items": items})

    def create_archive(ctx: RequestContext) -> JsonResponse:
        fields, files = ctx.read_multipart()
        uploaded = files.get("file")
        created = service.create_archive(fields, uploaded)
        return JsonResponse(201, created)

    def update_archive(ctx: RequestContext) -> JsonResponse:
        archive_id = parse_positive_int(ctx.path_params.get("id"), "ID архива", minimum=1, maximum=10_000_000)
        content_type = ctx.headers.get("content-type", "")
        if "multipart/form-data" in content_type.lower():
            fields, files = ctx.read_multipart()
            uploaded = files.get("file")
        else:
            fields = ctx.read_json()
            uploaded = None
        updated = service.update_archive(archive_id, fields, uploaded)
        return JsonResponse(200, updated)

    def delete_archive(ctx: RequestContext) -> JsonResponse:
        archive_id = parse_positive_int(ctx.path_params.get("id"), "ID архива", minimum=1, maximum=10_000_000)
        service.delete_archive(archive_id)
        return JsonResponse(200, {"deleted": True, "id": archive_id})

    def serve_archive_pdf(ctx: RequestContext) -> FileResponse:
        archive_id = parse_positive_int(ctx.path_params.get("id"), "ID архива", minimum=1, maximum=10_000_000)
        info = service.get_archive_file(archive_id)
        inline = ctx.query.get("download") != "1"
        return FileResponse(
            file_path=info["disk_path"],
            download_name=info["file_name"],
            content_type="application/pdf",
            inline=inline,
        )

    router.get("/api/v1/archives", list_archives)
    router.post("/api/v1/archives", create_archive)
    router.patch("/api/v1/archives/{id}", update_archive)
    router.delete("/api/v1/archives/{id}", delete_archive)
    router.get("/api/v1/files/archives/{id}", serve_archive_pdf)
