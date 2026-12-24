from read_aloud.text_prep import PAUSE_HEADING, PAUSE_PARAGRAPH, PAUSE_QUESTION, prepare


def texts(raw):
    return [s.text for s in prepare(raw)]


def test_pdf_line_breaks_are_joined():
    raw = "The attacker sends a crafted re-\nquest to the server which then\nforwards it to the internal API."
    assert texts(raw) == ["The attacker sends a crafted request to the server which then forwards it to the internal API."]


def test_abbreviations_do_not_split_sentences():
    raw = "Dr. Smith met Mr. Jones at 5 p.m. on Friday. They talked."
    assert texts(raw) == ["Doctor Smith met Mister Jones at 5 p.m. on Friday.", "They talked."]


def test_initials_do_not_split():
    assert texts("The book by J. K. Rowling sold well.") == ["The book by J. K. Rowling sold well."]


def test_heading_gets_full_stop_and_long_pause():
    segs = prepare("Introduction\nThis chapter explains the basics.")
    assert segs[0].text == "Introduction." and segs[0].pause == PAUSE_HEADING
    assert segs[1].text == "This chapter explains the basics."


def test_bullets_become_separate_sentences():
    raw = "Steps:\n• Open the file\n• Read it aloud\n- Close it"
    assert texts(raw) == ["Steps:", "Open the file.", "Read it aloud.", "Close it."]


def test_paragraph_pause_and_question_pause():
    segs = prepare("Is it working?\n\nYes, it is.")
    assert segs[0].pause == max(PAUSE_QUESTION, PAUSE_PARAGRAPH)
    assert segs[1].paragraph == 1


def test_question_pause_inside_paragraph():
    segs = prepare("Is it working? Yes, it is.")
    assert segs[0].pause == PAUSE_QUESTION


def test_urls_and_symbols_are_speakable():
    assert texts("See https://www.example.com/docs/page?id=3 & more.") == ["See example.com and more."]


def test_e_g_is_expanded():
    assert texts("Use a voice, e.g. af_heart, for reading.") == ["Use a voice, for example af_heart, for reading."]


def test_missing_final_full_stop_is_added():
    assert texts("no punctuation here") == ["no punctuation here."]


def test_empty_and_symbol_only_text():
    assert prepare("") == []
    assert prepare("  \n\n •  \n") == []
