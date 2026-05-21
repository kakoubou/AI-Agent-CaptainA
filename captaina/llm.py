from pathlib import Path
from openai import OpenAI
from openai import APIConnectionError
from pydantic_settings import BaseSettings

_ENV_FILE = Path(__file__).parent.parent / ".env"


class Settings(BaseSettings):
    llm_base_url: str = "http://localhost:8080/v1"
    llm_model: str = "qwen2.5-14b"
    llm_temperature: float = 0.1
    llm_ctx_size: int = 16384

    vision_base_url: str = "http://localhost:8081/v1"
    vision_api_key: str = ""
    vision_model: str = ""          # 空字符串表示未配置
    vision_port: int = 8081
    vision_model_path: str = ""     # 视觉模型 GGUF 路径
    vision_mmproj_path: str = ""    # 多模态投影文件路径（VL 模型必须）

    model_config = {"env_file": str(_ENV_FILE)}


class LLMClient:
    def __init__(self):
        self.settings = Settings()
        self.client = OpenAI(
            base_url=self.settings.llm_base_url,
            api_key="not-needed",
        )

    def chat(self, messages: list[dict]) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.settings.llm_model,
                messages=messages,
                temperature=self.settings.llm_temperature,
            )
        except APIConnectionError:
            raise SystemExit(
                "\n[Error] Cannot connect to LLM service (localhost:8080).\n"
                "Run .\\start_llm.ps1 in the project directory first.\n"
            )
        return response.choices[0].message.content or ""
