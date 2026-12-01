"""REST API endpoints for student-to-teacher messages."""

from backend.router import JsonResponse, RequestContext, Router
from backend.services.message_service import MessageService
from backend.utils.validators import parse_positive_int


def register_message_routes(router: Router, service: MessageService) -> None:
    def list_messages(ctx: RequestContext) -> JsonResponse:
        role = ctx.query.get("role", "student")
        student_name = ctx.query.get("student_name")
        items = service.list_messages(role=role, student_name=student_name)
        return JsonResponse(200, {"items": items})

    def create_message(ctx: RequestContext) -> JsonResponse:
        created = service.create_student_message(ctx.read_json())
        return JsonResponse(201, created)

    def regenerate_draft(ctx: RequestContext) -> JsonResponse:
        msg_id = parse_positive_int(ctx.path_params.get("id"), "ID сообщения", minimum=1, maximum=10_000_000)
        updated = service.regenerate_ai_draft(msg_id)
        return JsonResponse(200, updated)

    def reply_message(ctx: RequestContext) -> JsonResponse:
        msg_id = parse_positive_int(ctx.path_params.get("id"), "ID сообщения", minimum=1, maximum=10_000_000)
        updated = service.send_teacher_reply(msg_id, ctx.read_json())
        return JsonResponse(200, updated)

    router.get("/api/v1/messages", list_messages)
    router.post("/api/v1/messages", create_message)
    router.post("/api/v1/messages/{id}/draft", regenerate_draft)
    router.patch("/api/v1/messages/{id}/reply", reply_message)
