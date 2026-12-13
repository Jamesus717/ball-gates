"""The format registry: one file per kind of video in this folder.

A format file defines `FORMAT = Format(...)`: its name, the file-name prefix, whether it goes to
YouTube first (priority) and a make(ctx) function that finds a video, builds its metadata and calls
ctx.emit(...) (batch.py's Ctx: writes the JSON, renders, writes the .meta.json, updates the history
and the themes log). To add a format, copy formats/rings.py, change it and its simulation, and drop
it in this folder: it is found automatically, and the daily run (batch.py --daily 3) can pick it.
"""
import importlib
import pkgutil
from dataclasses import dataclass
from typing import Callable


@dataclass
class Format:
    name: str                 # what --format takes and what meta.json / history call it
    prefix: str               # video file names start with this (buffer_post tells formats apart by it)
    slot: int                 # position in a colour-trial's daily rotation (unique per format)
    make: Callable            # make(ctx) -> None; calls ctx.emit(...) once per video made
    priority: bool = True     # True: goes to YouTube first (never skipped for the daily cap)
    daily: bool = True        # True: the daily pick may choose it


def load():
    """{name: Format} for every module in this package that has a FORMAT."""
    out = {}
    for mod in pkgutil.iter_modules(__path__):
        f = getattr(importlib.import_module(f"{__name__}.{mod.name}"), "FORMAT", None)
        if f:
            out[f.name] = f
    return dict(sorted(out.items(), key=lambda kv: kv[1].slot))


REGISTRY = load()
PREFIXES = tuple(f.prefix for f in REGISTRY.values() if f.priority)
