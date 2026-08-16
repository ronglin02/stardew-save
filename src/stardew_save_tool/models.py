"""Small immutable value objects shared by loader, parser, and renderers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import Element


@dataclass(frozen=True, slots=True)
class LoadedSave:
    """A validated XML save plus provenance needed in a report."""

    root: Element
    source: Path
    source_kind: str
    compression: str
    compressed_bytes: int
    xml_bytes: int
    sha256: str

