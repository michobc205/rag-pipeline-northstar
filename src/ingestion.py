"""Step 1 of the pipeline: load the policies and cut them into chunks."""

from dataclasses import dataclass
from pathlib import Path

KNOWLEDGE_BASE = Path("data/knowledge_base")


@dataclass(frozen=True)
class Document:
    document_id: str  # file name without .md, used for citations like [billing-refunds]
    title: str  # first line of the file, without "# "
    text: str  # the body, without the title line


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # for example "billing-refunds-1"
    document_id: str
    title: str
    text: str
    position: int  # 0, 1, 2 ... inside its document


def load_documents(folder: Path = KNOWLEDGE_BASE) -> list[Document]:
    """Read every Markdown file. The source files are never changed."""
    documents = []
    for path in sorted(folder.glob("*.md")):
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        if not lines or not lines[0].startswith("# "):
            raise ValueError(f"{path.name}: the first line must be a '# Title'")
        title = lines[0].removeprefix("# ").strip()
        body = "\n".join(lines[1:]).strip()
        if not body:
            raise ValueError(f"{path.name}: the file has a title but no text")
        documents.append(Document(path.stem, title, body))
    if not documents:
        raise ValueError(f"No .md files found in {folder}")
    return documents


def _windows(words: list[str], size: int, overlap: int) -> list[str]:
    """Cut a word list into windows of `size` words; each window repeats
    the last `overlap` words of the one before it."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("Use size > 0 and 0 <= overlap < size")
    if len(words) <= size:
        return [" ".join(words)]
    step = size - overlap
    pieces = []
    for start in range(0, len(words), step):
        pieces.append(" ".join(words[start : start + size]))
        if start + size >= len(words):  # this window already reached the end
            break
    return pieces


def chunk_documents(
    documents: list[Document],
    mode: str = "paragraph",
    size: int = 90,
    overlap: int = 15,
) -> list[Chunk]:
    """Cut documents into chunks.

    mode "paragraph": one chunk per paragraph (a long paragraph is cut into windows)
    mode "window":    windows over the whole body, paragraph borders are ignored
    mode "document":  the whole body is one chunk
    """
    if mode not in ("paragraph", "window", "document"):
        raise ValueError(f"Unknown mode: {mode}")
    chunks = []
    for doc in documents:
        if mode == "document":
            texts = [" ".join(doc.text.split())]
        elif mode == "window":
            texts = _windows(doc.text.split(), size, overlap)
        else:
            texts = []
            for paragraph in doc.text.split("\n\n"):
                if paragraph.strip():
                    texts += _windows(paragraph.split(), size, overlap)
        for position, text in enumerate(texts):
            chunks.append(
                Chunk(f"{doc.document_id}-{position}", doc.document_id, doc.title, text, position)
            )
    return chunks


# The four settings we compare (see the README and reports/chunking_study_calibration.md for the reasons).
SETTINGS = {
    "paragraph": dict(mode="paragraph", size=90, overlap=15),
    "window-30-3": dict(mode="window", size=30, overlap=3),
    "window-18-3": dict(mode="window", size=18, overlap=3),
    "document": dict(mode="document"),
}

if __name__ == "__main__":
    docs = load_documents()
    print(f"Loaded {len(docs)} documents, {sum(len(d.text.split()) for d in docs)} words in the bodies.")
    for name, settings in SETTINGS.items():
        chunks = chunk_documents(docs, **settings)
        words = [len(c.text.split()) for c in chunks]
        print(f"{name:12} {len(chunks):3} chunks, {min(words)} to {max(words)} words each")
    print("\nSample chunk (paragraph setting):")
    print(chunk_documents(docs, **SETTINGS["paragraph"])[0])