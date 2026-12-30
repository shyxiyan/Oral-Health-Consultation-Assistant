"""Local BGE character-aware hybrid retrieval. Model files are optional."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

BASE = Path(__file__).resolve().parent
MODEL = BASE / "models"
INDEX = BASE / ".index" / "chunks.npz"
ARTICLES = json.loads((BASE / "data/articles.json").read_text("utf8"))
K = 5
MIN_SIM = 0.53


def sections(text, size=400, overlap=80):
    """Keep short, independently authored sections intact."""
    if size <= overlap or overlap < 0:
        raise ValueError("Invalid overlap")
    text = " ".join(text.split())
    for pos in range(0, len(text), size-overlap):
        yield text[pos:pos+size]
        if pos + size >= len(text):
            break


def chunks():
    seen = set()
    for article in ARTICLES:
        entries = [(article["title"], article["summary"])]
        entries.extend((item["question"], item["answer"]) for item in article["faq"])
        for seq, (title, content) in enumerate(entries):
            for part, answer in enumerate(sections(content)):
                if answer in seen:
                    continue
                seen.add(answer)
                key = article["id"] + (f".{seq}" if seq else "")
                if part:
                    key += f"-{part}"
                yield dict(id=key, title=title, answer=answer, terms=article["terms"],
                           source=article["source"], url=article["url"],
                           category=article["category"], topic=article["title"])


EXTRA = list(chunks())


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.model = ort.InferenceSession(str(MODEL / "model_quantized.onnx"), options,
                                          providers=["CPUExecutionProvider"])

    def embed(self, texts):
        import numpy as np
        tokens = self.tokenizer.encode_batch(texts)
        fields = {"input_ids": "ids", "attention_mask": "attention_mask", "token_type_ids": "type_ids"}
        inputs = {node.name: np.array([getattr(t, fields[node.name]) for t in tokens], dtype="int64")
                  for node in self.model.get_inputs()}
        vectors = self.model.run(None, inputs)[0][:, 0].copy()
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)


def fingerprint(docs):
    serial = json.dumps(docs, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(serial.encode()).hexdigest()


def build(docs):
    import numpy as np
    from download_model import FILES, valid
    for name, digest in FILES.items():
        if not valid((MODEL / Path(name).name).read_bytes(), digest):
            raise ValueError("BGE file checksum failed")
    encoder = Encoder()
    labels = [d["title"] + "。" + d["answer"] for d in docs]
    vectors = np.vstack([encoder.embed(labels[n:n+8]) for n in range(0, len(labels), 8)])
    INDEX.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=INDEX.parent, delete=False) as tmp:
        np.savez(tmp, vectors=vectors, version=fingerprint(docs))
    Path(tmp.name).replace(INDEX)
    print(f"已建库：{len(docs)} 个片段，向量维度 {vectors.shape[1]}")


@lru_cache(maxsize=1)
def load_index(version, timestamp):
    import faiss
    import numpy as np
    with np.load(INDEX, allow_pickle=False) as cache:
        if cache["version"].item() != version:
            return None
        vectors = cache["vectors"]
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return Encoder(), index


def semantic(query, docs, version):
    if not INDEX.exists():
        return None
    try:
        ready = load_index(version, INDEX.stat().st_mtime_ns)
        if not ready:
            return None
        encoder, index = ready
        vector = encoder.embed(["为这个句子生成表示以用于检索相关文章：" + query])
        scores, positions = index.search(vector, index.ntotal)
        return {docs[pos]["id"]: float(score) for pos, score in zip(positions[0], scores[0])}
    except Exception as exc:
        # Missing optional runtime, damaged cache or unsupported CPU. Avoid printing queries.
        import logging
        logging.getLogger(__name__).warning("BGE unavailable (%s)", type(exc).__name__)
        return None


if __name__ == "__main__":
    legacy = json.loads((BASE / "knowledge.json").read_text("utf8"))
    build([d for d in legacy if d["category"] != "就诊提示"] + EXTRA)
