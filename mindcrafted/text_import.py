"""TXT and Markdown import, plus the shared step from raw text to clean lessons."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re

MAX_TEXT_BYTES = 2 * 1024 * 1024
MAX_MARKDOWN_CHARS = 300_000
MIN_LETTERS = 60
EXTENSIONS = (".txt", ".md", ".markdown")


class TextImportError(ValueError):
    """Error apto para mostrar directamente al estudiante."""


@dataclass(frozen=True)
class TextImportResult:
    markdown: str
    filename: str
    characters: int
    sections: int
    encoding: str
    truncated: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def safe_filename(filename: str) -> str:
    name = re.sub(r"[\x00-\x1f]+", " ", Path((filename or "apuntes.txt").replace("\\", "/")).name).strip()
    return name[:220] or "apuntes.txt"


def decode(data: bytes) -> tuple[str, str]:
    for bom, encoding in ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if data.startswith(bom):
            try:
                return data.decode(encoding), encoding
            except UnicodeDecodeError as error:
                raise TextImportError("El archivo de texto está dañado o incompleto") from error
    if b"\x00" in data:
        raise TextImportError("El archivo no es texto. Guárdalo como .txt o .md, o sube el PDF original")
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        # Notes saved by older Windows editors; every byte is still a character.
        return data.decode("cp1252", errors="replace"), "windows-1252"


def import_text(data: bytes, filename: str) -> TextImportResult:
    filename = safe_filename(filename)
    if not filename.lower().endswith(EXTENSIONS):
        raise TextImportError("El archivo debe tener extensión .txt o .md")
    if len(data) > MAX_TEXT_BYTES:
        raise TextImportError(f"El archivo supera el límite de {MAX_TEXT_BYTES // (1024 * 1024)} MB")
    if not data.strip():
        raise TextImportError("El archivo está vacío")
    text, encoding = decode(data)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    letters = sum(c.isalpha() for c in text)
    if letters < MIN_LETTERS:
        raise TextImportError(f"El archivo tiene muy poco texto: se necesitan al menos {MIN_LETTERS} letras")
    if text.count("�") > len(text) * .02 or letters < len(text) * .35:
        raise TextImportError("El contenido no parece texto legible. Comprueba el archivo y vuelve a subirlo")
    truncated = len(text) > MAX_MARKDOWN_CHARS
    if truncated:
        text = text[:MAX_MARKDOWN_CHARS].rsplit("\n", 1)[0]
    if not re.search(r"^# [^#]", text, re.M):
        title = re.sub(r"[_-]+", " ", Path(filename).stem).strip() or "Mis apuntes"
        text = f"# {title}\n\n{text}"
    return TextImportResult(text + "\n", filename, len(text), len(re.findall(r"^## ", text, re.M)), encoding, truncated)


def clean_inline(text: str) -> str:
    """Remove Markdown emphasis and links so that quotes read like the student's own words."""
    text = re.sub(r"!?\[([^\]\n]+)\]\([^)\n]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__|`)", "", text)
    return re.sub(r"(?<![\w*])[*_]([^*_\n]+)[*_](?![\w*])", r"\1", text)


def clean_lessons(chunks: list[dict]) -> list[dict]:
    """Lessons with plain-text content: no markup, one bullet style, wrapped lines rejoined."""
    lessons = []
    for chunk in chunks:
        lines: list[str] = []
        for raw in clean_inline(chunk.get("content") or "").splitlines():
            line = re.sub(r"^\s*(?:#{1,6}\s+|>\s?)", "", raw).strip()
            line = re.sub(r"^[-*+•▪●◦‣]\s+", "• ", line)
            if lines and lines[-1] and line[:1].islower() and lines[-1][-1] not in ".:;!?" and not lines[-1].startswith("• "):
                lines[-1] += " " + line
            else:
                lines.append(line)
        content = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        if content:
            lessons.append({"id": chunk.get("id") or f"chunk-{len(lessons) + 1}", "title": chunk.get("title") or "Apuntes", "content": content})
    return lessons


def as_single_lesson(text: str, title: str = "") -> list[dict]:
    """Plain notes without '##' sections are one lesson, never an empty course."""
    match = re.search(r"^# ([^#].*)$", text, re.M)
    body = (text[:match.start()] + text[match.end():] if match else text).strip()
    return [{"id": "chunk-1", "title": (title or (match[1].strip() if match else "") or "Apuntes")[:200], "content": body}] if body else []
