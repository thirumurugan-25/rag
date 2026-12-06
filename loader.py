import io
from pathlib import Path

import pdfplumber
from pypdf import PdfReader


def table_to_sentences(table):
    """Turn a table (list of rows) into one sentence per row, naming each column."""
    rows = [[(cell or "").replace("\n", " ").strip() for cell in row] for row in table]
    if len(rows) < 2:
        return []
    header = rows[0]
    sentences = []
    for row in rows[1:]:
        label = row[0]
        parts = [
            f"{column}: {cell.rstrip('.')}"
            for column, cell in zip(header[1:], row[1:])
            if cell
        ]
        if label and parts:
            sentences.append(f"{label} - " + "; ".join(parts) + ".")
    return sentences


def _inside(char, boxes):
    x = (char["x0"] + char["x1"]) / 2
    y = (char["top"] + char["bottom"]) / 2
    return any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes)


def _pdf_text_with_tables(data):
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            found = page.find_tables()
            boxes = [t.bbox for t in found]
            if boxes:
                body = page.filter(
                    lambda obj: obj.get("object_type") != "char" or not _inside(obj, boxes)
                )
            else:
                body = page
            pieces = [body.extract_text() or ""]
            for table in found:
                pieces.extend(table_to_sentences(table.extract()))
            pages.append("\n".join(pieces))
    return "\n".join(pages)


def _pdf_text_plain(data):
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text(filename, data):
    name = filename.lower()
    if name.endswith((".txt", ".md")):
        return data.decode("utf-8", errors="replace")
    if name.endswith(".pdf"):
        try:
            return _pdf_text_with_tables(data)
        except Exception:
            return _pdf_text_plain(data)
    raise ValueError("Unsupported file type. Use .txt, .md or .pdf.")


def load_text(path):
    path = Path(path)
    return extract_text(path.name, path.read_bytes())