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


def test_find_filename_from_assistant_prose():
    reply = "Salva il codice in un file, ad esempio `car_tui.py`.\n```python\nopen('x.txt')\n```"
    assert G._find_filename(G._strip_code_blocks(reply), "py") == "car_tui.py"


def test_find_filename_respects_extension():
    assert G._find_filename("installa da requirements.txt poi lancia gioco.py", "py") == "gioco.py"


BROKEN_JSON_CALL = (
    '```json\n{\n  "name": "file_write",\n  "arguments": {\n    "args": [\n'
    '      "bayes.rs",\n'
    '      "fn main() {\\n    println!(\\"A: {}", 1);\\n}"\n'
    "    ]\n  }\n}\n```"
)


def test_lenient_pseudo_tool_call_recovers_invalid_json():
    from raspyCode.services.llm_gateway_service import _lenient_pseudo_tool_call
    from raspyCode.tools.file import _unescape_flat_content

    name, arguments = _lenient_pseudo_tool_call(BROKEN_JSON_CALL)
    assert name == "file_write"
    path, content = arguments["args"]
    assert path == "bayes.rs"
    assert _unescape_flat_content(content) == 'fn main() {\n    println!("A: {}", 1);\n}\n'


def test_pseudo_tool_call_block_is_not_auto_saved():
    assert G._pick_code_block(BROKEN_JSON_CALL) is None
