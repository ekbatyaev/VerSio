import zipfile
import posixpath
from urllib.parse import unquote
from lxml import etree
from src.schemas import PptxSlide
from src.settings import logger
from src.backend.decoder.formats.functions import read_xml, read_bytes, parse_xml, DocumentDecodeError

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "dc": "http://purl.org/dc/elements/1.1/",
}


def find_presentation(zf: zipfile.ZipFile) -> str:
    rels = read_xml(zf, "_rels/.rels")

    for item in rels.iterfind("rel:Relationship", NS):
        if (
            item.get("Type", "").endswith("/officeDocument")
            and item.get("TargetMode") != "External"
        ):
            target = item.get("Target")

            if target:
                return posixpath.normpath(
                    unquote(target).lstrip("/")
                )

    raise DocumentDecodeError(
        "Не найден главный файл презентации"
    )


def read_slides(
    zf: zipfile.ZipFile,
    presentation: etree._ElementTree,
    presentation_path: str,
) -> list[PptxSlide]:

    presentation_dir = posixpath.dirname(presentation_path)

    rels_path = posixpath.join(
        presentation_dir,
        "_rels",
        posixpath.basename(presentation_path) + ".rels",
    )

    rels = read_xml(zf, rels_path)

    relationships = {
        item.get("Id"): item
        for item in rels.iterfind("rel:Relationship", NS)
        if item.get("TargetMode") != "External"
    }

    slides = []

    for item in presentation.iterfind("p:sldIdLst/p:sldId", NS):
        rel_id = item.get(f"{{{NS['r']}}}id")

        relationship = relationships.get(rel_id)

        if relationship is None:
            raise DocumentDecodeError(
                f"Не найдена связь слайда {rel_id}"
            )

        target = unquote(relationship.get("Target", ""))

        if not target:
            raise DocumentDecodeError(
                f"Не указан путь слайда {rel_id}"
            )

        path = posixpath.normpath(
            target.lstrip("/")
            if target.startswith("/")
            else posixpath.join(presentation_dir, target)
        )

        source = read_bytes(zf, path)

        # Проверяем корректность XML, не меняя source.
        parse_xml(source, path)

        slide = PptxSlide(
            index=len(slides),
            path=path,
            slide_id=item.get("id"),
            relationship_id=rel_id,
            source=source,
        )

        logger.debug(f"[{slide.index}] {slide.path}")

        slides.append(slide)

    if not slides:
        raise DocumentDecodeError("В презентации нет слайдов")

    return slides


def read_metadata(zf: zipfile.ZipFile) -> dict:
    path = "docProps/core.xml"

    if path not in zf.namelist():
        return {
            "title": None,
            "creators": [],
            "language": None,
            "description": None,
        }

    tree = read_xml(zf, path)

    return {
        "title": tree.findtext("dc:title", namespaces=NS),
        "creators": [
            item.text
            for item in tree.findall("dc:creator", NS)
            if item.text
        ],
        "language": tree.findtext("dc:language", namespaces=NS),
        "description": tree.findtext("dc:description", namespaces=NS),
    }
