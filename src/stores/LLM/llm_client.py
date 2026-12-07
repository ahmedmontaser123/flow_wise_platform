import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

from schema.evaluation_schema import Evaluation

load_dotenv()


# ==========================================
# 2. LLM CONFIGURATION
# ==========================================

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0,
    max_tokens=4000,
    api_key=os.getenv("GROQ_API_KEY")
)

structured_llm = llm.with_structured_output(
    Evaluation,
    method="json_schema"
)
