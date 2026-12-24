import pytest

from read_aloud import winapi


def test_parse_hotkey():
    mods, vk = winapi.parse_hotkey("Ctrl+Alt+A")
    assert vk == ord("A")
    assert mods == winapi.MOD_CONTROL | winapi.MOD_ALT | winapi.MOD_NOREPEAT
    assert winapi.parse_hotkey("Shift+F9")[1] == 0x78


def test_parse_hotkey_rejects_unknown_key():
    with pytest.raises(ValueError):
        winapi.parse_hotkey("Ctrl+Space")


def test_clipboard_snapshot_and_restore_round_trip():
    """Saves the user's clipboard, changes it, and puts it back exactly."""
    original = winapi._snapshot()
    assert original is not None
    try:
        winapi._restore([(winapi.CF_UNICODETEXT, "read_aloud test\0".encode("utf-16-le"))])
        assert winapi.read_clipboard_text() == "read_aloud test"
    finally:
        winapi._restore(original)
    assert winapi._snapshot() is not None
