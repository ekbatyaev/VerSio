import asyncio
import httpx
from src.settings import settings, logger


async def wait_for_model(
    url: str,
    timeout: int = 600,
) -> None:
    logger.info(f"WAITING FOR MODEL | {url}")

    async with asyncio.timeout(timeout):
        async with httpx.AsyncClient(timeout=5.0) as client:
            while True:
                try:
                    response = await client.get(f"{url}/health")

                    if response.status_code == 200:
                        logger.info(f"MODEL READY | {url}")
                        return

                except httpx.RequestError:
                    pass

                await asyncio.sleep(2)


async def wait_for_models_api() -> None:
    await asyncio.gather(
        wait_for_model(settings.main_model_url),
        wait_for_model(settings.sub_model_url),
    )
