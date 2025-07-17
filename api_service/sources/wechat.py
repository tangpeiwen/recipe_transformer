import requests
import re
from typing import Dict, Any, Optional, List
import logging
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from .base import ContentSource
from ..models.content import ContentBlock

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# @dataclass
# class ContentBlock:
#     type: str  # "text", "image", "title", "subtitle", "list"
#     content: str
#     style: dict = None


class WechatSource(ContentSource):
    def get_source_name(self) -> str:
        return "微信公众号"

    def extract_url(self, text: str) -> Optional[str]:
        url_pattern = r"(https?://mp\.weixin\.qq\.com/[^\s]+)"
        match = re.search(url_pattern, text)
        return match.group(1) if match else None

    def extract_content(self, url: str) -> Dict[str, Any]:
        """
        提取微信文章内容

        Args:
            url: 微信文章URL

        Returns:
            Tuple[str, List[str], str]: (标题, 图片URL列表, 描述)
        """
        try:
            LOGGER.info(f"Extracting content from WeChat URL: {url}")
            headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
            response = requests.get(url, headers=headers)
            soup = BeautifulSoup(response.text, "html.parser")

            title = self._extract_title(soup)
            description = self._extract_description(soup)
            images = self._extract_images(soup)
            content_blocks = self._extract_content_blocks(soup)  # 添加这行

            # return title, images, description
            return {
                "type": "图文",
                "images": images,
                "title": title,
                "description": description,
                "content_blocks": content_blocks,
            }
        except Exception as e:
            raise Exception(f"Failed to extract WeChat content: {e}")

    def _extract_content_blocks(self, soup) -> List[ContentBlock]:
        """按顺序提取内容块"""
        blocks = []
        content_div = soup.find("div", id="js_content")

        if not content_div:
            return blocks

        for element in content_div.children:
            if not isinstance(element, Tag):
                continue

            # 处理图片
            if element.name == "img" or element.find("img", class_=["rich_pages", "wxw-img"]):
                img = element if element.name == "img" else element.find("img")
                if img:
                    img_url = self._process_image_url(img)
                    if img_url:
                        blocks.append(ContentBlock(type="image", content=img_url, style=self._extract_image_style(img)))
                continue

            # 处理文本内容
            if element.name in ["p", "section"]:
                text = element.get_text(strip=True)
                if not text:
                    continue

                style = self._extract_text_style(element)
                block_type = "text"  # 默认类型为text

                # 判断是否为副标题
                # 1.8em = 28.8px，所以我们检查转换后的像素值
                if (
                    element.name == "section"
                    and style.get("has_border")
                    and style.get("letter_spacing")
                    and style.get("font_size", 0) >= 25
                ):  # 1.8em × 16 ≈ 28.8px
                    block_type = "subtitle"
                    LOGGER.info(f"Found subtitle: {text} (font size: {style.get('font_size')}px)")

                # 判断是否为标题
                elif style.get("font_size", 0) > 32:  # 2em × 16 = 32px
                    block_type = "title"
                    LOGGER.info(f"Found title: {text} (font size: {style.get('font_size')}px)")

                blocks.append(ContentBlock(type=block_type, content=text, style=style))

            # 处理列表
            elif element.name in ["ul", "ol"]:
                for li in element.find_all("li"):
                    blocks.append(ContentBlock(type="list", content=li.get_text(strip=True)))

        # 打印每个块的类型进行调试
        # for block in blocks:
        #     LOGGER.info(f"Block type: {block.type}, Content: {block.content[:30]}...")

        return blocks

    def _process_image_url(self, img_tag) -> Optional[str]:
        """处理图片URL，确保获取最高质量的图片"""
        data_src = img_tag.get("data-src")
        src = img_tag.get("src")

        img_url = data_src or src
        if not img_url:
            return None

        # 确保URL是完整的
        if not img_url.startswith("http"):
            img_url = f"https:{img_url}"

        # 处理微信图片URL
        if "mmbiz.qpic.cn" in img_url:
            # 提取基本URL部分
            base_url = img_url.split("?")[0]
            # 确保使用最高质量
            base_url = base_url.replace("/640", "/0")
            # 添加必要的格式参数
            img_url = f"{base_url}?wx_fmt=jpeg"

        try:
            # 验证URL
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://mp.weixin.qq.com/",
            }
            response = requests.get(img_url, headers=headers, timeout=5, stream=True)
            if response.status_code == 200 and response.headers.get("content-type", "").startswith("image/"):
                # LOGGER.info(f"Valid image URL: {img_url}")
                return img_url
            else:
                LOGGER.warning(f"Invalid image URL (status {response.status_code}): {img_url}")
                return None
        except Exception as e:
            LOGGER.error(f"Error validating image URL {img_url}: {str(e)}")
            return None

    def _extract_image_style(self, img_tag) -> dict:
        """提取图片样式信息"""
        style = {}
        if img_tag.get("data-w"):
            style["width"] = img_tag["data-w"]
        if img_tag.get("data-ratio"):
            style["ratio"] = img_tag["data-ratio"]
        return style

    def _extract_text_style(self, element) -> dict:
        """提取文本样式信息"""
        style = {}

        def get_style_attributes(el):
            """递归获取元素及其父元素的样式属性"""
            if not isinstance(el, Tag):
                return {}

            el_style = {}
            style_str = el.get("style", "")

            # 提取字体大小，同时处理 em 和 px 单位
            font_size_match = re.search(r"font-size:\s*([\d.]+)(px|em)", style_str)
            if font_size_match:
                size = float(font_size_match.group(1))
                unit = font_size_match.group(2)
                if unit == "em":
                    size = size * 16  # 转换 em 为 px (1em = 16px)
                el_style["font_size"] = size

            # 检查字间距
            if "letter-spacing" in style_str:
                el_style["letter_spacing"] = True

            # 检查边框
            if "border-bottom" in style_str:
                el_style["has_border"] = True

            return el_style

        # 递归获取所有父元素的样式
        current = element
        while current:
            if isinstance(current, Tag):
                current_style = get_style_attributes(current)
                style.update(current_style)
            current = current.parent

        # 处理加粗文本
        all_segments = []

        def process_element(el):
            """递归处理元素及其子元素"""
            if isinstance(el, str):
                text = el.strip()
                if text:
                    all_segments.append((text, False))
            elif isinstance(el, Tag):
                if el.name == "strong":
                    text = el.get_text().strip()
                    if text:
                        all_segments.append((text, True))
                else:
                    for child in el.children:
                        process_element(child)

        process_element(element)

        if len(all_segments) > 0:
            if len(all_segments) == 1:
                style["partial_bold"] = True
                style["text_segments"] = all_segments
            else:
                style["partial_bold"] = True
                style["text_segments"] = all_segments

        return style

    def _extract_title(self, soup) -> str:
        """提取文章标题"""
        # 尝试多种可能的标题选择器
        title = (
            soup.find("h1", id="activity-name")
            or soup.find("h1", class_="rich_media_title")  # 旧版格式
            or soup.find("h1")  # 新版格式  # 兜底方案：任何h1标签
        )

        if title:
            text = title.get_text(strip=True)
            if text:
                LOGGER.info(f"Found title: {text}")
                return text

        LOGGER.warning("Could not find title in article, using default")
        return "Untitled Recipe"  # 提供默认值

    def _extract_description(self, soup) -> str:
        content_div = soup.find("div", id="js_content")
        if content_div:
            seen_texts = set()
            formatted_text = []

            paragraphs = content_div.find_all(["p", "section", "span"])
            for p in paragraphs:
                text = p.get_text(strip=True)
                if text and text not in seen_texts:
                    formatted_text.append(text)
                    seen_texts.add(text)
            content = "\n".join(formatted_text)
            return content
        return None

    def _extract_images(self, soup) -> List[str]:
        images = []
        # 查找所有图片标签，包括在section中的
        for img in soup.find_all("img", class_=["rich_pages"]):
            # 获取所有可能的图片URL属性
            data_src = img.get("data-src")
            src = img.get("src")

            # 选择最佳URL
            img_url = None
            if data_src and "mmbiz.qpic.cn" in data_src:
                img_url = data_src
            elif src and "mmbiz.qpic.cn" in src:
                # 移除URL中的额外参数，保留基本的图片URL
                img_url = re.sub(r"&tp=webp&wxfrom=\d+&wx_lazy=\d+&wx_co=\d+", "", src)

            if img_url:
                # 确保URL是完整的
                if not img_url.startswith("http"):
                    img_url = f"https:{img_url}"

                # 确保使用高质量图片
                if "/640" in img_url:
                    img_url = img_url.replace("/640", "/0")

                # 只添加不重复的URL
                if img_url not in images:
                    images.append(img_url)
        LOGGER.info(f"总共提取到 {len(images)} 张图片")
        return images
