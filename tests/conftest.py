"""Shared test helpers. The tests use a small word-hash encoder, not the MiniLM
model, so they run in seconds and need no download. It is only a test tool:
all reported results in the evaluation come from the real MiniLM model."""

import hashlib
import re

import numpy as np
import pytest

from src.config import CHUNK_SETTING
from src.ingestion import SETTINGS, chunk_documents, load_documents
from src.retrieval import Retriever


class HashEmbedder:
    dimension = 512

    def encode(self, texts):
        matrix = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                column = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimension
                matrix[row, column] += 1.0
            norm = np.linalg.norm(matrix[row])
            if norm:
                matrix[row] /= norm
        return matrix


@pytest.fixture(scope="session")
def documents():
    return load_documents()


@pytest.fixture(scope="session")
def chunks(documents):
    return chunk_documents(documents, **SETTINGS[CHUNK_SETTING])


@pytest.fixture(scope="session")
def retriever(chunks):
    return Retriever(chunks, HashEmbedder(), embed_title=True)