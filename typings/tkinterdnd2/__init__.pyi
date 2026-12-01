from collections.abc import Callable
from typing import Protocol

from . import TkinterDnD as TkinterDnD
from .TkinterDnD import Tk as Tk

PRIVATE: str
NONE: str
ASK: str
COPY: str
MOVE: str
LINK: str
REFUSE_DROP: str

DND_TEXT: str
DND_FILES: str
DND_ALL: str
CF_UNICODETEXT: str
CF_TEXT: str
CF_HDROP: str

class DnDEvent(Protocol):
    data: str

class DnDWidget(Protocol):
    def drop_target_register(self, *dndtypes: str) -> None: ...
    def dnd_bind(
        self,
        sequence: str,
        func: Callable[[DnDEvent], object] | None = None,
        add: str | bool | None = None,
    ) -> str: ...
