"""Build the Groq-backed claim field extractor (the only module that uses LangChain models)."""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from claims.agents.intake_agent import Extractor
from claims.models import ClaimExtraction

SYSTEM_PROMPT = (
    "You extract fields from one synthetic health insurance claim document written in "
    "Markdown into the nested claim fields: claim details, patient with policy, provider with "
    "address, diagnoses and line items. Copy each value exactly as it is written in the "
    "document, including dates, amounts with currency symbols and codes. If a field is not "
    "present, leave it empty. Never guess, infer or invent values, and never calculate totals. "
    "Keep diagnoses and line items in document order. Put only the code in each code field "
    "and any description in the description field. For a line item's diagnosis pointers, "
    "list the diagnosis sequence numbers it refers to, only if the document states them. "
    "If the document is JSON, read values from nested objects too: for example, copy "
    "totals.total_billed into total_billed (copying a stated total is not calculating one)."
)


def build_extractor(model: str, api_key: str) -> Extractor:
    """Return a function that sends one claim document to the model and returns its fields."""
    chat = ChatGroq(model=model, api_key=api_key, temperature=0)
    # json_schema avoids tool-name mismatches seen with function calling on Groq gpt-oss.
    structured = chat.with_structured_output(ClaimExtraction, method="json_schema")

    def extract(markdown_text: str) -> ClaimExtraction:
        result = structured.invoke(
            [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=markdown_text)]
        )
        if not isinstance(result, ClaimExtraction):
            raise ValueError("model did not return claim fields")
        return result

    return extract
