"""Lightweight local RAG retrieval (BM25-style lexical ranking; no paid embedding API)."""
from pathlib import Path
import math, re

ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "knowledge_base"
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
# Small bilingual query expansion helps Hindi/Hinglish questions retrieve English source passages.
_SYNONYMS = {
    "dukaan": ["shop", "business", "vendor"], "thela": ["street", "vendor", "stall"],
    "rehri": ["street", "vendor", "stall"], "vikreta": ["vendor", "seller"],
    "yojana": ["scheme", "government"], "sarkari": ["government", "official"],
    "karza": ["loan", "credit"], "rin": ["loan", "credit"], "paise": ["money", "payment"],
    "paisa": ["money", "payment", "price"], "bhugtan": ["payment", "upi"],
    "suraksha": ["safety", "security", "fraud"], "dhokha": ["fraud", "scam"],
    "chori": ["fraud", "theft", "security"], "munafa": ["profit", "pricing"],
    "kamai": ["revenue", "sales", "profit"], "bikri": ["sales", "sold"],
    "grahak": ["customer", "engagement"], "maal": ["stock", "inventory", "item"],
    "samaan": ["stock", "inventory", "product"], "bhav": ["price", "pricing"],
    "daam": ["price", "pricing", "cost"], "qr": ["upi", "payment"],
    "khata": ["ledger", "record", "sales"], "hisaab": ["record", "ledger", "bookkeeping"],
    "online": ["digital", "onboarding", "listing"], "pahchan": ["profile", "business"],
    "prachaar": ["marketing", "promotion"], "prchar": ["marketing", "promotion"],
}


def tokenize(text):
    return [x.lower() for x in _TOKEN_RE.findall(text) if len(x) > 1]


def load_chunks():
    chunks = []
    for path in sorted(KB_DIR.glob("*.txt")):
        raw = path.read_text(encoding="utf-8")
        # Each document is split into paragraph-sized passages for focused retrieval.
        for i, para in enumerate(re.split(r"\n\s*\n", raw)):
            para = para.strip()
            if len(para) >= 35:
                chunks.append({"source": path.stem.replace("_", " ").title(),
                               "chunk": i + 1, "text": para, "tokens": tokenize(para)})
    return chunks


def retrieve(query, top_k=4):
    docs = load_chunks()
    q = set(tokenize(query))
    for term in list(q):
        q.update(_SYNONYMS.get(term, []))
    if not q or not docs:
        return []
    n = len(docs)
    avgdl = sum(len(d["tokens"]) for d in docs) / max(n, 1)
    df = {term: sum(1 for d in docs if term in set(d["tokens"])) for term in q}
    scored = []
    k1, b = 1.5, 0.75
    for d in docs:
        terms = d["tokens"]
        if not terms:
            continue
        tf = {}
        for term in terms:
            tf[term] = tf.get(term, 0) + 1
        score = 0.0
        for term in q:
            freq = tf.get(term, 0)
            if not freq:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * len(terms) / max(avgdl, 1)))
        if score > 0:
            scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"source": d["source"], "chunk": d["chunk"], "text": d["text"], "score": round(s, 3)}
            for s, d in scored[:top_k]]


def build_context(query, top_k=4):
    hits = retrieve(query, top_k=top_k)
    if not hits:
        return "", []
    blocks = []
    for h in hits:
        blocks.append(f"[Source: {h['source']} | passage {h['chunk']}]\n{h['text']}")
    return "\n\n".join(blocks), hits
