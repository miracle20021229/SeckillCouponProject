from pathlib import Path

from app.core.config import get_settings
from app.rag.ingestion.chunking import chunk_document
from app.rag.ingestion.loader import load_markdown_documents
from app.rag.retrieval.service import KnowledgeRetriever


def main():
    retriever = KnowledgeRetriever(get_settings())
    try:
        documents = load_markdown_documents(Path(__file__).resolve().parents[1] / "app/knowledge")
        chunks = [chunk for document in documents for chunk in chunk_document(document)]
        retriever.store.ingest(chunks, retriever.embedding)
        print(f"已导入 {len(chunks)} 个中文知识片段")
    finally:
        retriever.close()


if __name__ == "__main__":
    main()
