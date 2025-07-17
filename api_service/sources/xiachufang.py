import requests
from typing import Dict, Any, Optional, List
import logging
import re
from dataclasses import dataclass
from bs4 import BeautifulSoup, Tag

from .base import ContentSource
from ..models.recipe import Ingredient
from ..models.content import ContentBlock

LOGGER = logging.getLogger(__name__)


class XiachufangSource(ContentSource):
    def get_source_name(self) -> str:
        return "下厨房"

    def extract_url(self, text: str) -> Optional[str]:
        url_pattern = r"(https?://www\.xiachufang\.com/recipe/\d+/)"
        match = re.search(url_pattern, text)
        return match.group(1) if match else None

    def extract_content(self, url: str) -> Dict[str, Any]:
        """提取下厨房菜谱内容"""
        try:
            LOGGER.info(f"Extracting content from Xiachufang URL: {url}")
            headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
            response = requests.get(url, headers=headers)
            soup = BeautifulSoup(response.text, "html.parser")

            # 提取标题
            title = self._extract_title(soup)

            # 提取主图
            cover_image = self._extract_cover_image(soup)

            # 提取简介
            description = self._extract_description(soup)

            # 提取配料表
            ingredients = self._extract_ingredients(soup)
            LOGGER.info(f"Extracted ingredients: {ingredients}")

            # 提取步骤
            content_blocks = self._extract_steps(soup)

            return {
                "type": "菜谱",
                "title": title,
                "images": [cover_image] if cover_image else [],
                "description": description,
                "content_blocks": content_blocks,
                "ingredients": ingredients,
            }
        except Exception as e:
            raise Exception(f"Failed to extract Xiachufang content: {e}")

    def _extract_title(self, soup) -> str:
        """提取标题"""
        title = soup.find("h1", class_="page-title")
        if title:
            return title.get_text(strip=True)
        return "Untitled Recipe"

    def _extract_cover_image(self, soup) -> Optional[str]:
        """提取主图"""
        cover = soup.find("div", class_="cover")
        if cover:
            img = cover.find("img")
            if img:
                return self._process_image_url(img)
        return None

    def _extract_description(self, soup) -> str:
        """提取简介"""
        desc = soup.find("div", class_="desc")
        if desc:
            return desc.get_text(strip=True)
        return ""

    def _extract_ingredients(self, soup) -> List[Ingredient]:
        ingredients = []
        ings_table = soup.find("div", class_="ings").find("table")
        if ings_table:
            for row in ings_table.find_all("tr"):
                name_cell = row.find("td", class_="name")
                unit_cell = row.find("td", class_="unit")
                if name_cell and unit_cell:
                    # 获取文本内容，移除多余空白
                    name = name_cell.get_text(strip=True)
                    amount = unit_cell.get_text(strip=True)
                    ingredients.append(Ingredient(name=name, amount=amount))

        return ingredients

    def _extract_steps(self, soup) -> List[ContentBlock]:
        """提取步骤"""
        blocks = []
        steps = soup.find("div", class_="steps")
        if steps:
            for step in steps.find_all("li", class_="container"):
                # 提取步骤文本
                text = step.find("p", class_="text")
                if text:
                    blocks.append(ContentBlock(type="text", content=text.get_text(strip=True)))

                # 提取步骤图片
                img = step.find("img")
                if img:
                    img_url = self._process_image_url(img)
                    if img_url:
                        blocks.append(ContentBlock(type="image", content=img_url))
        return blocks

    def _process_image_url(self, img_tag) -> Optional[str]:
        """处理图片URL，确保获取最高质量的图片"""
        src = img_tag.get("src")
        if not src:
            return None

        # 移除图片处理参数，获取原始图片
        original_url = re.sub(r"\?imageView2.*$", "", src)

        LOGGER.info(f"Processing image URL - original: {original_url}")

        try:
            # 验证URL
            result = requests.head(original_url)
            if result.status_code == 200:
                return original_url
            else:
                LOGGER.error(f"URL validation failed with status code {result.status_code}: {original_url}")
                return None
        except Exception as e:
            LOGGER.error(f"URL validation failed with error: {e}")
            return None
