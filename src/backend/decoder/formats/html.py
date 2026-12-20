from lxml import html
from pathlib import Path
from src.schemas import XmlMetadataParsing


def read_metadata(path: Path) -> XmlMetadataParsing:
    tree = html.parse(path)

    return XmlMetadataParsing(
        title_file=tree.xpath("string(//title)") or "",
        language=tree.xpath("string(//html/@lang)"),
        doctype=tree.docinfo.doctype or "",
        charset=tree.xpath("string(//meta/@charset)"),
        creator=tree.xpath('string(//meta[@name="author"]/@content)'),
        source=path.read_bytes()
    )
