import tkinter as tk
from collections.abc import Callable

from . import DnDEvent

class DnDWrapper:
    def drop_target_register(self, *dndtypes: str) -> None: ...
    def dnd_bind(
        self,
        sequence: str,
        func: Callable[[DnDEvent], object] | None = None,
        add: str | bool | None = None,
    ) -> str: ...

class Tk(tk.Tk, DnDWrapper): ...
