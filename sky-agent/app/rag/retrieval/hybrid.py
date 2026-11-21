from qdrant_client import models

from app.rag.retrieval.lexical import sparse_vector


def hybrid_query(client, collection, embedding, text, limit=4):
    return client.query_points(
        collection_name=collection,
        prefetch=[
            models.Prefetch(query=embedding.embed_query(text), using="dense", limit=20),
            models.Prefetch(query=sparse_vector(text), using="lexical", limit=20),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
    ).points
