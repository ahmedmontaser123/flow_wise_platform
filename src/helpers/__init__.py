from .config import get_settings,Settings
from .json_utils import extract_json
from .jwt_handler import create_access_token,decode_access_token
from .security import hash_password,verify_password,pwd_context,burn_dummy_verify
from .hr_utils import *
"""Helper utilities for the ATS package.

Exports are lazy so importing a single helper (for example the configuration
constants) does not load spaCy or the rest of the rule-based engine.
"""

from importlib import import_module
from typing import Any

_EXPORTS = {
    "DEFAULT_ORDINALS": (".ats_config", "DEFAULT_ORDINALS"),
    "DEGREES": (".ats_config", "DEGREES"),
    "EXCLUDE_TEXT": (".ats_config", "EXCLUDE_TEXT"),
    "IGNORED_KEYS": (".ats_config", "IGNORED_KEYS"),
    "LEVELS": (".ats_config", "LEVELS"),
    "PROFICIENCY": (".ats_config", "PROFICIENCY"),
    "W_PREFERRED": (".ats_config", "W_PREFERRED"),
    "W_REQUIRED": (".ats_config", "W_REQUIRED"),
    "SpacyCleaner": (".spacy_cleaner", "SpacyCleaner"),
    "alternatives": (".normalization", "alternatives"),
    "cv_to_text": (".cv_text", "cv_to_text"),
    "empty": (".normalization", "empty"),
    "exact_phrase_hit": (".normalization", "exact_phrase_hit"),
    "extract_unmatched": (".extract_unmatched", "extract_unmatched"),
    "flat_strings": (".normalization", "flat_strings"),
    "flatten_text": (".cv_text", "flatten_text"),
    "is_pair": (".normalization", "is_pair"),
    "is_range": (".normalization", "is_range"),
    "load_config": (".config_loader", "load_config"),
    "lower_keys": (".normalization", "lower_keys"),
    "norm": (".normalization", "norm"),
    "normalize_keys": (".normalization", "normalize_keys"),
    "option_index": (".normalization", "option_index"),
    "pair": (".normalization", "pair"),
    "parse_object": (".normalization", "parse_object"),
    "pretty": (".normalization", "pretty"),
    "redact": (".cv_text", "redact"),
    "spec_empty": (".normalization", "spec_empty"),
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
    