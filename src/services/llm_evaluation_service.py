import json
from typing import Any

from schema.evaluation_schema import Evaluation
from services.llm_scoring_service import calculate_scores
from stores.LLM.Prompts.evaluation_prompt import prompt
from stores.LLM.llm_client import structured_llm


# ==========================================
# 5. EVALUATION FUNCTION
# ==========================================

def evaluate_candidate(
    cv_text: str,
    job_desc: str,
    requirements: str,
    responsibilities: str,
    ats_result: dict[str, Any] | list[Any],
) -> dict[str, Any]:
    chain = prompt | structured_llm

    result = chain.invoke({
        "cv_text": cv_text,
        "job_desc": job_desc,
        "requirements": requirements,
        "responsibilities": responsibilities,
        "ats_result": json.dumps(
            ats_result,
            ensure_ascii=False
        )
    })

    scores = calculate_scores(result)

    output = {
        **scores,
        **result.model_dump(mode="json")
    }

    return output
