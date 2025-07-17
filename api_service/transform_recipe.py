from typing import Dict, Any
import logging

from .sources.factory import ContentSourceFactory
from .utils.image_processing import process_image_urls
from .utils.notion_utils import create_notion_recipe
from .utils.recipe_processor import process_recipe

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main(
    pasted_text: str,
    notion_api_key: str,
    database_id: str,
) -> Dict[str, Any]:
    try:
        # 获取对应的内容处理器
        source = ContentSourceFactory.create_source(pasted_text)
        if not source:
            LOGGER.error("Unsupported content source")
            return {"error": "Unsupported content source"}

        # 提取URL
        LOGGER.info("Extracting URL")
        url = source.extract_url(pasted_text)
        if not url:
            LOGGER.error("Failed to extract URL from text")
            return {"error": "Failed to extract URL"}
        LOGGER.debug(f"Extracted URL: {url}")

        # 提取内容
        LOGGER.info("Extracting content")
        # title, images, description = source.extract_content(url)
        content = source.extract_content(url)
        # LOGGER.info(f"Extracted content: {content[:20]}")
        if not content:
            LOGGER.error("Failed to extract content")
            return {"error": "Failed to extract content"}

        title = content["title"]
        LOGGER.info(f"Extracted title: {title}")
        images = content["images"]
        description = content["description"]
        LOGGER.info(f"Extracted description: {description[:20]}")

        content_type = content["type"]

        # 处理图片
        LOGGER.info("Processing images")
        uploaded_urls = process_image_urls(images, folder_name=source.get_source_name())
        LOGGER.debug(f"Uploaded {len(uploaded_urls)} images")

        if content_type == "视频":
            LOGGER.info("Processing video content")
            empty_recipe = {
                "type": "",
                "ingredients": [],
                "seasonings": [],
                "special_tips": "",
                "ingredients_with_quantity": [],
                "seasonings_with_quantity": [],  # 添加这个键
                "steps": [],  # 如果后面还有用到 steps
            }
            new_page = create_notion_recipe(
                title,
                source.get_source_name(),
                empty_recipe,
                content_type=content_type,
                url=url,
                notion_api_key=notion_api_key,
                database_id=database_id,
                image_urls=uploaded_urls,
                description=description,
            )
            LOGGER.info("Successfully created Notion page")
            LOGGER.debug(f"Notion page URL: {new_page.get('url', '')}")
        else:
            # 处理菜谱内容
            LOGGER.info("Processing text recipe content")
            recipe_data = process_recipe(description)
            LOGGER.debug(f"Processed recipe data: {recipe_data}")
            if not recipe_data:
                LOGGER.error("Failed to process recipe content")
                return {"error": "Failed to process recipe content"}

            new_page = create_notion_recipe(
                title,
                source.get_source_name(),
                recipe_data,
                content_type=content_type,
                url=url,
                notion_api_key=notion_api_key,
                database_id=database_id,
                image_urls=uploaded_urls,
                description=description,
                content_blocks=content.get("content_blocks", []),  # 添加这行
            )
            LOGGER.info("Successfully created Notion page")
            LOGGER.debug(f"Notion page URL: {new_page.get('url', '')}")

        return {
            "title": title,
            "source": source.get_source_name(),
            "images": uploaded_urls,
            "notion_page_url": new_page["url"],
        }

    except Exception as e:
        LOGGER.error(f"Error in main processing: {str(e)}", exc_info=True)
        return {"error": str(e)}
