import importlib


def test_round_trip_mismatch_is_not_presented_as_language_success():
    assess = importlib.import_module("adix.speech.quality").assess_sample
    assert assess("bn", "আমি সহকারী", "Sam Sam Sam Sam Sam Sam")["state"] == "needs_review"
    assert assess("en", "Hello. I am ADIX.", "hello i am adix")["state"] == "source_matched"


def test_small_script_match_is_not_enough_to_pass_a_wrong_transcript():
    assess = importlib.import_module("adix.speech.quality").assess_sample
    result = assess("bn", "আমি আপনার সহকারী", "বাংলা বাংলা বাংলা বাংলা বাংলা বাংলা")
    assert result["state"] == "needs_review"
    assert result["expected_script_present"] is True
    assert result["repetitive"] is True
