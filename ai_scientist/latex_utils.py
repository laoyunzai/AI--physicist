import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BibliographyMode:
    kind: str
    filename: str
    path: Path | None


def bibliography_mode(template_path: str | Path) -> BibliographyMode:
    path = Path(template_path)
    text = path.read_text(encoding="utf-8")
    embedded = re.search(
        r"\\begin\{filecontents\}\{([^}]+\.bib)\}",
        text,
        re.DOTALL,
    )
    if embedded:
        return BibliographyMode("embedded", embedded.group(1), None)

    external = re.search(r"\\bibliography\{([^}]+)\}", text)
    if external:
        first_name = external.group(1).split(",")[0].strip()
        filename = first_name if first_name.endswith(".bib") else f"{first_name}.bib"
        return BibliographyMode("external", filename, path.parent / filename)

    raise ValueError(f"No bibliography declaration found in {path}")


def append_bibtex(template_path: str | Path, bibtex: str) -> None:
    path = Path(template_path)
    mode = bibliography_mode(path)
    if mode.kind == "embedded":
        text = path.read_text(encoding="utf-8")
        marker = r"\end{filecontents}"
        if marker not in text:
            raise ValueError(f"Embedded bibliography marker missing in {path}")
        path.write_text(text.replace(marker, f"{bibtex.rstrip()}\n{marker}", 1), encoding="utf-8")
        return

    if mode.path is None:
        raise ValueError(f"External bibliography path missing for {path}")
    existing = mode.path.read_text(encoding="utf-8") if mode.path.exists() else ""
    mode.path.write_text(f"{existing.rstrip()}\n\n{bibtex.rstrip()}\n", encoding="utf-8")


def collect_available_figures(folder: str | Path) -> list[str]:
    extensions = {".png", ".pdf", ".jpg", ".jpeg"}
    return sorted(
        item.name
        for item in Path(folder).iterdir()
        if item.is_file() and item.suffix.lower() in extensions
    )