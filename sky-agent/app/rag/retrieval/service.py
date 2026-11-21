from app.rag.backends.qdrant import QdrantKnowledgeStore
from app.rag.embeddings.providers import HuggingFaceEmbeddingProvider
from app.rag.retrieval.hybrid import hybrid_query


class KnowledgeRetriever:
    def __init__(self, settings, embedding=None, client=None):
        self.embedding = embedding or HuggingFaceEmbeddingProvider(settings.embedding_model)
        self.store = QdrantKnowledgeStore(settings.qdrant_url, settings.qdrant_collection, client)

    def retrieve(self, text):
        points = hybrid_query(self.store.client, self.store.collection, self.embedding, text)
        return [dict(point.payload or {}, score=point.score) for point in points]

    def healthy(self):
        return self.store.healthy()

    def close(self):
        self.store.close()
