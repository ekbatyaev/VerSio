import asyncio
from src.backend.ai.models.schemas import ModelInitConfig
from src.settings import settings, logger, BASE_DIR
from pathlib import Path
from huggingface_hub import hf_hub_download


MODELS_DIR = settings.models_path


async def download_model(config: ModelInitConfig) -> Path:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    model_path = MODELS_DIR / config.filename
    if model_path.is_file() and model_path.stat().st_size > 0:
        logger.info(f"MODEL EXISTS | {config.filename}")
        return model_path

    logger.info(f"START TO DOWNLOAD MODEL | {config.filename}")

    path = await asyncio.to_thread(
        hf_hub_download,
        repo_id=config.repo_name,
        filename=config.filename,
        local_dir=MODELS_DIR,
        token=settings.hf_token or None
    )

    logger.info(f"MODEL DOWNLOAD DONE | {path}")

    return Path(path)


async def load_model(repo_name: str, filename: str) -> Path:
    path_to_model: Path = await download_model(
        ModelInitConfig(
            repo_name=repo_name,
            filename=filename
        ))
    return path_to_model


async def load_models() -> None:
    logger.info("INITIALIZING OF MODELS HAVE STARTED")
    await asyncio.gather(
        load_model(
            repo_name=settings.main_model_repo,
            filename=settings.main_model_file
        ),
        load_model(
            repo_name=settings.sub_model_repo,
            filename=settings.sub_model_file
        ),
    )
    logger.info("INITIALIZING OF MODEL HAVE COMPLETED")


if __name__ == "__main__":
    asyncio.run(load_models())
