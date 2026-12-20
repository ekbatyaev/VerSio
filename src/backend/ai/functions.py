import asyncio
from typing import Callable, Awaitable
from src.schemas import Book, EpubBook, XmlBook
from src.settings import logger, settings
from src.backend.ai.schemas import EpubBodyTagsHiding, TranslateBatch
from src.backend.ai.formats.epub import process_tags, restore_tags
from src.backend.ai.agents.translator.functions import translate_text
from src.backend.ai.agents.segmentor.functions import cut_piece_into_parts

Processor = Callable[[Book, str, str, float], Awaitable[Book]]
PROCESSORS: dict[str, Processor] = {}

segmentor_semaphore = asyncio.Semaphore(settings.max_segmentor_workers)


class ProcessingError(Exception):
    """Файл не удалось обработать."""


def register_processor(*extensions: str):
    def decorator(func: Processor) -> Processor:
        for ext in extensions:
            ext = ext.lower()
            if ext in PROCESSORS:
                raise ValueError(f"Обработчик формата для {ext} уже зарегистрирован")
            PROCESSORS[ext] = func
        return func

    return decorator


@register_processor(".epub")
async def _process_epub(
    book: EpubBook,
    language_from_translate: str,
    language_to_translate: str,
    temperature: float,
) -> EpubBook:
    n = len(book.chapters)
    done_chapters = 0

    async def process_chapter(i: int, chapter) -> None:
        nonlocal done_chapters
        logger.info(f"Старт обработки {i} из {n} частей документа")
        body: str = chapter.body()
        tags_result: EpubBodyTagsHiding = await process_tags(body)
        restored_body = restore_tags(tags_result)
        if restored_body != body:
            logger.warning(
                f"Разметка в файле была заменена (глава {i}).\n"
                f"Собранная версия:\n{restored_body}Оригинальная версия:\n{body}"
            )
        async with segmentor_semaphore:
            batches_to_translate: list[TranslateBatch] = await cut_piece_into_parts(
                tags_result.text_segments, settings.llm_max_chapter_segmentor_tokens
            )

        await translate_text(
            batches=batches_to_translate,
            language_from=language_from_translate,
            language_to=language_to_translate,
            book_description=book.description,
            temperature=temperature,
        )

        new_body = restore_tags(tags_result)
        chapter.set_body(new_body)

        done_chapters += 1
        logger.info(f"Глава {i}/{n} полностью готова (завершено глав: {done_chapters}/{n})")

    await asyncio.gather(
        *(process_chapter(i, chapter) for i, chapter in enumerate(book.chapters, start=1))
    )

    return book


@register_processor(".html")
async def _process_html(
    book: XmlBook,
    language_from_translate: str,
    language_to_translate: str,
    temperature: float,
) -> XmlBook:

    logger.info(f"Старт обработки документа")

    body: str = book.body()
    tags_result: EpubBodyTagsHiding = await process_tags(body)
    restored_body = restore_tags(tags_result)

    if restored_body != body:
        logger.warning(
            f"Разметка в файле была заменена.\n"
            f"Собранная версия:\n{restored_body}Оригинальная версия:\n{body}"
        )

    async with segmentor_semaphore:
        batches_to_translate: list[TranslateBatch] = await cut_piece_into_parts(
            tags_result.text_segments, settings.llm_max_segmentor_tokens
        )

    await translate_text(
        batches=batches_to_translate,
        language_from=language_from_translate,
        language_to=language_to_translate,
        book_description=book.description,
        temperature=temperature,
    )

    new_body = restore_tags(tags_result)
    book.set_body(new_body)

    logger.info(f"Файл полностью переведен")
    return book


async def ai_process(
    book: Book,
    language_from_translate: str,
    language_to_translate: str,
    temperature: float,
) -> Book:

    processor = PROCESSORS.get(book.file_type)

    if processor is None:
        raise ValueError(
            f"Неподдерживаемый формат файла для обработки: "
            f"{book.file_type or 'без расширения'}"
        )

    logger.info(f"Обрабатываю {book.source_path} как {book.file_type}")

    return await processor(
        book, language_from_translate, language_to_translate, temperature
    )


async def main():
    pass


if __name__ == "__main__":
    asyncio.run(main())
