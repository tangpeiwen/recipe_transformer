from typing import Dict, Any, Optional

from .base import ContentSource


class PlainTextSource(ContentSource):
    """Handle manually pasted recipe notes, comments, and tips."""

    allows_empty_url = True

    def get_source_name(self) -> str:
        return "手动输入"

    def extract_url(self, text: str) -> Optional[str]:
        return None

    def extract_content(self, text: str) -> Dict[str, Any]:
        clean_text = text.strip()
        first_line = next((line.strip() for line in clean_text.splitlines() if line.strip()), "")
        title = first_line[:40] if first_line else "手动输入的菜谱笔记"

        return {
            "type": "笔记",
            "title": title,
            "images": [],
            "description": clean_text,
            "content_blocks": [],
        }
