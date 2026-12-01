"""REST API endpoints for lessons and Telemost links."""

from backend.router import JsonResponse, RequestContext, Router
from backend.services.lesson_service import LessonService
from backend.utils.validators import parse_positive_int


def register_lesson_routes(router: Router, service: LessonService) -> None:
    def list_lessons(ctx: RequestContext) -> JsonResponse:
        return JsonResponse(200, service.list_lessons())

    def create_lesson(ctx: RequestContext) -> JsonResponse:
        created = service.create_lesson(ctx.read_json())
        return JsonResponse(201, created)

    def update_lesson(ctx: RequestContext) -> JsonResponse:
        lesson_id = parse_positive_int(ctx.path_params.get("id"), "ID занятия", minimum=1, maximum=10_000_000)
        updated = service.update_lesson(lesson_id, ctx.read_json())
        return JsonResponse(200, updated)

    def delete_lesson(ctx: RequestContext) -> JsonResponse:
        lesson_id = parse_positive_int(ctx.path_params.get("id"), "ID занятия", minimum=1, maximum=10_000_000)
        service.delete_lesson(lesson_id)
        return JsonResponse(200, {"deleted": True, "id": lesson_id})

    router.get("/api/v1/lessons", list_lessons)
    router.post("/api/v1/lessons", create_lesson)
    router.patch("/api/v1/lessons/{id}", update_lesson)
    router.delete("/api/v1/lessons/{id}", delete_lesson)
