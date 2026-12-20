from pathlib import Path
from lxml import etree
from src.schemas import XmlDocument

XML_PARSER = etree.XMLParser(resolve_entities=False)


class HtmlEncodeError(Exception):
    """Файл не удалось собрать"""


def write_html(target: Path, book: XmlDocument) -> None:
    with open(target, "w", encoding=book.charset) as file:
        file.write(book.result.decode(book.charset))
