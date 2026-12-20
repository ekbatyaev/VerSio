import zipfile
from io import BytesIO
from lxml import etree

XML_PARSER = etree.XMLParser(resolve_entities=False)


class DocumentDecodeError(Exception):
    """Файл не удалось разобрать: битый архив, нет нужных файлов, невалидный XML."""


def read_bytes(
    zf: zipfile.ZipFile,
    name: str,
) -> bytes:
    try:
        return zf.read(name)
    except KeyError as e:
        raise DocumentDecodeError(
            f"В архиве нет файла {name}"
        ) from e


def parse_xml(
    data: bytes,
    name: str,
) -> etree._ElementTree:
    try:
        return etree.parse(BytesIO(data), XML_PARSER)
    except etree.XMLSyntaxError as e:
        raise DocumentDecodeError(
            f"Невалидный XML в {name}: {e}"
        ) from e


def read_xml(
    zf: zipfile.ZipFile,
    name: str,
) -> etree._ElementTree:
    return parse_xml(read_bytes(zf, name), name)
