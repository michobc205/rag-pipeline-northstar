"""Step 2 of the pipeline: embed the chunks, store them, and search them."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from qdrant_client import QdrantClient, models

from src.ingestion import SETTINGS, Chunk, chunk_documents, load_documents

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Pinned version of the model, so every run uses exactly the same weights.
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
COLLECTION = "northstar_support"


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float  # cosine similarity, between -1 and 1 (higher = closer)


class Embedder:
    """Turns text into vectors with the MiniLM model (runs on the CPU)."""

    def __init__(self, model_name: str = MODEL_NAME, revision: str = MODEL_REVISION):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.revision = revision
        self._model = SentenceTransformer(model_name, revision=revision, device="cpu")
        self.dimension = int(self._model.get_embedding_dimension())

    def encode(self, texts: list[str]) -> np.ndarray:
        # normalize_embeddings=True gives every vector length 1, so cosine
        # similarity is the same as a dot product.
        vectors = self._model.encode(
            texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return np.asarray(vectors, dtype=np.float32)


class Retriever:
    """A Qdrant collection in memory. It is rebuilt from the sources on every start."""

    def __init__(self, chunks: list[Chunk], embedder, embed_title: bool = False) -> None:
        if not chunks:
            raise ValueError("There are no chunks to index.")
        self.embedder = embedder
        self.chunks = {c.chunk_id: c for c in chunks}
        # embed_title=True puts the document title in front of each chunk text
        # before embedding. The stored chunk text itself stays unchanged.
        vectors = embedder.encode(
            [f"{c.title}\n{c.text}" if embed_title else c.text for c in chunks]
        )
        self.client = QdrantClient(":memory:")
        self.client.create_collection(
            collection_name=COLLECTION,
            vectors_config=models.VectorParams(size=embedder.dimension, distance=models.Distance.COSINE),
        )
        self.client.upsert(
            collection_name=COLLECTION,
            points=[
                models.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, c.chunk_id)),
                    vector=v.tolist(),
                    payload=asdict(c),  # the metadata travels with the vector
                )
                for c, v in zip(chunks, vectors, strict=True)
            ],
        )

    def search(self, question: str, top_k: int = 3) -> list[Hit]:
        vector = self.embedder.encode([question])[0].tolist()
        response = self.client.query_points(
            collection_name=COLLECTION, query=vector, limit=top_k, with_payload=True
        )
        return [Hit(self.chunks[p.payload["chunk_id"]], float(p.score)) for p in response.points]


def build_retriever(setting: str = "paragraph", embedder=None, embed_title: bool = False) -> Retriever:
    """Rebuild everything from the Markdown files: load, chunk, embed, index."""
    chunks = chunk_documents(load_documents(), **SETTINGS[setting])
    return Retriever(chunks, embedder or Embedder(), embed_title)


if __name__ == "__main__":
    embedder = Embedder()
    retriever = build_retriever("paragraph", embedder)
    print(f"Model: {embedder.model_name} (revision {embedder.revision[:8]}), {embedder.dimension} dimensions")
    print(f"Indexed {len(retriever.chunks)} chunks in Qdrant (memory, cosine).\n")
    for case in json.loads(Path("data/evaluation/calibration.json").read_text(encoding="utf-8")):
        expected = ", ".join(case["expected_sources"]) or "none (should abstain)"
        print(f"{case['id']}: {case['question']}\n   expected: {expected}")
        for rank, hit in enumerate(retriever.search(case["question"], top_k=3), start=1):
            print(f"   {rank}. {hit.score:.3f}  {hit.chunk.chunk_id}")