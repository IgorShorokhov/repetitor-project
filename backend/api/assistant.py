"""REST API endpoints for AI Assistant chat and configuration."""

from backend.router import JsonResponse, RequestContext, Router
from backend.services.assistant_service import AssistantService


def register_assistant_routes(router: Router, service: AssistantService) -> None:
    def get_settings(ctx: RequestContext) -> JsonResponse:
        student_name = ctx.query.get("student_name", "Ученик")
        page_context = ctx.query.get("page_context", "")
        return JsonResponse(200, service.get_public_settings(student_name=student_name, page_context=page_context))

    def update_settings(ctx: RequestContext) -> JsonResponse:
        updated = service.update_settings(ctx.read_json())
        return JsonResponse(200, updated)

    def check_connection(ctx: RequestContext) -> JsonResponse:
        return JsonResponse(200, service.check_connection())

    def list_messages(ctx: RequestContext) -> JsonResponse:
        student_name = ctx.query.get("student_name", "Иван Петров")
        items = service.list_messages(student_name)
        return JsonResponse(200, {"items": items})

    def post_message(ctx: RequestContext) -> JsonResponse:
        result = service.send_message(ctx.read_json())
        return JsonResponse(201, result)

    def clear_messages(ctx: RequestContext) -> JsonResponse:
        student_name = ctx.query.get("student_name", "Иван Петров")
        service.clear_messages(student_name)
        return JsonResponse(200, {"cleared": True})

    router.get("/api/v1/assistant/settings", get_settings)
    router.patch("/api/v1/assistant/settings", update_settings)
    router.post("/api/v1/assistant/settings/check", check_connection)
    router.get("/api/v1/assistant/messages", list_messages)
    router.post("/api/v1/assistant/messages", post_message)
    router.delete("/api/v1/assistant/messages", clear_messages)
