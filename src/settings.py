from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from loguru import logger


BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_PATH,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    supported_formats: str

    temp_files_path: Path = BASE_DIR / "src" / "backend" / "temp_files"
    models_path: Path = BASE_DIR / "models"

    # Модель: репозиторий, файл и закрепление версии
    gguf_repo: str = "unsloth/gemma-4-12b-it-GGUF"
    gguf_file: str = "gemma-4-12b-it-Q8_0.gguf"
    hf_token: str | None = None

    # llama-server
    llm_server_bin: str = "/app/llama-server"
    llm_port: int = 8080
    llm_context: int = 32768
    llm_parallel: int = 1
    llm_extra_args: str = "-ngl 99 -ctk q8_0 -ctv q8_0"

    # Клиент
    llm_base_url: str = "http://127.0.0.1:8080/v1"
    llm_api_key: str = "none"
    llm_model_name: str = "gemma-4-12b-it-Q8_0"
    llm_timeout: float = 600

    llm_max_chapter_segmentor_tokens: int = 4500
    llm_max_translator_tokens: int = 1200

    max_characters_text_tag: int = 400

    max_chapter_segmentor_workers: int = 2
    max_segmentor_workers: int = 4
    max_translate_workers: int = 6

    translator_retries_count: int = 2

    @property
    def supported_formats_set(self) -> set[str]:
        return {
            ext.strip().lower()
            for ext in self.supported_formats.split(",")
            if ext.strip()
        }


settings = Settings()


if __name__ == "__main__":
    print(settings.model_dump())
