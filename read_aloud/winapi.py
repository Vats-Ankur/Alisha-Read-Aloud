"""Small Windows helpers: grab the selected text, global hotkey, mouse and cursor state.

Grabbing the selection works by asking the focused app to copy (Ctrl+C), reading the copied
text, then putting the user's previous clipboard contents back.
"""

from __future__ import annotations

import ctypes
import threading
import time
from ctypes import wintypes
from typing import Callable

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

HANDLE, UINT, BOOL, SIZE_T, LPVOID = wintypes.HANDLE, wintypes.UINT, wintypes.BOOL, ctypes.c_size_t, ctypes.c_void_p

for name, res, args in [
    ("OpenClipboard", BOOL, [wintypes.HWND]),
    ("CloseClipboard", BOOL, []),
    ("EmptyClipboard", BOOL, []),
    ("EnumClipboardFormats", UINT, [UINT]),
    ("GetClipboardData", HANDLE, [UINT]),
    ("SetClipboardData", HANDLE, [UINT, HANDLE]),
    ("GetClipboardSequenceNumber", wintypes.DWORD, []),
    ("GetAsyncKeyState", ctypes.c_short, [ctypes.c_int]),
    ("keybd_event", None, [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]),
    ("RegisterHotKey", BOOL, [wintypes.HWND, ctypes.c_int, UINT, UINT]),
    ("UnregisterHotKey", BOOL, [wintypes.HWND, ctypes.c_int]),
    ("GetMessageW", BOOL, [ctypes.POINTER(wintypes.MSG), wintypes.HWND, UINT, UINT]),
    ("PostThreadMessageW", BOOL, [wintypes.DWORD, UINT, wintypes.WPARAM, wintypes.LPARAM]),
    ("LoadCursorW", HANDLE, [wintypes.HINSTANCE, LPVOID]),
    ("GetDoubleClickTime", UINT, []),
    ("GetForegroundWindow", wintypes.HWND, []),
    ("GetWindowThreadProcessId", wintypes.DWORD, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]),
]:
    fn = getattr(user32, name)
    fn.restype, fn.argtypes = res, args

for name, res, args in [
    ("GlobalAlloc", HANDLE, [UINT, SIZE_T]),
    ("GlobalLock", LPVOID, [HANDLE]),
    ("GlobalUnlock", BOOL, [HANDLE]),
    ("GlobalSize", SIZE_T, [HANDLE]),
    ("GlobalFree", HANDLE, [HANDLE]),
    ("GetCurrentThreadId", wintypes.DWORD, []),
    ("GetCurrentProcessId", wintypes.DWORD, []),
]:
    fn = getattr(kernel32, name)
    fn.restype, fn.argtypes = res, args

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
# Formats whose data is not plain memory (bitmaps, metafiles, owner-drawn): cannot be copied back.
NOT_MEMORY = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}
SNAPSHOT_LIMIT = 64 * 1024 * 1024

VK_LBUTTON, VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x01, 0x10, 0x11, 0x12, 0x5B, 0x5C
KEYEVENTF_KEYUP = 0x0002
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012


# --- clipboard ------------------------------------------------------------
def _open_clipboard(tries: int = 20) -> bool:
    for _ in range(tries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.025)   # another program has it open
    return False


def _snapshot() -> list[tuple[int, bytes]] | None:
    if not _open_clipboard():
        return None
    saved, total, fmt = [], 0, 0
    try:
        while fmt := user32.EnumClipboardFormats(fmt):
            if fmt in NOT_MEMORY or 0x200 <= fmt <= 0x3FF:
                continue
            handle = user32.GetClipboardData(fmt)
            if not handle:
                continue
            size = kernel32.GlobalSize(handle)
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                continue
            try:
                total += size
                if total > SNAPSHOT_LIMIT:
                    return None   # too large to keep; leave the clipboard as the copy left it
                saved.append((fmt, ctypes.string_at(ptr, size)))
            finally:
                kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()
    return saved


def _restore(saved: list[tuple[int, bytes]]) -> None:
    if not _open_clipboard():
        return
    try:
        user32.EmptyClipboard()
        for fmt, data in saved:
            handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, max(len(data), 1))
            ptr = kernel32.GlobalLock(handle)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(fmt, handle):
                kernel32.GlobalFree(handle)
    finally:
        user32.CloseClipboard()


def read_clipboard_text() -> str:
    if not _open_clipboard():
        return ""
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(ptr) if ptr else ""
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


# --- selection --------------------------------------------------------------
def _key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def wait_for_modifiers_released(timeout: float = 1.5) -> None:
    """The hotkey's Ctrl/Alt may still be held; Ctrl+C must not become Ctrl+Alt+C."""
    end = time.monotonic() + timeout
    while time.monotonic() < end and any(_key_down(k) for k in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)):
        time.sleep(0.02)


def _send_ctrl_c() -> None:
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(ord("C"), 0, 0, 0)
    user32.keybd_event(ord("C"), 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def grab_selected_text(timeout: float = 0.6) -> str:
    """Copy the selection in the focused app and return it; the user's clipboard is restored.

    Returns "" when nothing is selected (the app did not copy anything)."""
    wait_for_modifiers_released()
    saved = _snapshot()
    before = user32.GetClipboardSequenceNumber()
    _send_ctrl_c()
    end = time.monotonic() + timeout
    while user32.GetClipboardSequenceNumber() == before and time.monotonic() < end:
        time.sleep(0.015)
    if user32.GetClipboardSequenceNumber() == before:
        return ""
    time.sleep(0.03)   # let the app finish putting all its formats on the clipboard
    text = read_clipboard_text()
    if saved is not None:
        _restore(saved)
    return text


# --- mouse and windows ----------------------------------------------------------
def left_button_down() -> bool:
    return _key_down(VK_LBUTTON)


def double_click_ms() -> int:
    return user32.GetDoubleClickTime()


user32.GetClassNameW.restype, user32.GetClassNameW.argtypes = ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowRect.restype, user32.GetWindowRect.argtypes = BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetCursorPos.restype, user32.GetCursorPos.argtypes = BOOL, [ctypes.POINTER(wintypes.POINT)]
user32.WindowFromPoint.restype, user32.WindowFromPoint.argtypes = wintypes.HWND, [wintypes.POINT]
user32.GetAncestor.restype, user32.GetAncestor.argtypes = wintypes.HWND, [wintypes.HWND, UINT]
GA_ROOT = 2


def window_is_own(hwnd: int) -> bool:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value == kernel32.GetCurrentProcessId()


def window_under_cursor() -> int:
    """The top-level window under the mouse pointer."""
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    hwnd = user32.WindowFromPoint(pt)
    return int(user32.GetAncestor(hwnd, GA_ROOT) or 0) if hwnd else 0


def window_class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def window_rect(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def foreground_is_own_process() -> bool:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value == kernel32.GetCurrentProcessId()


# --- global hotkey ----------------------------------------------------------
_MODS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT, "shift": MOD_SHIFT, "win": MOD_WIN}


def parse_hotkey(text: str) -> tuple[int, int]:
    """'Ctrl+Alt+A' -> (modifiers, virtual key). Letters, digits and F1-F12."""
    *mods, key = [p.strip().lower() for p in text.split("+")]
    modifiers = MOD_NOREPEAT
    for m in mods:
        modifiers |= _MODS[m]
    if len(key) == 1 and key.isalnum():
        vk = ord(key.upper())
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError(f"Unsupported hotkey key: {key}")
    return modifiers, vk


class HotkeyThread(threading.Thread):
    """Registers a system-wide hotkey and calls on_press (from this thread) when it is pressed."""

    def __init__(self, hotkey: str, on_press: Callable[[], None], on_fail: Callable[[str], None]):
        super().__init__(daemon=True, name="read-aloud-hotkey")
        self.hotkey, self.on_press, self.on_fail = hotkey, on_press, on_fail
        self._thread_id = 0

    def run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        modifiers, vk = parse_hotkey(self.hotkey)
        if not user32.RegisterHotKey(None, 1, modifiers, vk):
            self.on_fail(f"{self.hotkey} is already used by another program.")
            return
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    self.on_press()
        finally:
            user32.UnregisterHotKey(None, 1)

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
