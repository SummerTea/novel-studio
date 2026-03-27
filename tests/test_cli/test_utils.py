import os
from unittest.mock import patch

from novel_studio.cli.utils import get_editor, print_success, print_error, print_info


def test_get_editor_from_env():
    with patch.dict(os.environ, {"EDITOR": "nano"}):
        assert get_editor() == "nano"


def test_get_editor_fallback_to_visual():
    with patch.dict(os.environ, {"VISUAL": "code"}, clear=False):
        os.environ.pop("EDITOR", None)
        assert get_editor() == "code"


def test_get_editor_default():
    with patch.dict(os.environ, {}, clear=True):
        assert get_editor() == "vim"


def test_print_functions_dont_error():
    print_success("test success")
    print_error("test error")
    print_info("test info")
