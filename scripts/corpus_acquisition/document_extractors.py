"""Text and basic equation extraction helpers for user-provided documents."""
from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def normalize_document(text: str) -> str:
    # Preserve line and mathematical-symbol structure; normalize only unsafe whitespace.
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = text.replace("\u00a0", " ")
    lines = [re.sub(r"[\t ]+", " ", line).rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


class TextHTML(HTMLParser):
    DROP = {"script", "style", "noscript", "svg"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "td", "th", "pre"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.drop = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.DROP:
            self.drop += 1
        if tag in self.BLOCK and not self.drop:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.DROP and self.drop:
            self.drop -= 1
        if tag in self.BLOCK and not self.drop:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.drop:
            self.parts.append(data)


def _local(node: ET.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]


def _math_text(node: ET.Element) -> str:
    """Convert common Office Math structures into readable LaTeX-like notation."""
    tag = _local(node)
    if tag == "r":
        return "".join(x.text or "" for x in node.iter() if _local(x) == "t")
    if tag == "f":
        num = next((x for x in node if _local(x) == "num"), None)
        den = next((x for x in node if _local(x) == "den"), None)
        return f"\\frac{{{_math_text(num) if num is not None else ''}}}{{{_math_text(den) if den is not None else ''}}}"
    if tag in {"sSup", "sSub", "sSubSup"}:
        base = next((x for x in node if _local(x) == "e"), None)
        sub = next((x for x in node if _local(x) == "sub"), None)
        sup = next((x for x in node if _local(x) == "sup"), None)
        value = _math_text(base) if base is not None else ""
        if sub is not None:
            value += f"_{{{_math_text(sub)}}}"
        if sup is not None:
            value += f"^{{{_math_text(sup)}}}"
        return value
    if tag == "rad":
        expr = next((x for x in node if _local(x) == "e"), None)
        degree = next((x for x in node if _local(x) == "deg"), None)
        inner = _math_text(expr) if expr is not None else ""
        return f"\\sqrt{{{inner}}}" if degree is None else f"\\sqrt[{_math_text(degree)}]{{{inner}}}"
    if tag == "nary":
        props = next((x for x in node if _local(x) == "naryPr"), None)
        symbol = "\\sum"
        if props is not None:
            chr_node = next((x for x in props if _local(x) == "chr"), None)
            if chr_node is not None:
                value = next(iter(chr_node.attrib.values()), "")
                symbol = {"∫": "\\int", "∑": "\\sum", "∏": "\\prod"}.get(value, value or symbol)
        sub = next((x for x in node if _local(x) == "sub"), None)
        sup = next((x for x in node if _local(x) == "sup"), None)
        expr = next((x for x in node if _local(x) == "e"), None)
        if sub is not None:
            symbol += f"_{{{_math_text(sub)}}}"
        if sup is not None:
            symbol += f"^{{{_math_text(sup)}}}"
        return symbol + (f" { _math_text(expr) }" if expr is not None else "")
    if tag in {"oMath", "oMathPara", "e", "num", "den", "sub", "sup", "deg", "arg", "lim"}:
        return "".join(_math_text(child) for child in node)
    if tag.endswith("Pr") or tag in {"ctrlPr", "rPr", "fPr", "sSupPr", "sSubPr", "radPr", "naryPr"}:
        return ""
    if tag == "t":
        return node.text or ""
    return "".join(_math_text(child) for child in node)


def _paragraph_text(paragraph: ET.Element) -> str:
    plain = "".join((n.text or "") for n in paragraph.iter() if n.tag.startswith("{" + W_NS + "}") and _local(n) in {"t", "instrText"})
    equations = ["$" + _math_text(n) + "$" for n in paragraph.iter() if n.tag == "{" + M_NS + "}oMath"]
    if equations:
        plain = (plain + " " if plain else "") + " ".join(equations)
    return plain


def read_docx(path: Path) -> tuple[str, bool]:
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = {"w": W_NS}
    body = root.find("w:body", ns)
    if body is None:
        return "", any(n.startswith("word/media/") for n in names)
    blocks: list[str] = []
    for child in list(body):
        tag = _local(child)
        if tag == "p":
            blocks.append(_paragraph_text(child))
        elif tag == "tbl":
            for row in child.findall(".//w:tr", ns):
                cells = [_paragraph_text(p) for cell in row.findall("w:tc", ns) for p in cell.findall("w:p", ns)]
                blocks.append(" | ".join(cells))
    return "\n".join(blocks), any(n.startswith("word/media/") for n in names)


def read_pdf(path: Path) -> tuple[str, str, bool]:
    """Return text, parser name and whether the file contains embedded images."""
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(path))
        pages = [page.get_text("text") for page in doc]
        has_images = any(page.get_images(full=True) for page in doc)
        doc.close()
        return "\n\n".join(pages), "pymupdf", has_images
    except ImportError:
        pass
    try:
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(str(path))
        pages, has_images = [], False
        for page in reader.pages:
            pages.append(page.extract_text() or "")
            resources = page.get("/Resources")
            xobjects = resources.get("/XObject") if resources else None
            if xobjects:
                for ref in xobjects.get_object().values():
                    obj = ref.get_object()
                    if obj.get("/Subtype") == "/Image":
                        has_images = True
                        break
        return "\n\n".join(pages), "pypdf", has_images
    except ImportError:
        raise RuntimeError("PDF support requires optional package 'pymupdf' or 'pypdf'")


def extract(path: Path) -> tuple[str, str, bool]:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".markdown", ".rst", ".tex"}:
        return path.read_text(encoding="utf-8-sig", errors="replace"), "plain-text", False
    if suffix in {".html", ".htm"}:
        parser = TextHTML()
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        return "".join(parser.parts), "html-parser", False
    if suffix == ".docx":
        text, has_images = read_docx(path)
        return text, "docx-xml", has_images
    if suffix == ".pdf":
        return read_pdf(path)
    raise ValueError(f"Unsupported format: {suffix}")
