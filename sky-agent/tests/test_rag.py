from pathlib import Path
from types import SimpleNamespace

from qdrant_client import QdrantClient

from app.rag.answer_generator import generate_answer
from app.rag.ingestion.chunking import chunk_document
from app.rag.ingestion.loader import load_markdown_documents
from app.rag.retrieval.lexical import sparse_vector
from app.rag.retrieval.service import KnowledgeRetriever


class FakeEmbedding:
    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        vector = [0.0] * 512
        vector[0 if any(word in text for word in ("退款", "退钱", "到账")) else 1] = 1.0
        return vector


def test_chinese_hybrid_and_evidence():
    settings = SimpleNamespace(qdrant_url="", qdrant_collection="test", embedding_model="fake")
    retriever = KnowledgeRetriever(settings, FakeEmbedding(), QdrantClient(":memory:"))
    documents = load_markdown_documents(Path("app/knowledge"))
    retriever.store.ingest([c for d in documents for c in chunk_document(d)], retriever.embedding)
    assert sparse_vector("退款多久到账").indices
    for question in ("退款多久到账", "退钱要等多久", "钱什么时候到账"):
        evidence = retriever.retrieve(question)
        assert any(item["document_id"] == "refund-policy" for item in evidence[:2])
        answer = generate_answer(evidence)
        assert answer["citations"]
        assert "模拟" in answer["answer"]
    retriever.close()
