from sentence_transformers import SentenceTransformer

from loader import load_text
from chunker import chunk_text

model = SentenceTransformer("all-MiniLM-L6-v2")


def embed_texts(texts):
    return model.encode(texts, normalize_embeddings=True)


if __name__ == "__main__":
    chunks = chunk_text(load_text("data/notes.txt"))
    vectors = embed_texts(chunks)
    print("Shape:", vectors.shape)
    print("First 5 numbers of chunk 0:", vectors[0][:5])