from raspyCode.services.llm_gateway_service import LLMGatewayService as G


def test_stalled_intro_without_code_is_detected():
    assert G._looks_like_stalled_answer(
        "vorrei che mi fai il codice",
        "Ecco un codice in Python per un gioco di guida macchina stile TUI, da salvare come file:",
    )


def test_answer_with_code_block_is_not_stalled():
    assert not G._looks_like_stalled_answer(
        "fai un gioco", "Ecco:\n```python\nprint(1)\n```"
    )


def test_non_create_request_is_not_stalled():
    assert not G._looks_like_stalled_answer("ciao come stai?", "Bene:")


def test_long_explanation_without_colon_is_not_stalled():
    assert not G._looks_like_stalled_answer("fammi un gioco", "Ho creato il file gioco.py.")


def test_bold_colon_intro_is_stalled():
    assert G._looks_like_stalled_answer("fammi un gioco", "**Salvataggio dello script nel workspace:**")
