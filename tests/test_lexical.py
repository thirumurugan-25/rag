from lexical import KeywordIndex, tokenize


def test_tokenize_lowercases_and_removes_stopwords():
    assert tokenize("What is a Foreign Key?") == ["foreign", "key"]


def test_tokenize_splits_hyphenated_words():
    assert tokenize("K-means") == ["k", "means"]


def test_tokenize_empty_and_stopword_only_text():
    assert tokenize("") == []
    assert tokenize("what is the") == []


CHUNKS = [
    {"source": "dbms.pdf", "text": "A foreign key refers to the primary key of another table"},
    {"source": "ml.txt", "text": "Gradient descent updates weights to reduce the loss"},
    {"source": "dbms.pdf", "text": "A deadlock happens when transactions wait for each other"},
]


def test_scores_rank_the_matching_chunk_first():
    index = KeywordIndex(CHUNKS)
    scores = index.scores("what is a deadlock")
    assert scores.index(max(scores)) == 2


def test_scores_has_one_value_per_chunk():
    index = KeywordIndex(CHUNKS)
    assert len(index.scores("gradient descent")) == len(CHUNKS)


def test_coverage_is_fraction_of_question_keywords_found():
    index = KeywordIndex(CHUNKS)
    coverage = index.coverage("foreign key table")
    assert coverage[0] == 1.0
    assert coverage[1] == 0.0


def test_coverage_partial_match():
    index = KeywordIndex(CHUNKS)
    coverage = index.coverage("gradient boosting")
    assert coverage[1] == 0.5


def test_coverage_is_zero_when_question_has_no_keywords():
    index = KeywordIndex(CHUNKS)
    assert list(index.coverage("what is the")) == [0.0, 0.0, 0.0]


def test_empty_index_does_not_crash():
    index = KeywordIndex([])
    assert list(index.scores("anything")) == []