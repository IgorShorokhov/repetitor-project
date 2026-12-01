"""REST API endpoints for homeworks and student submissions."""

import mimetypes

from backend.router import FileResponse, JsonResponse, RequestContext, Router
from backend.services.homework_service import HomeworkService
from backend.utils.validators import parse_positive_int


def register_homework_routes(router: Router, service: HomeworkService) -> None:
    def list_homeworks(ctx: RequestContext) -> JsonResponse:
        data = service.list_homeworks(student_name=ctx.query.get("student_name"))
        return JsonResponse(200, data)

    def create_homework(ctx: RequestContext) -> JsonResponse:
        created = service.create_homework(ctx.read_json())
        return JsonResponse(201, created)

    def update_homework(ctx: RequestContext) -> JsonResponse:
        hw_id = parse_positive_int(ctx.path_params.get("id"), "ID задания", minimum=1, maximum=10_000_000)
        updated = service.update_homework(hw_id, ctx.read_json())
        return JsonResponse(200, updated)

    def delete_homework(ctx: RequestContext) -> JsonResponse:
        hw_id = parse_positive_int(ctx.path_params.get("id"), "ID задания", minimum=1, maximum=10_000_000)
        service.delete_homework(hw_id)
        return JsonResponse(200, {"deleted": True, "id": hw_id})

    def submit_homework(ctx: RequestContext) -> JsonResponse:
        hw_id = parse_positive_int(ctx.path_params.get("id"), "ID задания", minimum=1, maximum=10_000_000)
        content_type = ctx.headers.get("content-type", "")
        if "multipart/form-data" in content_type.lower():
            fields, files_map = ctx.read_multipart_all()
            uploaded_list = list(files_map.get("files", [])) + list(files_map.get("file", []))
        else:
            raw = ctx.read_json()
            fields = {k: str(v) for k, v in raw.items() if v is not None}
            uploaded_list = []
        submission = service.submit_homework(hw_id, fields, uploaded_list)
        return JsonResponse(201, submission)

    def list_submissions(ctx: RequestContext) -> JsonResponse:
        hw_id = None
        if ctx.query.get("homework_id"):
            hw_id = parse_positive_int(ctx.query["homework_id"], "ID задания", minimum=1, maximum=10_000_000)
        items = service.list_submissions(
            homework_id=hw_id,
            student_name=ctx.query.get("student_name"),
            status=ctx.query.get("status"),
        )
        return JsonResponse(200, {"items": items})

    def review_submission(ctx: RequestContext) -> JsonResponse:
        sub_id = parse_positive_int(ctx.path_params.get("id"), "ID ответа", minimum=1, maximum=10_000_000)
        updated = service.review_submission(sub_id, ctx.read_json())
        return JsonResponse(200, updated)

    def generate_ai_review_draft(ctx: RequestContext) -> JsonResponse:
        sub_id = parse_positive_int(ctx.path_params.get("id"), "ID ответа", minimum=1, maximum=10_000_000)
        updated = service.generate_ai_review_draft(sub_id)
        return JsonResponse(200, updated)

    def serve_submission_file(ctx: RequestContext) -> FileResponse:
        sub_id = parse_positive_int(ctx.path_params.get("id"), "ID ответа", minimum=1, maximum=10_000_000)
        index = 0
        if "index" in ctx.path_params:
            index = parse_positive_int(ctx.path_params["index"], "Индекс файла", minimum=0, maximum=100)
        info = service.get_submission_file(sub_id, index=index)
        guessed, _ = mimetypes.guess_type(info["file_name"])
        inline = ctx.query.get("download") != "1"
        return FileResponse(
            file_path=info["disk_path"],
            download_name=info["file_name"],
            content_type=guessed or "application/octet-stream",
            inline=inline,
        )

    router.get("/api/v1/homeworks", list_homeworks)
    router.post("/api/v1/homeworks", create_homework)
    router.patch("/api/v1/homeworks/{id}", update_homework)
    router.delete("/api/v1/homeworks/{id}", delete_homework)
    router.post("/api/v1/homeworks/{id}/submissions", submit_homework)
    router.get("/api/v1/submissions", list_submissions)
    router.patch("/api/v1/submissions/{id}/review", review_submission)
    router.post("/api/v1/submissions/{id}/ai-draft", generate_ai_review_draft)
    router.get("/api/v1/files/submissions/{id}", serve_submission_file)
    router.get("/api/v1/files/submissions/{id}/{index}", serve_submission_file)
