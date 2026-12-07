import json
import logging
import math
import os
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from helpers import get_settings
from helpers.ats_cv_loader import ATSInputError, extract_cv_text
from helpers.extract_unmatched import extract_unmatched
from models.db.connection_database import SessionLocal, engine
from models.db.flow_wise.schema import Application, Job
from schema.candidate_schema import CandidateSnapshot


logger = logging.getLogger(__name__)


def _enum_value(value: Any) -> str | None:
    if value is None:
        return None
    return getattr(value, "value", str(value))


def prepare_candidate_input(
    application: Application,
    cv_text: str | None = None,
) -> tuple[dict[str, Any], str]:
    if application.candidate_snapshot is None:
        raise ATSInputError("Application candidate snapshot is missing")

    snapshot = CandidateSnapshot.model_validate(application.candidate_snapshot)
    candidate = snapshot.model_dump(mode="json")

    education = candidate.get("education", [])
    for item in education:
        if "University" in item:
            item["university"] = item.pop("University")

    candidate["full_name"] = snapshot.full_name
    candidate["name"] = snapshot.full_name
    candidate["email"] = snapshot.email
    candidate["skills"] = list(snapshot.skills)

    if application.cv_file is None:
        raise ATSInputError("Application CV file is missing")

    cv_text = cv_text or ""
    return candidate, cv_text


def prepare_job_input(application: Application) -> dict[str, Any]:
    job = application.job
    if job is None:
        raise ATSInputError("Application job is missing")

    job_requirements = list(application.job.requirements or [])
    if len(job_requirements) > 1:
        raise ATSInputError("Application job has multiple JobRequirement records")

    from services.job_requirement_service import DEFAULT_SCHEMA

    if job_requirements:
        schema = job_requirements[0].schema_definition
    else:
        schema = DEFAULT_SCHEMA.model_dump(mode="json")

    job_data: dict[str, Any] = {
        "title": job.title,
        "description": job.description,
        "skills": list(schema.get("skills", [])),
    }

    if schema.get("location_required") is True:
        location = getattr(job, "location", None)
        if isinstance(location, str) and location.strip():
            job_data["location"] = (location.strip(), True)
        else:
            logger.info(
                "LOCATION CRITERION SKIPPED | application_id=%s | "
                "reason=job location unavailable",
                application.id,
            )

    if schema.get("experience_level_required") is True:
        job_experience = _enum_value(job.experience_level)
        if isinstance(job_experience, str) and job_experience.strip():
            job_data["experience_level"] = (job_experience, True)

    education = schema.get("education", [])
    if education:
        job_data["education"] = education

    return job_data


def _validate_score(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ATSInputError(f"{name} is not numeric")

    score = float(value)
    if not math.isfinite(score) or not 0.0 <= score <= 100.0:
        raise ATSInputError(f"{name} is outside 0-100")

    return score


def normalize_rule_score(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ATSInputError("Rule-based score is not numeric")

    score = float(value)
    if not math.isfinite(score):
        raise ATSInputError("Rule-based score is not finite")

    if 0.0 <= score <= 1.0:
        score *= 100.0

    if not 0.0 <= score <= 100.0:
        raise ATSInputError("Rule-based score is outside 0-100")

    return score


def calculate_final_ats_score(
    rule_based_score: float,
    llm_score: float,
) -> float:
    rule_score = _validate_score(rule_based_score, "Rule-based score")
    llm_value = _validate_score(llm_score, "LLM score")
    final_score = rule_score * 0.30 + llm_value * 0.70

    if not math.isfinite(final_score) or not 0.0 <= final_score <= 100.0:
        raise ATSInputError("Final ATS score is outside 0-100")

    return final_score


def build_score_breakdown(
    rule_result: dict[str, Any],
    llm_result: dict[str, Any],
    rule_score: float,
    llm_score: float,
    final_score: float,
) -> dict[str, Any]:
    breakdown = {
        "rule_based": {
            "score": rule_score,
            "result": rule_result,
        },
        "llm": {
            "score": llm_score,
            "recommendation": llm_result.get("recommendation"),
            "evaluation": llm_result,
        },
        "combined": {
            "score": final_score,
            "weights": {
                "rule_based": 0.30,
                "llm": 0.70,
            },
        },
    }

    try:
        json.dumps(breakdown, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ATSInputError("ATS score breakdown is not JSON serializable") from exc

    return breakdown


async def _load_scoring_inputs(
    application_id: int,
) -> tuple[str, dict[str, Any], dict[str, Any], str, dict[str, Any], str, str, str]:
    async with SessionLocal() as session:
        application = await session.get(
            Application,
            application_id,
            options=[
                selectinload(Application.job).selectinload(Job.requirements),
                selectinload(Application.cv_file),
            ],
        )
        if application is None:
            raise ATSInputError("Application was not found")

        if application.ats_score is not None and application.score_breakdown is not None:
            return "completed", {}, {}, "", {}, "", "", ""

        candidate, _ = prepare_candidate_input(application)
        job_data = prepare_job_input(application)

        candidate_snapshot = application.candidate_snapshot
        candidate_experience = (
            candidate_snapshot.get("experience_level")
            if candidate_snapshot
            else None
        )
        if (
            application.job.requirements
            and application.job.requirements[0].schema_definition.get(
                "experience_level_required"
            )
            is True
        ):
            job_experience = _enum_value(application.job.experience_level)
            if (
                isinstance(candidate_experience, str)
                and candidate_experience.strip()
                and isinstance(job_experience, str)
                and job_experience.strip()
            ):
                job_data["experience_level"] = (job_experience, True)
                candidate["experience_level"] = candidate_experience
            else:
                logger.info(
                    "ATS EXPERIENCE CRITERION SKIPPED | application_id=%s | "
                    "reason=candidate or job experience unavailable",
                    application_id,
                )

        schema = (
            application.job.requirements[0].schema_definition
            if application.job.requirements
            else {}
        )
        job_description = application.job.description
        requirements = str(schema.get("requirements", "") or "")
        responsibilities = str(schema.get("responsibilities", "") or "")
        cv_file_path = application.cv_file.file_path if application.cv_file else ""

    return (
        "ready",
        candidate,
        job_data,
        cv_file_path,
        schema,
        job_description,
        requirements,
        responsibilities,
    )


async def score_application_background(application_id: int) -> None:
    lock_acquired = False
    try:
        async with engine.connect() as lock_connection:
            lock_connection = await lock_connection.execution_options(
                                isolation_level="AUTOCOMMIT"
                            )
            result = await lock_connection.execute(
                text("SELECT pg_try_advisory_lock(:application_id)"),
                {"application_id": application_id},
            )
            lock_acquired = bool(result.scalar_one())
            if not lock_acquired:
                logger.info(
                    "ATS SCORING SKIPPED | application_id=%s | "
                    "reason=another task owns the advisory lock",
                    application_id,
                )
                return
            try:
                logger.info(
                    "ATS SCORING STARTED | application_id=%s",
                    application_id,
                )

                inputs = await _load_scoring_inputs(application_id)
                status, candidate, job_data, cv_file_path, schema, job_description, requirements, responsibilities = inputs
                if status == "completed":
                    logger.info(
                        "ATS SCORING SKIPPED | application_id=%s | "
                        "reason=complete scoring results already exist",
                        application_id,
                    )
                    return

                cv_text = await run_in_threadpool(
                    extract_cv_text,
                    cv_file_path,
                )
                candidate["cv_text"] = cv_text

                from services.ats_service import run_ats

                rule_result = await run_in_threadpool(
                    run_ats,
                    job_data,
                    candidate,
                    None,
                    cv_text,
                )

                rule_score = normalize_rule_score(
                    rule_result["scores"]["final"]
                )
                logger.info(
                    "RULE-BASED SCORING COMPLETED | application_id=%s | "
                    "score=%s",
                    application_id,
                    rule_score,
                )

                unmatched = extract_unmatched(rule_result)
                llm_ats_input = {
                    "rule_based": rule_result,
                    "unmatched": unmatched,
                }

                settings = get_settings()
                if not settings.GROQ_API_KEY:
                    raise ATSInputError("GROQ_API_KEY is not configured")
                os.environ.setdefault(
                    "GROQ_API_KEY",
                    settings.GROQ_API_KEY,
                )

                from services.llm_evaluation_service import evaluate_candidate

                llm_result = await run_in_threadpool(
                    evaluate_candidate,
                    cv_text,
                    job_description,
                    requirements,
                    responsibilities,
                    llm_ats_input,
                )

                llm_score = _validate_score(
                    llm_result.get("overall_score"),
                    "LLM score",
                )
                recommendation = llm_result.get("recommendation")
                if recommendation not in {
                    "strong_match",
                    "potential_match",
                    "weak_match",
                }:
                    raise ATSInputError("Invalid LLM recommendation")

                logger.info(
                    "LLM SCORING COMPLETED | application_id=%s | "
                    "score=%s",
                    application_id,
                    llm_score,
                )

                final_score = calculate_final_ats_score(
                    rule_score,
                    llm_score,
                )
                logger.info(
                    "FINAL ATS SCORE CALCULATED | application_id=%s | "
                    "score=%s",
                    application_id,
                    final_score,
                )

                breakdown = build_score_breakdown(
                    rule_result,
                    llm_result,
                    rule_score,
                    llm_score,
                    final_score,
                )

                async with SessionLocal() as session:
                    try:
                        application = await session.get(Application, application_id)
                        if application is None:
                            raise ATSInputError("Application was not found")
                        application.ats_score = final_score
                        application.score_breakdown = breakdown
                        await session.commit()
                    except Exception:
                        await session.rollback()
                        raise

                logger.info(
                    "ATS SCORING COMPLETED | application_id=%s",
                    application_id,
                )
            except Exception as exc:
                logger.exception(
                    "ATS SCORING FAILED | application_id=%s | error=%s",
                    application_id,
                    str(exc),
                )
                raise
            finally:
                if lock_acquired:
                    try:
                        await lock_connection.execute(
                            text("SELECT pg_advisory_unlock(:application_id)"),
                            {"application_id": application_id},
                        )
                    except Exception:
                        logger.exception(
                            "ATS ADVISORY LOCK RELEASE FAILED | "
                            "application_id=%s",
                            application_id,
                        )
    except Exception as exc:
        logger.exception(
            "ATS SCORING FAILED | application_id=%s | error=%s",
            application_id,
            str(exc),
        )
