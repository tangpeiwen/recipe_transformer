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
        # 支持PC版和移动版URL
        url_pattern = r"(https?://(?:www|m)\.xiachufang\.com/recipe/\d+/)"
        match = re.search(url_pattern, text)
        return match.group(1) if match else None

    def extract_content(self, url: str) -> Dict[str, Any]:
        """提取下厨房菜谱内容"""
        try:
            LOGGER.info(f"Extracting content from Xiachufang URL: {url}")
            
            # 将URL转换为移动版URL，以获取更好的内容结构
            mobile_url = self._convert_to_mobile_url(url)
            LOGGER.info(f"Using mobile URL for extraction: {mobile_url}")
            
            headers = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1"}
            response = requests.get(mobile_url, headers=headers)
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
            LOGGER.error(f"Failed to extract Xiachufang content: {e}", exc_info=True)
            raise Exception(f"Failed to extract Xiachufang content: {e}")

    def _convert_to_mobile_url(self, url: str) -> str:
        """将PC版URL转换为移动版URL"""
        return re.sub(r"https?://www\.", "https://m.", url)

    def _extract_title(self, soup) -> str:
        """提取标题"""
        # 移动版标题
        title = soup.find("h1", class_="recipe-name")
        if title:
            return title.get_text(strip=True)
            
        return "Untitled Recipe"

    def _extract_cover_image(self, soup) -> Optional[str]:
        """提取主图"""
        # 移动版主图
        cover = soup.select_one(".recipe-cover img")
        if cover:
            return self._process_image_url(cover)
                
        return None

    def _extract_description(self, soup) -> str:
        """提取简介"""
        # 移动版简介
        desc = soup.find("section", class_="recipe-desc")
        if desc:
            return desc.get_text(strip=True)
            
        return ""

    def _extract_ingredients(self, soup) -> List[Ingredient]:
        ingredients = []
        
        # 移动版用料
        ing_section = soup.find("section", id="ings")
        if ing_section:
            ing_lines = ing_section.find_all("a", class_="ing-line")
            for ing_line in ing_lines:
                name_div = ing_line.find("div", class_="ing-name")
                amount_div = ing_line.find("div", class_="ing-amount")
                if name_div and amount_div:
                    name = name_div.get_text(strip=True)
                    amount = amount_div.get_text(strip=True)
                    ingredients.append(Ingredient(name=name, amount=amount))
                    LOGGER.debug(f"Added ingredient: {name} - {amount}")

        return ingredients

    def _extract_steps(self, soup) -> List[ContentBlock]:
        """提取步骤"""
        blocks = []
        
        # 移动版步骤
        recipe_steps = soup.find("div", class_="recipe-steps")
        if recipe_steps:
            steps = recipe_steps.find_all("div", class_="step")
            for step in steps:
                # 提取步骤标题
                step_title = step.find("div", class_="sub-title")
                if step_title:
                    title_text = step_title.get_text(strip=True)
                    blocks.append(ContentBlock(
                        type="subtitle", 
                        content=title_text
                    ))
                    LOGGER.debug(f"Added step title: {title_text}")
                
                # 提取步骤图片
                img_div = step.find("div", class_="step-cover")
                if img_div:
                    img = img_div.find("img")
                    if img:
                        img_url = self._process_image_url(img)
                        if img_url:
                            blocks.append(ContentBlock(type="image", content=img_url))
                            LOGGER.debug(f"Added step image: {img_url}")
                
                # 提取步骤文本
                text = step.find("p", class_="step-text")
                if text:
                    text_content = text.get_text(strip=True)
                    blocks.append(ContentBlock(type="text", content=text_content))
                    LOGGER.debug(f"Added step text: {text_content}")
                    
        return blocks

    def _process_image_url(self, img_tag) -> Optional[str]:
        """处理图片URL，确保获取最高质量的图片"""
        src = img_tag.get("src")
        if not src:
            # 检查背景图片样式
            style = img_tag.get("style")
            if style:
                bg_match = re.search(r"background-image:url\((.*?)\)", style)
                if bg_match:
                    src = bg_match.group(1)
        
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
