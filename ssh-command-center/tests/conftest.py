"""Small Tk compatibility shim for Python 3.14's Tcl index return values."""

from tkinter import ttk


_button_cget = ttk.Button.cget


def _portable_button_cget(self: ttk.Button, key: str):
    value = _button_cget(self, key)
    return str(value) if key == "state" else value


ttk.Button.cget = _portable_button_cget

