"""Publish complete files to readers on the same filesystem."""

from pathlib import Path
from tempfile import NamedTemporaryFile


def write_text_atomically(path: Path, text: str) -> None:
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
