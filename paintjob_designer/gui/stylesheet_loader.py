# coding: utf-8

from pathlib import Path


class StylesheetLoader:
    """Reads `.qss` files and caches them.

    `$qss_dir` in a stylesheet becomes the folder it lives in, so it can point
    at images next to it.
    """

    DIR_TOKEN = "$qss_dir"

    def __init__(self, qss_dir: Path | None = None) -> None:
        self._dir = qss_dir or Path(__file__).resolve().parent / "qss"
        self._cache: dict[str, str] = {}

    def load(self, name: str) -> str:
        if name not in self._cache:
            text = (self._dir / name).read_text(encoding="utf-8")
            self._cache[name] = text.replace(self.DIR_TOKEN, self._dir.resolve().as_posix())

        return self._cache[name]
