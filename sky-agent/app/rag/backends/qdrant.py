from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.rag.retrieval.lexical import sparse_vector


class QdrantKnowledgeStore:
    def __init__(self, url, collection, client=None):
        self.client = client if client is not None else QdrantClient(url=url, timeout=5)
        self.collection = collection

    def ingest(self, chunks, embedding):
        if self.client.collection_exists(self.collection):
            info = self.client.get_collection(self.collection)
            vectors = info.config.params.vectors
            if (
                not isinstance(vectors, dict)
                or vectors.get("dense") is None
                or vectors["dense"].size != 512
            ):
                raise ValueError("索引维度不兼容，请使用新的 collection")
        else:
            self.client.create_collection(
                self.collection,
                vectors_config={
                    "dense": models.VectorParams(size=512, distance=models.Distance.COSINE)
                },
                sparse_vectors_config={
                    "lexical": models.SparseVectorParams(modifier=models.Modifier.IDF)
                },
            )
        vectors = embedding.embed_documents([chunk.content for chunk in chunks])
        points = [
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, chunk.chunk_id)),
                vector={"dense": vector, "lexical": sparse_vector(chunk.content)},
                payload=chunk.model_dump(),
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        for start in range(0, len(points), 64):
            self.client.upsert(self.collection, points[start : start + 64], wait=True)

    def healthy(self):
        try:
            return self.client.collection_exists(self.collection)
        except Exception:
            return False

    def close(self):
        self.client.close()
