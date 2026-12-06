from loader import table_to_sentences


def test_each_row_becomes_one_sentence_naming_the_columns():
    table = [
        ["Feature", "Q-Learning", "SARSA"],
        ["Learning Type", "Off-Policy", "On-Policy"],
    ]
    assert table_to_sentences(table) == [
        "Learning Type - Q-Learning: Off-Policy; SARSA: On-Policy."
    ]


def test_empty_cells_are_skipped():
    table = [["Week", "Agenda", "Deliverables"], ["Week 6", "Project Submission (PPT)", None]]
    assert table_to_sentences(table) == ["Week 6 - Agenda: Project Submission (PPT)."]


def test_line_breaks_inside_cells_are_flattened():
    table = [["A", "B"], ["x", "first line\nsecond line."]]
    assert table_to_sentences(table) == ["x - B: first line second line."]


def test_table_with_only_a_header_gives_nothing():
    assert table_to_sentences([["A", "B"]]) == []