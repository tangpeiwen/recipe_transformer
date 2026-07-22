from typing import Dict, Optional, List
import logging
import os

# from pathlib import Path

# from dotenv import load_dotenv
from notion_client import Client

from ..config import ROOT_DIR
from ..sources.wechat import ContentBlock

LOGGER = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# 移除全局 Notion 客户端初始化代码
# 如果需要一个通用的获取 Notion 客户端的函数，可以添加：
def get_notion_client(api_key: str) -> Client:
    """初始化并返回 Notion 客户端"""
    try:
        if not api_key:
            raise ValueError("Notion API key is required")

        LOGGER.info("Initializing Notion client")
        notion = Client(auth=api_key)
        LOGGER.info("Notion client initialized successfully")
        return notion
    except Exception as e:
        LOGGER.error(f"Failed to initialize Notion client: {e}")
        raise


def split_text(text: str, max_length: int = 1900) -> List[str]:  # 设置更保守的长度限制
    """
    将长文本分割成更小的块
    """
    LOGGER.info(f"Splitting text of length {len(text)}")
    chunks = []

    # 按段落分割
    paragraphs = text.split("\n")
    current_chunk = []
    current_length = 0

    for paragraph in paragraphs:
        # 如果单个段落超过限制，需要进一步分割
        if len(paragraph) > max_length:
            LOGGER.debug(f"Long paragraph found: {len(paragraph)} chars")
            if current_chunk:
                chunks.append("\n".join(current_chunk))
                current_chunk = []
                current_length = 0

            # 分割长段落
            while paragraph:
                chunk = paragraph[:max_length]
                chunks.append(chunk)
                paragraph = paragraph[max_length:]
                LOGGER.debug(f"Created chunk of length {len(chunk)}")
            continue

        # 检查添加新段落是否会超出限制
        if current_length + len(paragraph) + 1 > max_length:
            chunks.append("\n".join(current_chunk))
            current_chunk = [paragraph]
            current_length = len(paragraph)
        else:
            current_chunk.append(paragraph)
            current_length += len(paragraph) + 1  # +1 for newline

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    # 验证所有块的长度
    for i, chunk in enumerate(chunks):
        if len(chunk) > 2000:
            LOGGER.error(f"Chunk {i} is too long: {len(chunk)} chars")
            # 进行额外的分割
            chunks[i : i + 1] = [chunk[j : j + 1900] for j in range(0, len(chunk), 1900)]

    return chunks


def create_notion_recipe(
    title: str,
    source: str,
    recipe: Optional[Dict],
    content_type: str,
    url: Optional[str],
    notion_api_key: str,
    database_id: str,
    content_blocks: Optional[List[ContentBlock]] = None,
    image_urls: Optional[List[str]] = None,
    description: Optional[str] = None,
    video_url: Optional[str] = None,
) -> Dict:
    # 使用传入的 API key 创建 Notion 客户端
    notion = get_notion_client(notion_api_key)

    properties = {
        "Name": {"title": [{"text": {"content": title}}]},
        "Source": {"select": {"name": source}},
        "Content Type": {"select": {"name": content_type}},
        "主要原料": {"multi_select": [{"name": ingredient} for ingredient in recipe["ingredients"]]},
        "调料": {"multi_select": [{"name": seasoning} for seasoning in recipe["seasonings"]]},
        "Tips": {"rich_text": [{"type": "text", "text": {"content": recipe["special_tips"]}}]},
    }

    if url:
        properties["原文链接"] = {"url": url}

    if recipe.get("type"):
        properties["类型"] = {"select": {"name": recipe["type"]}}

    # 使用同一个 notion 客户端实例
    new_page = notion.pages.create(parent={"database_id": database_id}, properties=properties)

    children = []

    if video_url:
        children.extend(
            [
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {"rich_text": [{"type": "text", "text": {"content": "视频"}}]},
                },
                {
                    "object": "block",
                    "type": "video",
                    "video": {"type": "external", "external": {"url": video_url}},
                },
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [
                            {
                                "type": "text",
                                "text": {"content": "Cloudinary 视频链接", "link": {"url": video_url}},
                            }
                        ]
                    },
                },
            ]
        )

    # 如果是微信公众号内容，处理微信文章的原始内容
    if source == "微信公众号" and content_blocks:
        image_index = 0
        for block in content_blocks:
            if block.type == "title":
                children.append(
                    {
                        "object": "block",
                        "type": "heading_1",
                        "heading_1": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": block.content},
                                }
                            ]
                        },
                    }
                )

            elif block.type == "subtitle":
                children.append(
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": block.content}}]},
                    }
                )
            elif block.type == "text":
                if block.style and "text_segments" in block.style:
                    # 处理包含加粗片段的文本
                    rich_text_array = [
                        {"type": "text", "text": {"content": text}, "annotations": {"bold": is_bold}}
                        for text, is_bold in block.style["text_segments"]
                    ]
                    children.append(
                        {"object": "block", "type": "paragraph", "paragraph": {"rich_text": rich_text_array}}
                    )
                else:
                    # 处理普通文本
                    text_content = {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": block.content},
                                    "annotations": {"bold": block.style.get("bold", False)},
                                }
                            ]
                        },
                    }
                    children.append(text_content)
            elif block.type == "image" and image_urls and image_index < len(image_urls):
                # 使用两列布局添加图片
                column_list = {"object": "block", "type": "column_list", "column_list": {"children": []}}
                column = {
                    "object": "block",
                    "type": "column",
                    "column": {
                        "children": [
                            {
                                "object": "block",
                                "type": "image",
                                "image": {"type": "external", "external": {"url": image_urls[image_index]}},
                            }
                        ]
                    },
                }
                column_list["column_list"]["children"].append(column)

                # 添加一个空列以保持布局
                empty_column = {"object": "block", "type": "column", "column": {"children": []}}
                column_list["column_list"]["children"].append(empty_column)

                children.append(column_list)
                image_index += 1
            elif block.type == "list":
                children.append(
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": block.content}}]},
                    }
                )
        children.append({"object": "block", "type": "divider", "divider": {}})
    
    # 处理下厨房内容
    elif source == "下厨房" and content_blocks:
        # 添加原料部分
        children.extend([
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {"rich_text": [{"type": "text", "text": {"content": "原料"}}]},
            }
        ])
        
        # 添加原料列表
        if recipe["ingredients_with_quantity"]:
            for item in recipe["ingredients_with_quantity"]:
                children.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": [{"type": "text", "text": {"content": f"{item['name']}: {item['quantity']}"}}]
                    },
                })
        
        # 添加调料部分（如果有）
        if recipe["seasonings_with_quantity"]:
            children.extend([
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {"rich_text": [{"type": "text", "text": {"content": "调料"}}]},
                }
            ])
            
            for item in recipe["seasonings_with_quantity"]:
                children.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": [{"type": "text", "text": {"content": f"{item['name']}: {item['quantity']}"}}]
                    },
                })
        
        # 添加步骤部分
        children.extend([
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {"rich_text": [{"type": "text", "text": {"content": "步骤"}}]},
            }
        ])
        
        # 直接按照content_blocks的顺序处理，保持原有的步骤-图片对应关系
        step_counter = 1
        for block in content_blocks:
            if block.type == "text":
                # 添加带编号的步骤文本
                children.append({
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [
                            {"type": "text", "text": {"content": f"{step_counter}. "}, "annotations": {"bold": True}},
                            {"type": "text", "text": {"content": block.content}}
                        ]
                    },
                })
                step_counter += 1
            elif block.type == "image":
                # 添加图片，紧跟在对应的步骤后面
                children.append({
                    "object": "block",
                    "type": "image",
                    "image": {"type": "external", "external": {"url": block.content}},
                })
        
        # 添加分隔线
        children.append({"object": "block", "type": "divider", "divider": {}})
        
        # 添加原始内容
        if description:
            children.extend([
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {"rich_text": [{"text": {"content": "原始内容"}}]},
                },
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {"rich_text": [{"text": {"content": description}}]},
                }
            ])

    else:
        if recipe["ingredients_with_quantity"]:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "原料"}}]},
                    }
                ]
                + [
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": f"{item['name']}: {item['quantity']}"},
                                }
                            ]
                        },
                    }
                    for item in recipe["ingredients_with_quantity"]
                ]
            )
        else:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "原料"}}]},
                    }
                ]
                + [
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": ingredient}}]},
                    }
                    for ingredient in recipe["ingredients"]
                ]
            )

        if recipe["seasonings_with_quantity"]:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "调料"}}]},
                    }
                ]
                + [
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": f"{item['name']}: {item['quantity']}"},
                                }
                            ]
                        },
                    }
                    for item in recipe["seasonings_with_quantity"]
                ]
            )
        else:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "调料"}}]},
                    }
                ]
                + [
                    {
                        "object": "block",
                        "type": "bulleted_list_item",
                        "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": seasoning}}]},
                    }
                    for seasoning in recipe["seasonings"]
                ]
            )

        if recipe["steps"]:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "步骤"}}]},
                    },
                ]
                + [
                    {
                        "object": "block",
                        "type": "numbered_list_item",
                        "numbered_list_item": {"rich_text": [{"type": "text", "text": {"content": step}}]},
                    }
                    for step in recipe["steps"]
                ]
            )

        # 如果有原始描述内容，添加到页面
        if description:
            children.extend(
                [
                    {"object": "block", "type": "divider", "divider": {}},
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"text": {"content": "原始内容"}}]},
                    },
                ]
            )

            # 分割并验证描述文本
            text_chunks = split_text(description)
            for chunk in text_chunks:
                children.append(
                    {"object": "block", "type": "paragraph", "paragraph": {"rich_text": [{"text": {"content": chunk}}]}}
                )

        if recipe["special_tips"]:
            children.extend(
                [
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"type": "text", "text": {"content": "Tips"}}]},
                    },
                    {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": recipe["special_tips"]},
                                }
                            ]
                        },
                    },
                ]
            )
        if image_urls:
            children.append(
                {
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {"rich_text": [{"type": "text", "text": {"content": "配图"}}]},
                }
            )

            # 两两并排添加图片
            for i in range(0, len(image_urls), 2):
                column_list = {
                    "object": "block",
                    "type": "column_list",
                    "column_list": {"children": []},
                }
                for j in range(2):
                    if i + j < len(image_urls):
                        column = {
                            "object": "block",
                            "type": "column",
                            "column": {
                                "children": [
                                    {
                                        "object": "block",
                                        "type": "image",
                                        "image": {
                                            "type": "external",
                                            "external": {"url": image_urls[i + j]},
                                        },
                                    }
                                ]
                            },
                        }
                        column_list["column_list"]["children"].append(column)

                # 如果只有一个子列，添加一个空列
                if len(column_list["column_list"]["children"]) == 1:
                    empty_column = {
                        "object": "block",
                        "type": "column",
                        "column": {"children": []},
                    }
                    column_list["column_list"]["children"].append(empty_column)

                children.append(column_list)

    # 使用同一个 notion 客户端实例添加内容块
    if children:
        notion.blocks.children.append(new_page["id"], children=children)

    return new_page
