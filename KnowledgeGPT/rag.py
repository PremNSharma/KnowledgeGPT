from pathlib import Path
from time import perf_counter

import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

from catalog import Catalog

EMBEDDER = "sentence-transformers/all-MiniLM-L6-v2"
GENERATOR = "google/flan-t5-base"


class Assistant:
    def __init__(self, root):
        self.db = Catalog(root)
        self.encoder = SentenceTransformer(EMBEDDER, device="cpu")
        self.split = RecursiveCharacterTextSplitter.from_huggingface_tokenizer(
            self.encoder.tokenizer, chunk_size=140, chunk_overlap=24
        ).split_text
        self.client = chromadb.PersistentClient(path=str(Path(root) / "vectors"))
        self.index = self.collection()
        self.model = None

    def collection(self):
        return self.client.get_or_create_collection(
            name="knowledge_minilm_v1", metadata={"hnsw:space": "cosine"},
            embedding_function=None)

    def embed(self, texts):
        return self.encoder.encode(texts, normalize_embeddings=True).tolist()

    def put(self, rows):
        for start in range(0, len(rows), 64):
            batch = rows[start:start + 64]
            texts = [r["body"] for r in batch]
            self.index.upsert(
                ids=[r["key"] for r in batch], embeddings=self.embed(texts),
                documents=texts, metadatas=[{k: r[k] for k in ("doc", "name", "page")}
                                           for r in batch])

    def ingest(self, name, raw):
        doc, created = self.db.add(name, raw, self.split)
        # Retrying an interrupted upload repairs missing vectors.
        self.put(self.db.passages(doc["id"]))
        return {**doc, "created": created}

    def rebuild(self):
        self.client.delete_collection(self.index.name)
        self.index = self.collection()
        self.put(self.db.passages())
        return {"indexed": self.index.count()}

    def remove(self, doc):
        self.index.delete(where={"doc": doc})
        return self.db.remove(doc)

    def search(self, question, k=3):
        start = perf_counter()
        count = self.index.count()
        hits = []
        if count:
            result = self.index.query(query_embeddings=self.embed([question]),
                                      n_results=min(count, k))
            for meta, body, distance in zip(result["metadatas"][0],
                                            result["documents"][0],
                                            result["distances"][0]):
                hits.append({**meta, "body": body, "score": round(1 - distance, 4)})
        return {"sources": hits, "retrieval_ms": round((perf_counter() - start) * 1000, 2)}

    def ask(self, question, k=3):
        result = self.search(question, k)
        sources = [s for s in result["sources"] if s["score"] >= 0.30]
        result["sources"] = sources
        if not sources:
            return {**result, "answer": "I couldn't find enough evidence in the indexed files."}
        if self.model is None:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            self.tokenizer = AutoTokenizer.from_pretrained(GENERATOR)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(GENERATOR).eval()
        context = "\n".join(s["body"] for s in sources)
        prompt = ("Answer the question using only the passages below. If the answer is "
                  "missing, say unknown.\nQuestion: " + question + "\nPassages:\n" + context)
        inputs = self.tokenizer(prompt, max_length=512, truncation=True, return_tensors="pt")
        output = self.model.generate(**inputs, max_new_tokens=90, do_sample=False)
        return {**result, "answer": self.tokenizer.decode(output[0], skip_special_tokens=True)}
