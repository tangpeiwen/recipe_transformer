import os
import logging
from pathlib import Path

import anthropic

from ..config import ROOT_DIR

LOGGER = logging.getLogger(__name__)
try:
    anthropic_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
except Exception as e:
    LOGGER.error(f"Failed to initialize Anthropic client: {e}")
    raise


def call_claude_api(prompt: str, content: str, max_tokens: int = 4000, temperature: float = 0.5):
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    try:
        message = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=max_tokens,
            temperature=temperature,
            system="""You are a helpful AI assistant that specializes in analyzing recipe information.
            You must respond ONLY with a valid JSON object.
            Do not include any explanatory text or markdown formatting.
            Ensure all string values are properly escaped.

            Expected JSON format:
            {
                "ingredients": ["ingredient1", "ingredient2"],
                "ingredients_with_quantity": [
                    {"name": "ingredient1", "quantity": "100g"},
                    {"name": "ingredient2", "quantity": "2pieces"}
                ],
                "seasonings": ["seasoning1", "seasoning2"],
                "seasonings_with_quantity": [
                    {"name": "seasoning1", "quantity": "1tbsp"},
                    {"name": "seasoning2", "quantity": "2tsp"}
                ],
                "steps": ["step1", "step2"],
                "type": "荤菜",
                "special_tips": "tips content"
            }
            """,
            messages=[
                {"role": "user", "content": [{"type": "text", "text": f"{prompt}\n\nRecipe content:\n{content}"}]}
            ],
        )

        return message.content
    except Exception as e:
        LOGGER.error(f"Error calling Claude API: {e}")
        return None
