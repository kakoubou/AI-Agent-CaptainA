from openai import OpenAI, APIConnectionError
from captaina.llm import Settings


class VisionClient:
    def __init__(self):
        self.settings = Settings()
        self.client = OpenAI(
            base_url=self.settings.vision_base_url,
            api_key=self.settings.vision_api_key or "not-needed",
        )

    def describe(self, image_b64: str, prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.settings.vision_model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                    ],
                }],
                max_tokens=1024,
            )
            return response.choices[0].message.content or ""
        except APIConnectionError:
            return f"[Error] Cannot connect to vision model ({self.settings.vision_base_url})"
