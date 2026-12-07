"""ATS services.

Exports are lazy so the LLM scoring/schema layer can be imported without
loading spaCy or the rule-based matcher.
"""

from importlib import import_module
from typing import Any

_EXPORTS = {
    "ATS": (".ats_engine", "ATS"),
    "run_ats": (".ats_service", "run_ats"),
    "calculate_rules_score": (".scoring_service", "calculate_rules_score"),
    "summarize_combined_group": (".scoring_service", "summarize_combined_group"),
    "summarize_group": (".scoring_service", "summarize_group"),
    "summarize_skill_group": (".scoring_service", "summarize_skill_group"),
    "normalize_skill_specs": (".skill_matcher", "normalize_skill_specs"),
    "search_skills": (".skill_matcher", "search_skills"),
    "token_match": (".skill_matcher", "token_match"),
    "tokenize_skill": (".skill_matcher", "tokenize_skill"),
    "eval_key": (".structured_matcher", "eval_key"),
    "eval_records": (".structured_matcher", "eval_records"),
    "eval_set": (".structured_matcher", "eval_set"),
    "eval_single": (".structured_matcher", "eval_single"),
    "evaluate": (".structured_matcher", "evaluate"),
    "numeric_score": (".structured_matcher", "numeric_score"),
    "score_value": (".structured_matcher", "score_value"),
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    try:
        module_name, attribute = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(name) from exc

    value = getattr(import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value
