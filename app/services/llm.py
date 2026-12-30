"""
Gemini answer generation (normal and streaming).

The prompt is the same one used in Task 2; Task 3 adds a streaming variant
that yields the answer piece by piece.
"""

from collections.abc import Iterator
from functools import lru_cache

from app.core.config import settings


NO_ANSWER_TEXT = "I could not generate an answer."


@lru_cache(maxsize=1)
def get_client():
    from google import genai

    return genai.Client(api_key=settings.gemini_api_key)


def build_prompt(question: str, context: str) -> str:
    return f"""
You are a helpful document question-answering assistant.

Answer the user's question using ONLY the information
provided in the context below.

If the answer cannot be found in the context, say:
"I could not find the answer in the uploaded documents."

Do not invent information.
Do not use outside knowledge.

Context:
--------------------
{context}
--------------------

User question:
{question}

Answer:
"""


def generate_answer(question: str, context: str) -> str:
    """
    Generate a complete answer using Gemini based only on the context.
    """
    response = get_client().models.generate_content(
        model=settings.gemini_model,
        contents=build_prompt(question, context),
    )

    if not response.text:
        return NO_ANSWER_TEXT

    return response.text.strip()


def generate_answer_stream(question: str, context: str) -> Iterator[str]:
    """
    Stream the answer from Gemini, yielding text pieces as they arrive.
    """
    stream = get_client().models.generate_content_stream(
        model=settings.gemini_model,
        contents=build_prompt(question, context),
    )

    for chunk in stream:
        text = getattr(chunk, "text", None)

        if text:
            yield text
