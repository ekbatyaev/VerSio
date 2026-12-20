import asyncio
import zipfile
from pathlib import Path
from typing import Callable
from src.schemas import Document, EpubDocument, XmlDocument, PptxDocument
from src.settings import settings, logger
from src.backend.decoder.formats import epub, html, pptx

Decoder = Callable[[Path], Document]
DECODERS: dict[str, Decoder] = {}


class DecodeError(Exception):
    """Файл не удалось разобрать: битый архив, нет нужных файлов, невалидный XML."""


def register_decoder(*extensions: str):
    def decorator(func: Decoder) -> Decoder:
        for ext in extensions:
            ext = ext.lower()
            if ext in DECODERS:
                raise ValueError(f"Декодер для {ext} уже зарегистрирован")
            DECODERS[ext] = func
        return func

    return decorator


@register_decoder(".epub")
def _decode_epub(path: Path) -> Document:
    try:

        with zipfile.ZipFile(path) as zf:
            opf_path = epub.find_opf(zf)
            opf = epub.read_xml(zf, opf_path)
            return EpubDocument(
                file_type=".epub",
                source_path=path,
                opf_path=opf_path,
                chapters=epub.read_chapters(zf, opf, opf_path),
                **epub.read_metadata(opf),
            )

    except FileNotFoundError as e:
        raise DecodeError(f"Файл не найден: {path}") from e
    except zipfile.BadZipFile as e:
        raise DecodeError(f"{path.name} не открывается как ZIP — это не EPUB") from e


@register_decoder(".html")
def _decode_html(path: Path) -> Document:
    try:
        html_metadata = html.read_metadata(path)

        return XmlDocument(
            file_type=".html",
            source_path=path,
            title=html_metadata.title_file,
            language=html_metadata.language,
            doctype=html_metadata.doctype,
            charset=html_metadata.charset,
            creators=[html_metadata.creator] if html_metadata.creator else [],
            source=html_metadata.source
        )

    except FileNotFoundError as e:
        raise DecodeError(f"Файл не найден: {path}") from e


@register_decoder(".pptx")
def _decode_pptx(path: Path) -> Document:
    try:
        with zipfile.ZipFile(path) as zf:
            presentation_path = pptx.find_presentation(zf)
            presentation = pptx.read_xml(zf, presentation_path)

            return PptxDocument(
                file_type=".pptx",
                source_path=path,
                presentation_path=presentation_path,
                slides=pptx.read_slides(
                    zf, presentation, presentation_path
                ),
                **pptx.read_metadata(zf),
            )

    except FileNotFoundError as e:
        raise DecodeError(f"Файл не найден: {path}") from e

    except zipfile.BadZipFile as e:
        raise DecodeError(
            f"{path.name} не открывается как ZIP — это не PPTX"
        ) from e


async def file_decoder(file_path: str | Path) -> Document:
    path = Path(file_path)
    extension = path.suffix.lower()

    decoders_set = set(DECODERS.keys())

    if decoders_set != settings.supported_formats_set:
        logger.warning(
            f"Описанные в .env форматы не совпадают с набором форматов декораторов:"
            f" {decoders_set ^ settings.supported_formats_set}"
        )

    decoder = DECODERS.get(extension)

    if decoder is None:
        raise ValueError(
            f"Неподдерживаемый формат файла для обработки: "
            f"{extension or 'без расширения'}"
        )

    logger.info(f"Декодирую {path.name} как {extension}")

    return await asyncio.to_thread(decoder, path)


async def main():
    book = await file_decoder(settings.temp_files_path / "html_text.html")
    from pprint import pprint
    pprint(book)
    # print("Название:", book.title)
    # print("Авторы:  ", book.creators)
    # print("Язык:    ", book.language)
    # print("Описание:", book.description)
    # print("OPF:     ", book.opf_path)
    # print("Главы в порядке чтения:")
    # for chapter in book.chapters:
    #     print(chapter.title)
    #     print(chapter.body())


if __name__ == "__main__":
    asyncio.run(main())
