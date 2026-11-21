import threading


class HuggingFaceEmbeddingProvider:
    dimension = 512

    def __init__(self, model="BAAI/bge-small-zh-v1.5"):
        self.model = model
        self.client = None
        self.lock = threading.Lock()

    def _encode(self, texts):
        with self.lock:
            if self.client is None:
                from sentence_transformers import SentenceTransformer

                self.client = SentenceTransformer(self.model)
            return self.client.encode(texts, normalize_embeddings=True).tolist()

    def embed_documents(self, texts):
        return self._encode(list(texts))

    def embed_query(self, text):
        return self._encode(["为这个句子生成表示以用于检索相关文章：" + text])[0]
