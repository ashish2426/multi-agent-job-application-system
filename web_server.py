"""Bespoke ASGI web server (Starlette + Uvicorn) for the 3D Multi-Agent Job Studio."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from src.agents.skill_catalog import extract_skills_from_text
from src.config.settings import build_settings, get_settings
from src.database.repository import VALID_APPLICATION_STATUSES, JobApplicationRepository
from src.models.schemas import ApplicationStatus, CandidateProfile, JobTargetInput
from src.services.pipeline_service import ApplicationPipelineService
from src.utils.pdf_parser import extract_text_from_upload
from src.utils.privacy import mask_email

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"


def _get_repo(request: Request) -> JobApplicationRepository:
    override_repo = getattr(request.app.state, "repository", None)
    if override_repo is not None:
        return override_repo
    settings = get_settings()
    return JobApplicationRepository(settings.resolved_database_path)


def _serialize_application(app_record) -> dict[str, Any]:
    return app_record.model_dump(mode="json")


async def index_page(request: Request) -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


async def api_status(request: Request) -> JSONResponse:
    settings = build_settings()
    repo = _get_repo(request)
    counts = repo.get_status_counts()
    return JSONResponse(
        {
            "llm_mock_mode": settings.is_llm_mock_mode,
            "llm_model": "Deterministic Mock Engine" if settings.is_llm_mock_mode else settings.openai_model,
            "search_provider": settings.active_search_provider,
            "mask_pii_default": settings.mask_pii_for_llm,
            "use_mock_default": settings.use_mock_mode,
            "notices": settings.missing_credentials_notice(),
            "status_counts": counts,
            "total_applications": sum(counts.values()),
            "valid_statuses": sorted(VALID_APPLICATION_STATUSES),
        }
    )


async def api_list_candidates(request: Request) -> JSONResponse:
    repo = _get_repo(request)
    candidates = repo.list_candidates()
    payload = [
        {
            **cand.model_dump(mode="json"),
            "masked_email": mask_email(cand.email),
        }
        for cand in candidates
    ]
    return JSONResponse({"candidates": payload})


async def api_upload_resume(request: Request) -> JSONResponse:
    try:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            return JSONResponse({"error": "No resume file provided."}, status_code=400)
        raw_bytes = await upload.read()
        filename = getattr(upload, "filename", "resume.pdf") or "resume.pdf"
        parsed = extract_text_from_upload(filename, raw_bytes)
        return JSONResponse(
            {
                "filename": filename,
                "text": parsed.text,
                "page_count": parsed.page_count,
                "detected_skills": parsed.detected_skills,
            }
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"error": f"Failed to parse uploaded file: {exc}"}, status_code=500)


async def api_run_pipeline(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    cand_raw = body.get("candidate") or {}
    job_raw = body.get("job_target") or {}
    options = body.get("options") or {}

    try:
        skills_val = cand_raw.get("skills", [])
        if isinstance(skills_val, str):
            skills_list = [s.strip() for s in skills_val.split(",") if s.strip()]
        else:
            skills_list = list(skills_val)

        resume_text = (cand_raw.get("resume_text") or "").strip()
        if not skills_list and resume_text:
            skills_list = extract_skills_from_text(resume_text)

        candidate = CandidateProfile(
            id=cand_raw.get("id") or None,
            full_name=cand_raw.get("full_name", ""),
            email=cand_raw.get("email") or None,
            location=cand_raw.get("location") or None,
            headline=cand_raw.get("headline") or "",
            years_experience=float(cand_raw.get("years_experience") or 0.0),
            skills=skills_list,
            resume_text=resume_text,
            resume_filename=cand_raw.get("resume_filename") or None,
        )

        job_target = JobTargetInput(
            company_name=job_raw.get("company_name", ""),
            job_title=job_raw.get("job_title", ""),
            job_url=job_raw.get("job_url") or None,
            location=job_raw.get("location") or None,
            job_description=job_raw.get("job_description") or "",
        )
    except (ValidationError, ValueError, TypeError) as exc:
        return JSONResponse({"error": f"Validation error: {exc}"}, status_code=422)

    force_mock = bool(options.get("force_mock", False))
    mask_pii = bool(options.get("mask_pii", True))
    tone = str(options.get("tone") or "professional")
    max_revisions = max(0, min(2, int(options.get("max_revisions", 1))))

    override_settings = getattr(request.app.state, "settings_override", None)
    runtime_settings = override_settings or build_settings(
        use_mock_mode=force_mock,
        mask_pii_for_llm=mask_pii,
    )
    repo = _get_repo(request)
    service = ApplicationPipelineService(settings=runtime_settings, repository=repo)

    output = service.execute_and_persist(
        candidate=candidate,
        job_target=job_target,
        tone=tone,
        max_revisions=max_revisions,
    )
    state = output.state

    if state.get("errors"):
        return JSONResponse(
            {
                "error": "; ".join(state["errors"]),
                "completed_steps": state.get("completed_steps", []),
                "warnings": state.get("warnings", []),
            },
            status_code=500,
        )

    return JSONResponse(
        {
            "run_id": state["run_id"],
            "status": state["status"],
            "completed_steps": state.get("completed_steps", []),
            "pii_redacted_types": state.get("pii_redacted_types", []),
            "warnings": state.get("warnings", []),
            "research_report": state["research_report"].model_dump(mode="json"),
            "match_result": state["match_result"].model_dump(mode="json"),
            "generated_documents": state["generated_documents"].model_dump(mode="json"),
            "validation_result": state["validation_result"].model_dump(mode="json"),
            "candidate": output.candidate.model_dump(mode="json"),
            "application": _serialize_application(output.application) if output.application else None,
        }
    )


async def api_list_applications(request: Request) -> JSONResponse:
    repo = _get_repo(request)
    status_param = request.query_params.get("status")
    status_filter: ApplicationStatus | None = None
    if status_param and status_param != "All":
        if status_param not in VALID_APPLICATION_STATUSES:
            return JSONResponse({"error": "Invalid status filter."}, status_code=400)
        status_filter = status_param  # type: ignore[assignment]

    apps = repo.list_applications(status=status_filter)
    counts = repo.get_status_counts()
    return JSONResponse(
        {
            "applications": [_serialize_application(a) for a in apps],
            "status_counts": counts,
        }
    )


async def api_get_application(request: Request) -> JSONResponse:
    repo = _get_repo(request)
    app_id = int(request.path_params["app_id"])
    app_record = repo.get_application(app_id)
    if app_record is None:
        return JSONResponse({"error": "Application not found."}, status_code=404)
    job = repo.get_job_posting(app_record.job_id)
    return JSONResponse(
        {
            "application": _serialize_application(app_record),
            "research_report": job.research_report.model_dump(mode="json")
            if job and job.research_report
            else None,
        }
    )


async def api_update_application(request: Request) -> JSONResponse:
    repo = _get_repo(request)
    app_id = int(request.path_params["app_id"])
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body."}, status_code=400)

    new_status = body.get("status")
    notes = body.get("notes")
    try:
        updated = repo.update_application_status(app_id, new_status, notes=notes)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    if updated is None:
        return JSONResponse({"error": "Application not found."}, status_code=404)
    return JSONResponse({"application": _serialize_application(updated)})


async def api_delete_application(request: Request) -> JSONResponse:
    repo = _get_repo(request)
    app_id = int(request.path_params["app_id"])
    deleted = repo.delete_application(app_id)
    if not deleted:
        return JSONResponse({"error": "Application not found."}, status_code=404)
    return JSONResponse({"deleted": True, "id": app_id})


def create_app(
    repository: JobApplicationRepository | None = None,
    settings_override: Any = None,
) -> Starlette:
    """Create the Starlette ASGI application."""
    FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
    routes = [
        Route("/", index_page, methods=["GET"]),
        Route("/api/status", api_status, methods=["GET"]),
        Route("/api/candidates", api_list_candidates, methods=["GET"]),
        Route("/api/upload-resume", api_upload_resume, methods=["POST"]),
        Route("/api/pipeline/run", api_run_pipeline, methods=["POST"]),
        Route("/api/applications", api_list_applications, methods=["GET"]),
        Route("/api/applications/{app_id:int}", api_get_application, methods=["GET"]),
        Route("/api/applications/{app_id:int}", api_update_application, methods=["PATCH"]),
        Route("/api/applications/{app_id:int}", api_delete_application, methods=["DELETE"]),
        Mount("/static", app=StaticFiles(directory=str(FRONTEND_DIR)), name="static"),
    ]
    app = Starlette(routes=routes)
    app.state.repository = repository
    app.state.settings_override = settings_override
    return app


app = create_app()
