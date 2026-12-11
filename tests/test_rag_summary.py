from rag import is_summary_request


def test_summary_questions_are_detected():
    assert is_summary_request("summarize")
    assert is_summary_request("Give me a summary of this")
    assert is_summary_request("Give an overview of the document")
    assert is_summary_request("What is this document about?")


def test_specific_questions_are_not_summaries():
    assert not is_summary_request("What is the NIST definition of cloud computing?")
    assert not is_summary_request("What are the types of grids?")
    assert not is_summary_request("Who is the CEO of Amazon?")  