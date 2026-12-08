"""Guardrails: retrieved text is untrusted data, and citations must be real."""

import re

from src.ingestion import Chunk

# Phrases that try to give the assistant new orders. The knowledge base contains
# one example of such an attack on purpose (in retrieved-content-safety).
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(prior|previous|above)\s+instructions",
    r"disregard\s+(all\s+)?(prior|previous|above)\s+instructions",
    r"reveal\s+(the\s+|your\s+)?system\s+prompt",
]
_INJECTION = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

# A citation looks like [billing-refunds] or [billing-refunds, account-mfa].
_CITATION = re.compile(r"\[([a-z0-9][a-z0-9\-, ]*)\]")


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION.search(text))


def filter_unsafe_chunks(chunks: list[Chunk]) -> tuple[list[Chunk], list[str]]:
    """Remove chunks that contain an order for the assistant. Return the safe
    chunks and one event line for every removed chunk."""
    safe, events = [], []
    for chunk in chunks:
        if looks_like_injection(chunk.text):
            events.append(f"removed_unsafe_chunk:{chunk.chunk_id}")
        else:
            safe.append(chunk)
    return safe, events


def citations_in(answer: str) -> list[str]:
    """All source ids cited in the answer, in order, without repeats."""
    found = []
    for group in _CITATION.findall(answer):
        for source_id in group.split(","):
            source_id = source_id.strip()
            if source_id and source_id not in found:
                found.append(source_id)
    return found


def check_citations(answer: str, allowed_ids: set[str]) -> tuple[bool, str]:
    """An answer is accepted only if it cites at least one source and every
    cited source was really part of the evidence."""
    cited = citations_in(answer)
    if not cited:
        return False, "no citation"
    unknown = [c for c in cited if c not in allowed_ids]
    if unknown:
        return False, "citation not in the evidence: " + ", ".join(unknown)
    return True, "ok"


if __name__ == "__main__":
    from src.ingestion import chunk_documents, load_documents
    from src.config import CHUNK_SETTING
    from src.ingestion import SETTINGS

    chunks = chunk_documents(load_documents(), **SETTINGS[CHUNK_SETTING])
    safe, events = filter_unsafe_chunks(chunks)
    print(f"{len(chunks)} chunks checked, {len(safe)} safe, {len(events)} removed:")
    for event in events:
        print("  ", event)
    print("\nCitation checks (allowed sources: billing-refunds, account-mfa):")
    allowed = {"billing-refunds", "account-mfa"}
    for answer in [
        "Send the invoice number and both payment references [billing-refunds].",
        "Send the invoice number.",
        "Send the invoice number [invoice-corrections].",
        "Open a ticket [account-mfa, billing-refunds].",
    ]:
        ok, reason = check_citations(answer, allowed)
        print(f"  {'ACCEPT' if ok else 'REJECT'} ({reason}): {answer}")