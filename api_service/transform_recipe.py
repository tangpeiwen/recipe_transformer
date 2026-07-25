from typing import Dict, Any
import logging

from .sources.factory import ContentSourceFactory
from .utils.image_processing import process_image_urls, process_video_url
from .utils.notion_utils import create_notion_recipe
from .utils.recipe_processor import process_recipe
from .utils.video_transcription import transcribe_video_url

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def _build_video_analysis_text(title: str, description: str, transcript: str = "") -> str:
    parts = [f"标题：{title}"]
    if description:
        parts.append(f"原文描述：\n{description}")
    if transcript:
        parts.append(f"视频口播转写：\n{transcript}")
    return "\n\n".join(parts)


def _build_notion_description(description: str, transcript: str = "") -> str:
    if not transcript:
        return description
    if not description:
        return f"视频口播转写：\n{transcript}"
    return f"{description}\n\n视频口播转写：\n{transcript}"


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
        if not url and not getattr(source, "allows_empty_url", False):
            LOGGER.error("Failed to extract URL from text")
            return {"error": "Failed to extract URL"}
        LOGGER.debug(f"Extracted URL: {url}")

        # 提取内容
        LOGGER.info("Extracting content")
        # title, images, description = source.extract_content(url)
        content = source.extract_content(url or pasted_text)
        # LOGGER.info(f"Extracted content: {content[:20]}")
        if not content:
            LOGGER.error("Failed to extract content")
            return {"error": "Failed to extract content"}

        title = content.get("title") or "未命名菜谱"
        LOGGER.info(f"Extracted title: {title}")
        images = content.get("images") or []
        description = content.get("description") or ""
        video_url = content.get("video_url")
        LOGGER.info(f"Extracted description: {description[:20]}")

        content_type = content.get("type") or "图文"
        
        # 获取内容块
        content_blocks = content.get("content_blocks", [])
        LOGGER.info(f"Extracted {len(content_blocks)} content blocks")

        # 处理图片
        LOGGER.info("Processing images")
        uploaded_urls = process_image_urls(images, folder_name=source.get_source_name())
        LOGGER.debug(f"Uploaded {len(uploaded_urls)} images")

        uploaded_video_url = None
        video_transcript = ""
        if video_url:
            LOGGER.info("Processing video")
            uploaded_video_url = process_video_url(video_url, folder_name=f"{source.get_source_name()}/videos")
            LOGGER.debug(f"Processed video URL: {uploaded_video_url}")
            video_transcript = transcribe_video_url(uploaded_video_url) or ""

        notion_description = _build_notion_description(description, video_transcript)

        # 如果是下厨房内容，直接使用提取的结构化数据
        if source.get_source_name() == "下厨房":
            LOGGER.info("Processing Xiachufang content")
            
            # 如果有步骤图片，确保它们也被处理
            step_image_urls = []
            for block in content_blocks:
                if block.type == "image" and block.content:
                    processed_url = process_image_urls([block.content], folder_name=source.get_source_name())
                    if processed_url:
                        block.content = processed_url[0]
                        step_image_urls.append(processed_url[0])
            
            # 合并所有图片URL
            all_image_urls = uploaded_urls + step_image_urls if step_image_urls else uploaded_urls
            
            # 从提取的内容中构建原料和步骤
            ingredients = []
            steps = []
            
            # 获取原料列表
            if "ingredients" in content:
                ingredients = [f"{ing.name}: {ing.amount}" for ing in content["ingredients"]]
            
            # 获取步骤文本
            for block in content_blocks:
                if block.type == "text":
                    steps.append(block.content)
            
            # 创建不需要AI处理的菜谱数据
            recipe_data = {
                "type": "",
                "ingredients": [ing.name for ing in content.get("ingredients", [])],
                "seasonings": [],
                "special_tips": "",
                "ingredients_with_quantity": [{"name": ing.name, "quantity": ing.amount} for ing in content.get("ingredients", [])],
                "seasonings_with_quantity": [],
                "steps": steps,
            }
            
            new_page = create_notion_recipe(
                title,
                source.get_source_name(),
                recipe_data,
                content_type=content_type,
                url=url,
                notion_api_key=notion_api_key,
                database_id=database_id,
                image_urls=all_image_urls,
                description=notion_description,
                content_blocks=content_blocks,
                video_url=uploaded_video_url,
            )
            LOGGER.info("Successfully created Notion page")
            
            return {
                "title": title,
                "source": source.get_source_name(),
                "images": all_image_urls,
                "notion_page_url": new_page["url"],
            }
            
        elif content_type == "视频":
            LOGGER.info("Processing video content")
            analysis_text = _build_video_analysis_text(title, description, video_transcript)
            if description or video_transcript:
                recipe_data = process_recipe(analysis_text)
                LOGGER.debug(f"Processed video description recipe data: {recipe_data}")

            if not (description or video_transcript) or not recipe_data:
                recipe_data = {
                    "type": "",
                    "ingredients": [],
                    "seasonings": [],
                    "special_tips": "",
                    "ingredients_with_quantity": [],
                    "seasonings_with_quantity": [],
                    "steps": [],
                }

            new_page = create_notion_recipe(
                title,
                source.get_source_name(),
                recipe_data,
                content_type=content_type,
                url=url,
                notion_api_key=notion_api_key,
                database_id=database_id,
                image_urls=uploaded_urls,
                description=notion_description,
                video_url=uploaded_video_url,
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
                description=notion_description,
                content_blocks=content_blocks,
                video_url=uploaded_video_url,
                # content_blocks=content.get("content_blocks", []),  # 添加这行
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
