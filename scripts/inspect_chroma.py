"""
Print an overview of the chunks stored in ChromaDB.

Usage (from the project root):
    python -m scripts.inspect_chroma
"""

import chromadb

from app.core.config import settings


client = chromadb.PersistentClient(path=str(settings.chroma_persist_directory))
collection = client.get_or_create_collection(
    name=settings.chroma_collection_name
)

print("\n========== CHROMADB OVERVIEW ==========")
print("Total stored chunks:", collection.count())

results = collection.get(
    limit=3,
    include=["documents", "metadatas", "embeddings"],
)

print("\n========== STORED CHUNKS ==========")

for i, chunk_id in enumerate(results["ids"]):
    text = results["documents"][i]
    metadata = results["metadatas"][i]
    embedding = results["embeddings"][i]

    print(f"\n--- Chunk {i + 1} ---")
    print("Chunk ID:", chunk_id)
    print("Document ID:", metadata.get("document_id"))
    print("Filename:", metadata.get("filename"))
    print("Page:", metadata.get("page"))
    print("Chunk index:", metadata.get("chunk_index"))
    print("Text length:", len(text))
    print("Text content:", text[:500])
    print("Embedding dimensions:", len(embedding))
    print("First 10 embedding values:", list(embedding[:10]))
