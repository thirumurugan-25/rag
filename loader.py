import io


def load_text(path):
    with open(path, "r", encoding="utf-8") as file:
        return file.read()


def extract_text(filename, data):
    name = filename.lower()
    if name.endswith((".txt", ".md")):
        return data.decode("utf-8", errors="ignore")
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    raise ValueError("Only .txt, .md and .pdf files are supported.")


if __name__ == "__main__":
    text = load_text("data/notes.txt")
    print("Characters:", len(text))
    print(text[:300])