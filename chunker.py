from loader import load_text


def chunk_text(text, chunk_size=80, overlap=20):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be 0 or more, and smaller than chunk_size")

    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = end - overlap
    return chunks


if __name__ == "__main__":
    text = load_text("data/notes.txt")
    chunks = chunk_text(text)
    print("Number of chunks:", len(chunks))
    for i, chunk in enumerate(chunks):
        print(f"--- Chunk {i} ({len(chunk.split())} words) ---")
        print("START:", chunk[:80])
        print("END:  ", chunk[-80:])