from src.routers import _get_translated_book
from src.settings import settings, logger
from src.backend.ai.models.init import load_models
from src.backend.ai.models.health import wait_for_models_api
import asyncio


async def service_init():
    logger.info("SERVICE INITIALIZING STARTED")

    await load_models()

    await wait_for_models_api()

    logger.info("SERVICE INITIALIZATION DONE")

    await _get_translated_book(
        settings.temp_files_path / "Molot_Vulkana.epub",
        "Russian",
        "English",
        0.4
    )

    # await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(service_init())
