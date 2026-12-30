"""
Text extraction and chunking (reused from Task 2).

Task 3 adds page tracking on top of the same logic so that answers can cite
the PDF page a chunk came from. ``extract_text`` and ``split_text_into_chunks``
behave exactly as before.
"""

from bisect import bisect_right
from collections.abc import Iterator
from pathlib import Path

from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".pdf", ".txt"}


def validate_file(filename: str) -> None:
    """
    Validate that the uploaded file has a supported extension.
    """
    if not filename:
        raise ValueError("Filename is required.")

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Only PDF and TXT files are supported.")


# ----------------------------------------------------------------------
# Extraction
# ----------------------------------------------------------------------


def extract_pages_from_pdf(file_path: Path) -> list[str]:
    """
    Extract the text of every PDF page (one string per page).
    """
    reader = PdfReader(str(file_path))

    return [page.extract_text() or "" for page in reader.pages]


def extract_text_from_pdf(file_path: Path) -> str:
    """
    Extract text from all pages of a PDF.
    """
    return "\n".join(extract_pages_from_pdf(file_path)).strip()


def extract_text_from_txt(file_path: Path) -> str:
    """
    Extract text from a TXT file.
    """
    return file_path.read_text(
        encoding="utf-8",
        errors="ignore",
    ).strip()


def extract_text(file_path: Path) -> str:
    """
    Extract text based on the file extension.
    """
    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_text_from_pdf(file_path)

    if extension == ".txt":
        return extract_text_from_txt(file_path)

    raise ValueError("Unsupported file type.")


# ----------------------------------------------------------------------
# Chunking
# ----------------------------------------------------------------------


def _iter_chunks(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
) -> Iterator[tuple[int, str]]:
    """
    Yield ``(start_offset, chunk)`` pairs of overlapping chunks.
    """
    if chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be smaller than chunk size."
        )

    start = 0
    text_length = len(text)

    while start < text_length:
        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            yield start, chunk

        start += chunk_size - chunk_overlap


def split_text_into_chunks(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[str]:
    """
    Split text into overlapping chunks.
    """
    if not text.strip():
        return []

    return [
        chunk
        for _, chunk in _iter_chunks(text, chunk_size, chunk_overlap)
    ]


def extract_chunks(
    file_path: Path,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[dict]:
    """
    Extract and chunk a document, keeping the page number of each chunk.

    Returns a list of ``{"text": str, "page": int | None}``. ``page`` is
    1-based for PDFs and ``None`` for TXT files.
    """
    extension = file_path.suffix.lower()

    if extension == ".txt":
        text = extract_text_from_txt(file_path)

        return [
            {"text": chunk, "page": None}
            for chunk in split_text_into_chunks(
                text, chunk_size, chunk_overlap
            )
        ]

    if extension != ".pdf":
        raise ValueError("Unsupported file type.")

    pages = extract_pages_from_pdf(file_path)

    # Same text as extract_text_from_pdf(), so chunks are identical.
    joined = "\n".join(pages)
    leading_whitespace = len(joined) - len(joined.lstrip())
    text = joined.strip()

    if not text:
        return []

    # Offset (inside the stripped text) where every page starts.
    page_starts = []
    offset = 0

    for page_text in pages:
        page_starts.append(offset - leading_whitespace)
        offset += len(page_text) + 1  # +1 for the "\n" separator

    chunks = []

    for start, chunk in _iter_chunks(text, chunk_size, chunk_overlap):
        page_number = max(bisect_right(page_starts, start), 1)
        chunks.append({"text": chunk, "page": page_number})

    return chunks
