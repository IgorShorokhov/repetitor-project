"""REST API endpoints for practice exams (ОГЭ/ЕГЭ/Проверочная), questions, and attempts."""

from backend.router import JsonResponse, RequestContext, Router
from backend.services.exam_service import ExamService
from backend.utils.validators import parse_positive_int


def register_exam_routes(router: Router, service: ExamService) -> None:
    def list_variants(ctx: RequestContext) -> JsonResponse:
        role = ctx.query.get("role", "student")
        exam_type = ctx.query.get("exam_type")
        items = service.list_variants(role=role, exam_type=exam_type)
        return JsonResponse(200, {"items": items})

    def get_variant(ctx: RequestContext) -> JsonResponse:
        variant_id = parse_positive_int(ctx.path_params.get("id"), "ID варианта", minimum=1, maximum=10_000_000)
        role = ctx.query.get("role", "student")
        detail = service.get_variant_detail(variant_id, role=role)
        return JsonResponse(200, detail)

    def create_variant(ctx: RequestContext) -> JsonResponse:
        created = service.create_variant(ctx.read_json())
        return JsonResponse(201, created)

    def update_variant(ctx: RequestContext) -> JsonResponse:
        variant_id = parse_positive_int(ctx.path_params.get("id"), "ID варианта", minimum=1, maximum=10_000_000)
        updated = service.update_variant(variant_id, ctx.read_json())
        return JsonResponse(200, updated)

    def delete_variant(ctx: RequestContext) -> JsonResponse:
        variant_id = parse_positive_int(ctx.path_params.get("id"), "ID варианта", minimum=1, maximum=10_000_000)
        service.delete_variant(variant_id)
        return JsonResponse(200, {"deleted": True, "id": variant_id})

    def add_question(ctx: RequestContext) -> JsonResponse:
        variant_id = parse_positive_int(ctx.path_params.get("id"), "ID варианта", minimum=1, maximum=10_000_000)
        created = service.add_question(variant_id, ctx.read_json())
        return JsonResponse(201, created)

    def update_question(ctx: RequestContext) -> JsonResponse:
        question_id = parse_positive_int(ctx.path_params.get("id"), "ID задания", minimum=1, maximum=10_000_000)
        updated = service.update_question(question_id, ctx.read_json())
        return JsonResponse(200, updated)

    def delete_question(ctx: RequestContext) -> JsonResponse:
        question_id = parse_positive_int(ctx.path_params.get("id"), "ID задания", minimum=1, maximum=10_000_000)
        service.delete_question(question_id)
        return JsonResponse(200, {"deleted": True, "id": question_id})

    def submit_attempt(ctx: RequestContext) -> JsonResponse:
        variant_id = parse_positive_int(ctx.path_params.get("id"), "ID варианта", minimum=1, maximum=10_000_000)
        result = service.submit_attempt(variant_id, ctx.read_json())
        return JsonResponse(201, result)

    def list_attempts(ctx: RequestContext) -> JsonResponse:
        variant_id = None
        if ctx.query.get("variant_id"):
            variant_id = parse_positive_int(ctx.query["variant_id"], "ID варианта", minimum=1, maximum=10_000_000)
        items = service.list_attempts(
            variant_id=variant_id,
            student_name=ctx.query.get("student_name"),
        )
        return JsonResponse(200, {"items": items})

    def review_attempt(ctx: RequestContext) -> JsonResponse:
        attempt_id = parse_positive_int(ctx.path_params.get("id"), "ID попытки", minimum=1, maximum=10_000_000)
        updated = service.review_attempt(attempt_id, ctx.read_json())
        return JsonResponse(200, updated)

    router.get("/api/v1/exams", list_variants)
    router.get("/api/v1/exams/{id}", get_variant)
    router.post("/api/v1/exams", create_variant)
    router.patch("/api/v1/exams/{id}", update_variant)
    router.delete("/api/v1/exams/{id}", delete_variant)
    router.post("/api/v1/exams/{id}/questions", add_question)
    router.patch("/api/v1/questions/{id}", update_question)
    router.delete("/api/v1/questions/{id}", delete_question)
    router.post("/api/v1/exams/{id}/attempts", submit_attempt)
    router.get("/api/v1/attempts", list_attempts)
    router.patch("/api/v1/attempts/{id}/review", review_attempt)
