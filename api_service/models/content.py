from dataclasses import dataclass
from typing import Optional, Dict


@dataclass
class ContentBlock:
    type: str  # "text", "image", "title", "subtitle", "list"
    content: str
    style: Optional[Dict] = None
