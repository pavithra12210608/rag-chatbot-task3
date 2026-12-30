"""
Quick manual check that the Gemini key works (normal + streaming).

Usage (from the project root):
    python -m scripts.test_llm
"""

from app.services.llm import generate_answer, generate_answer_stream


question = "What is this document about?"

context = """
The document describes a RAG chatbot project.
It explains how to create a FastAPI application,
generate embeddings, search a vector database,
and create a chat API.
"""

print("Gemini answer:")
print(generate_answer(question=question, context=context))

print("\nGemini streamed answer:")
for piece in generate_answer_stream(question=question, context=context):
    print(f"[{piece}]", end="", flush=True)
print()
