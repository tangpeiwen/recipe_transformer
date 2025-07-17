from dataclasses import dataclass
from typing import Optional


@dataclass
class Ingredient:
    name: str
    amount: str
