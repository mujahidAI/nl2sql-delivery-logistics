"""
SQL Generator — takes a user question and schema context, returns raw SQL.

Sits after the schema retriever and before the SQL validator in the pipeline.
Calls gpt-4o with a tightly constrained system prompt and returns only the
SQL string — no markdown, no explanation.

Usage:
    from app.pipeline.sql_generator import generate_sql
    sql = generate_sql(question, schema_context)
"""

import re
from langsmith import traceable

from app.core import llm
from app.core.prompts import SQL_GENERATION_SYSTEM


def _strip_markdown(text: str) -> str:
    """Remove markdown code fences LLMs sometimes add despite instructions."""
    text = re.sub(r"^```(?:sql)?\s*", "", text.strip(), flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text.strip())
    return text.strip()


@traceable(name="sql_generator", run_type="llm")
def generate_sql(
    question: str,
    schema_context: str,
    history: list[dict] | None = None,
) -> str:
    """
    Generate a SQL SELECT statement from a natural language question.

    Args:
        question: The user's natural language query.
        schema_context: Formatted schema string from the schema retriever
                        containing only the relevant table definitions.
        history: Optional list of prior turns [{question, sql, answer}] for
                 multi-turn context. When provided, prior Q→SQL pairs are
                 injected so the model can resolve follow-up references.

    Returns:
        Raw SQL string ready to be passed to the SQL validator.

    Raises:
        ValueError: If the LLM responds with CANNOT_GENERATE, meaning the
                    question cannot be answered with a SELECT query.
    """
    client = llm.get_client()

    if history:
        turns = "\n".join(
            f'Turn {i + 1}: Q: "{t["question"]}" → SQL: {t["sql"]}'
            for i, t in enumerate(history)
        )
        user_message = (
            f"Schema context:\n{schema_context}\n\n"
            f"Prior conversation turns:\n{turns}\n\n"
            f"Current question: {question}"
        )
    else:
        user_message = f"Schema context:\n{schema_context}\n\nQuestion: {question}"

    response = client.chat.completions.create(
        model=llm.model_for("generation"),
        messages=[
            {"role": "system", "content": SQL_GENERATION_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
    )

    raw = response.choices[0].message.content or ""
    sql = _strip_markdown(raw)

    if sql.strip().upper() == "CANNOT_GENERATE":
        raise ValueError(
            f"The question cannot be answered with a SELECT query: '{question}'"
        )

    return sql
