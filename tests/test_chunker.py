import pytest

from chunker import chunk_text


def make_text(n):
    return " ".join(f"w{i}" for i in range(n))


def test_short_text_is_one_chunk():
    assert chunk_text("hello world") == ["hello world"]


def test_empty_text_gives_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []


def test_chunks_are_at_most_chunk_size_words():
    for chunk in chunk_text(make_text(500), chunk_size=80, overlap=20):
        assert len(chunk.split()) <= 80


def test_neighbouring_chunks_overlap():
    chunks = chunk_text(make_text(300), chunk_size=80, overlap=20)
    for previous, current in zip(chunks, chunks[1:]):
        assert previous.split()[-20:] == current.split()[:20]


def test_no_words_are_lost():
    text = make_text(300)
    chunks = chunk_text(text, chunk_size=80, overlap=20)
    covered = {word for chunk in chunks for word in chunk.split()}
    assert covered == set(text.split())


@pytest.mark.parametrize("chunk_size, overlap", [(0, 0), (10, 10), (10, 15), (10, -1)])
def test_invalid_settings_are_rejected(chunk_size, overlap):
    with pytest.raises(ValueError):
        chunk_text(make_text(100), chunk_size, overlap)