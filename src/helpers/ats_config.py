# ============================================================
# 1. CONFIGURATION
# ============================================================

LEVELS = [
    "Entry Level",
    "Mid Level",
    "Senior Level",
    "Director Level",
    "Executive Level",
]
DEGREES = ["Diploma", "Bachelor's", "Master's", "PhD"]
PROFICIENCY = ["Basic", "Intermediate", "Fluent", "Native"]

DEFAULT_ORDINALS = {
    "experience_level": {
        "options": LEVELS,
        "mode": "closest",
    },
    "degree": {
        "options": DEGREES,
        "mode": "at_least",
    },
    "proficiency": {
        "options": PROFICIENCY,
        "mode": "at_least",
    },
}

W_REQUIRED = 1
W_PREFERRED = 1

IGNORED_KEYS = {
    "description",
    "cv_text",
    "title",
    "company",
}

EXCLUDE_TEXT = {
    "full_name",
    "name",
    "email",
    "phone",
    "linkedin_url",
    "linkedin",
    "location",
    "university",
    "graduation_year",
}
