import os
import logging
from openai import OpenAI

LOGGER = logging.getLogger(__name__)


def call_gpt_api(prompt: str, content: str, max_tokens: int = 4000, temperature: float = 0.4):
    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url="https://api.tu-zi.com/v1",
    )

    try:
        message = client.chat.completions.create(
            # model="deepseek-chat",
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": """You are a helpful AI assistant that specializes in analyzing recipe information.
                    You must respond ONLY with a valid JSON object.
                    Do not include any explanatory text or markdown formatting.
                    Ensure all string values are properly escaped.""",
                },
                {"role": "user", "content": f"{prompt}\n\nRecipe content:\n{content}"},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            timeout=40,
        )

        return message.choices[0].message.content

    except Exception as e:
        LOGGER.error(f"Error calling openai API: {e}")
        return None
