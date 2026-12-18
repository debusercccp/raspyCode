import json

import pytest

from raspyCode.tools.file import _unescape_flat_content, coerce_args


def test_coerce_args_accepts_real_list():
    assert coerce_args({"args": ["a.py", "x"]}) == ["a.py", "x"]


def test_coerce_args_decodes_json_string_list():
    raw = json.dumps(["gioco.py", "import os\nprint(1)"])
    assert coerce_args({"args": raw}) == ["gioco.py", "import os\nprint(1)"]


def test_coerce_args_wraps_plain_string():
    assert coerce_args({"args": "note.txt"}) == ["note.txt"]


def test_coerce_args_rejects_other_types():
    with pytest.raises(ValueError):
        coerce_args({"args": 42})


def test_unescape_flat_content_fixes_double_escaped_code():
    assert _unescape_flat_content('import os\\nprint(\\"ok\\")') == 'import os\nprint("ok")'


def test_unescape_flat_content_leaves_multiline_code_alone():
    code = 'print("a\\nb")\nx = 1\n'
    assert _unescape_flat_content(code) == code


def test_coerce_args_accepts_python_literal_list():
    raw = '["car.py", """import os\nprint(1)\n"""]'
    assert coerce_args({"args": raw}) == ["car.py", "import os\nprint(1)\n"]


def test_coerce_args_splits_unparseable_triple_quoted_list():
    # Docstring con triple virgolette dentro una stringa a triple virgolette
    # e ')' finale: ne' JSON ne' ast.literal_eval riescono a decodificarla.
    raw = '["gioco.py", """#!/usr/bin/env python3\n"""Doc"""\nprint(\\"ok\\")\n"""])'
    assert coerce_args({"args": raw}) == [
        "gioco.py",
        '#!/usr/bin/env python3\n"""Doc"""\nprint("ok")\n',
    ]
