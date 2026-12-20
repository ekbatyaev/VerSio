from pathlib import Path
from pydantic import BaseModel, field_validator, Field
from src.settings import settings
from dataclasses import field
from lxml import etree
import re

BODY_RE = re.compile(rb"<body\b.*?</body>", re.S)


class Document(BaseModel):
    file_type: str
    source_path: Path
    title: str | None = None
    creators: list[str] = field(default_factory=list)
    language: str | None = None
    description: str | None = None

    @field_validator("file_type")
    @classmethod
    def check_supported(cls, value: str) -> str:
        value = value.lower()
        if value not in settings.supported_formats_set:
            raise ValueError(f"Неподдерживаемый формат: {value}")
        return value


class EpubChapter(BaseModel):
    index: int
    path: str
    manifest_id: str
    linear: bool = (
        True  # False — вспомогательная глава вне основного чтения (сноски и т.п.)
    )
    title: str | None = None  # первый заголовок главы — для логов и контекста перевода
    source: bytes = field(repr=False)  # исходный файл главы байт в байт
    result: bytes | None = field(
        default=None, repr=False
    )  # глава после твоей обработки

    def body(self) -> str:
        """<body …>…</body> как есть в файле, строкой."""
        return BODY_RE.search(self.source).group().decode("utf-8")

    def set_body(self, new_body: str) -> None:
        """Подставляет новый <body> на место старого. Всё вне body не трогается."""
        m = BODY_RE.search(self.source)
        self.result = (
            self.source[: m.start()] + new_body.encode("utf-8") + self.source[m.end():]
        )


class EpubDocument(Document):
    opf_path: str
    chapters: list[EpubChapter] = field(default_factory=list)


class XmlMetadataParsing(BaseModel):
    title_file: str
    language: str
    doctype: str = "1.0"
    charset: str = "utf-8"
    creator: str = None
    source: bytes


class XmlDocument(Document):
    doctype: str = "1.0"
    charset: str = "utf-8"

    source: bytes = field(repr=False)  # исходный файл байт в байт
    result: bytes | None = field(
        default=None, repr=False
    )

    def body(self) -> str:
        """<body …>…</body> как есть в файле, строкой."""
        return BODY_RE.search(self.source).group().decode(self.charset)

    def set_body(self, new_body: str) -> None:
        """Подставляет новый <body> на место старого. Всё вне body не трогается."""
        m = BODY_RE.search(self.source)
        self.result = (
            self.source[: m.start()] + new_body.encode(self.charset) + self.source[m.end():]
        )


class PptxSlide(BaseModel):
    index: int
    path: str
    slide_id: str
    relationship_id: str

    source: bytes = Field(repr=False)
    result: bytes | None = Field(default=None, repr=False)

    def xml(self) -> str:
        """Возвращает исходный XML слайда."""
        return self.source.decode("utf-8")

    def set_xml(self, new_xml: str) -> None:
        """Проверяет и сохраняет изменённый XML слайда."""
        result = new_xml.encode("utf-8")

        etree.fromstring(
            result,
            parser=etree.XMLParser(resolve_entities=False),
        )

        self.result = result


class PptxDocument(Document):
    presentation_path: str
    slides: list[PptxSlide] = field(default_factory=list)
