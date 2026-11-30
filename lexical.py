import re

from rank_bm25 import BM25Okapi

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "what", "who", "how", "why",
    "do", "does", "did", "i", "me", "my", "of", "to", "in", "on", "for", "and",
    "or", "it", "its", "this", "that", "with", "as", "by", "can", "be", "from", "at",
}


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


class KeywordIndex:
    def __init__(self, chunks):
        corpus = [tokenize(c["text"]) for c in chunks]
        self.token_sets = [set(tokens) for tokens in corpus]
        self.bm25 = BM25Okapi(corpus) if corpus else None

    def scores(self, question):
        if self.bm25 is None:
            return []
        return list(self.bm25.get_scores(tokenize(question)))

    def coverage(self, question):
        """For each chunk: the fraction of the question's keywords it contains."""
        words = set(tokenize(question))
        if not words:
            return [0.0] * len(self.token_sets)
        return [len(words & tokens) / len(words) for tokens in self.token_sets]