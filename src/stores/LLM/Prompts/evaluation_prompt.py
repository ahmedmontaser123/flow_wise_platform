from langchain_core.prompts import ChatPromptTemplate

from stores.LLM.Prompts.cv_matcher_prompt import SYSTEM_PROMPT


# ==========================================
# 3. PROMPT
# ==========================================

prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", """
ORIGINAL CV TEXT:
{cv_text}

JOB DESCRIPTION:
{job_desc}

REQUIREMENTS:
{requirements}

RESPONSIBILITIES:
{responsibilities}

PREVIOUS RULE-BASED ATS RESULT:
{ats_result}

Review the skills in the ATS missing_skills list.
Search the complete CV for additional semantic evidence.
Return one review for every missing skill.
""")
])
