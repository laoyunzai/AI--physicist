from pathlib import Path

from ai_scientist.latex_utils import (
    append_bibtex,
    bibliography_mode,
    collect_available_figures,
)


def test_bibliography_mode_detects_embedded_filecontents(tmp_path):
    tex = tmp_path / "template.tex"
    tex.write_text(
        "\\begin{filecontents}{references.bib}\n"
        "@article{existing,title={Existing}}\n"
        "\\end{filecontents}\n"
        "\\bibliography{references}\n",
        encoding="utf-8",
    )

    mode = bibliography_mode(tex)

    assert mode.kind == "embedded"
    assert mode.filename == "references.bib"


def test_bibliography_mode_detects_external_bibliography(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("@article{existing,title={Existing}}\n", encoding="utf-8")

    mode = bibliography_mode(tex)

    assert mode.kind == "external"
    assert mode.path == bib


def test_append_bibtex_supports_external_bibliography(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("@article{existing,title={Existing}}\n", encoding="utf-8")

    append_bibtex(tex, "@article{new,title={New}}\n")

    assert "@article{existing" in bib.read_text(encoding="utf-8")
    assert "@article{new" in bib.read_text(encoding="utf-8")


def test_collect_available_figures_includes_pdf_and_png(tmp_path):
    (tmp_path / "figure_a.png").write_text("png", encoding="utf-8")
    (tmp_path / "figure_b.pdf").write_text("pdf", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("notes", encoding="utf-8")

    figures = collect_available_figures(tmp_path)

    assert figures == ["figure_a.png", "figure_b.pdf"]