from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from app.config import settings

# bge models are trained with this instruction on the query side only.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    return TextEmbedding(settings.embed_model)


def embed_documents(texts: list[str]) -> list[np.ndarray]:
    return list(_model().embed(texts, batch_size=64))


def embed_query(text: str) -> np.ndarray:
    return next(iter(_model().embed([QUERY_PREFIX + text])))
