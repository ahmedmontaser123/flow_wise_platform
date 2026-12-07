from typing import Any

from helpers.normalization import (
    empty,
    flat_strings,
    is_pair,
    lower_keys,
    norm,
    pair,
)


# ============================================================
# 6. SKILL EVIDENCE
# ============================================================

def normalize_skill_specs(skill_specs: Any) -> list[tuple[Any, bool]]:
    """Normalize supported job skill formats into (skill, required) pairs."""
    output = []

    if not isinstance(skill_specs, list):
        return output

    for spec in skill_specs:
        if is_pair(spec):
            value, required = pair(spec)
        elif isinstance(spec, dict):
            item = lower_keys(spec)
            value = item.get("name", item.get("skill", item.get("value")))
            required = bool(item.get("required", False))
        elif isinstance(spec, str):
            value = spec
            required = False
        else:
            continue

        if not empty(value):
            output.append((value, bool(required)))

    return output


def tokenize_skill(value: Any) -> set[str]:
    """Clean a value with spaCy, then return its normalized tokens."""
    cleaned = norm(value)
    return set(cleaned.split()) if cleaned else set()


def token_match(skill: Any, candidate_tokens: set[str]) -> bool:
    """Return True only when every token in the skill is present."""
    skill_tokens = tokenize_skill(skill)
    return bool(skill_tokens) and skill_tokens.issubset(candidate_tokens)


def search_skills(
    job: dict[str, Any],
    cv: dict[str, Any],
    cv_text: str | None,
) -> list[dict[str, Any]]:
    """
    Find skill evidence using two ordered search stages.

    Stage 1: Search each structured item in cv['skills'] independently.
    Stage 2: If not found there, search the cleaned/tokenized cv_text
             explicitly passed to run_ats().

    cv_text is never reconstructed from the CV JSON for this search.
    No aliases, variants, semantic matching, or exact-phrase matching.
    Every token of the requested skill must be present.

    Skill evidence is informational and does not affect the rules score.
    """
    job = lower_keys(job)
    cv = lower_keys(cv)

    specs = normalize_skill_specs(job.get("skills", []))
    if not specs:
        return []

    # Stage 1 preparation: clean/tokenize each structured skill separately.
    structured_skills = flat_strings(cv.get("skills", []))
    structured_candidates = []

    for original_skill in structured_skills:
        candidate_tokens = tokenize_skill(original_skill)
        if candidate_tokens:
            structured_candidates.append((original_skill, candidate_tokens))

    # Stage 2 preparation: clean the original supplied CV text with spaCy,
    # then tokenize it once. None/empty means there is no text fallback.
    full_text_tokens = tokenize_skill(cv_text) if isinstance(cv_text, str) else set()

    results = []

    for value, required in specs:
        names = value if isinstance(value, (list, tuple)) else [value]
        names = [
            str(name).strip()
            for name in names
            if not empty(name) and norm(name)
        ]

        if not names:
            continue

        result = {
            "skill": " / ".join(names),
            "required": required,
            "status": "not_found",
            "match_type": "not_found",
            "evidence": None,
        }

        # 1. Structured skills: all requested tokens must exist
        #    inside the same structured skill entry.
        structured_hit = None

        for name in names:
            for original_skill, candidate_tokens in structured_candidates:
                if token_match(name, candidate_tokens):
                    structured_hit = original_skill
                    break
            if structured_hit:
                break

        if structured_hit:
            result.update(
                status="found",
                match_type="structured_token",
                evidence=structured_hit,
            )
            results.append(result)
            continue

        # 2. Fallback: search the explicitly supplied CV text tokens.
        text_hit = next(
            (
                name
                for name in names
                if token_match(name, full_text_tokens)
            ),
            None,
        )

        if text_hit:
            result.update(
                status="found",
                match_type="text_token",
                evidence=text_hit,
            )

        results.append(result)

    return results
