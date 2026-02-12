"""
Dify工作流导出工具
将设计的工作流配置导出为Dify可导入的格式

Author: AI Assistant
Date: 2025
"""

import json
import yaml
from pathlib import Path
from typing import Dict, Any
from datetime import datetime


class WorkflowExporter:
    """工作流导出器"""

    def __init__(self, output_dir: Path = Path("./exports")):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_workflow(self, workflow_config: Dict[str, Any], format: str = "json") -> str:
        """
        导出工作流配置

        Args:
            workflow_config: 工作流配置字典
            format: 导出格式 (json, yaml, dsl)

        Returns:
            导出文件的路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"workflow_{timestamp}.{format}"
        output_path = self.output_dir / filename

        if format == "json":
            self._export_json(workflow_config, output_path)
        elif format == "yaml":
            self._export_yaml(workflow_config, output_path)
        elif format == "dsl":
            self._export_dsl(workflow_config, output_path)
        else:
            raise ValueError(f"Unsupported format: {format}")

        return str(output_path)

    def _export_json(self, config: Dict, output_path: Path):
        """导出为JSON格式"""
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def _export_yaml(self, config: Dict, output_path: Path):
        """导出为YAML格式"""
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

    def _export_dsl(self, config: Dict, output_path: Path):
        """导出为Dify DSL格式"""
        # Dify DSL需要特定的结构
        dsl_config = {
            "app": {
                "name": config.get("app", {}).get("name", "Untitled Workflow"),
                "description": config.get("app", {}).get("description", ""),
                "mode": "workflow"
            },
            "workflow": config.get("workflow", {})
        }

        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(dsl_config, f, allow_unicode=True)

    def export_tool(self, tool_config: Dict[str, Any], format: str = "yaml") -> str:
        """
        导出自定义工具配置

        Args:
            tool_config: 工具配置字典
            format: 导出格式 (yaml, json)

        Returns:
            导出文件的路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"tool_{tool_config.get('identity', {}).get('name', 'unknown')}_{timestamp}.{format}"
        output_path = self.output_dir / filename

        if format == "yaml":
            with open(output_path, "w", encoding="utf-8") as f:
                yaml.dump(tool_config, f, allow_unicode=True)
        elif format == "json":
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(tool_config, f, ensure_ascii=False, indent=2)
        else:
            raise ValueError(f"Unsupported format: {format}")

        return str(output_path)


def create_flink_crawler_workflow() -> Dict[str, Any]:
    """创建Flink文档爬取工作流配置"""
    return {
        "app": {
            "name": "Flink文档爬取器",
            "description": "从Flink官方文档站点爬取、清洗并输出高质量Markdown文档",
            "mode": "workflow",
            "icon": "\U0001F577",
            "icon_background": "#4F46E5"
        },
        "workflow": {
            "version": "1.0.0",
            "environment_variables": [
                {
                    "name": "CRAWL4AI_API_URL",
                    "value": "http://crawl4ai:11235",
                    "description": "Crawl4AI API服务地址"
                },
                {
                    "name": "OUTPUT_DIR",
                    "value": "/data/flink-docs",
                    "description": "输出目录"
                },
                {
                    "name": "BATCH_SIZE",
                    "value": "50",
                    "description": "每批处理的URL数量"
                },
                {
                    "name": "MAX_CONCURRENT",
                    "value": "3",
                    "description": "最大并发批次数"
                }
            ],
            "graph": {
                "nodes": _create_workflow_nodes(),
                "edges": _create_workflow_edges()
            }
        }
    }


def _create_workflow_nodes() -> list:
    """创建工作流节点列表"""
    return [
        {
            "id": "start",
            "type": "start",
            "position": {"x": 80, "y": 200},
            "data": {
                "title": "开始",
                "type": "start",
                "variables": [
                    {
                        "variable": "base_url",
                        "type": "string",
                        "required": True,
                        "label": "基础URL",
                        "value": "https://nightlies.apache.org/flink/flink-docs-stable"
                    },
                    {
                        "variable": "language",
                        "type": "select",
                        "required": True,
                        "label": "语言",
                        "options": ["zh", "en"],
                        "value": "zh"
                    },
                    {
                        "variable": "batch_size",
                        "type": "number",
                        "label": "批次大小",
                        "value": 50,
                        "min": 10,
                        "max": 100
                    }
                ]
            }
        },
        {
            "id": "sitemap_parser",
            "type": "code",
            "position": {"x": 320, "y": 200},
            "data": {
                "title": "解析Sitemap",
                "type": "code",
                "code_language": "python3",
                "code": _get_sitemap_parser_code(),
                "outputs": {
                    "url_list": {"type": "array", "children": {"type": "string"}},
                    "total_count": {"type": "number"}
                }
            }
        },
        {
            "id": "batch_splitter",
            "type": "code",
            "position": {"x": 560, "y": 200},
            "data": {
                "title": "分批处理",
                "type": "code",
                "code_language": "python3",
                "code": _get_batch_splitter_code(),
                "outputs": {
                    "batches": {"type": "array"},
                    "batch_count": {"type": "number"}
                }
            }
        },
        {
            "id": "iteration",
            "type": "iteration",
            "position": {"x": 800, "y": 200},
            "data": {
                "title": "批次迭代",
                "type": "iteration",
                "iterator_selector": ["batch_splitter", "batches"],
                "is_parallel": True,
                "concurrency": 3,
                "error_handle_mode": "continueOnError",
                "nodes": _create_iteration_nodes()
            }
        },
        {
            "id": "aggregator",
            "type": "code",
            "position": {"x": 1040, "y": 200},
            "data": {
                "title": "结果汇总",
                "type": "code",
                "code_language": "python3",
                "code": _get_aggregator_code(),
                "outputs": {
                    "total_processed": {"type": "number"},
                    "successful": {"type": "number"},
                    "failed": {"type": "number"},
                    "success_rate": {"type": "string"}
                }
            }
        },
        {
            "id": "end",
            "type": "end",
            "position": {"x": 1280, "y": 200},
            "data": {
                "title": "完成",
                "type": "end",
                "outputs": [
                    {"variable": "status", "value": "completed"},
                    {"variable": "summary", "value_selector": ["aggregator"]},
                    {"variable": "output_directory", "value": "/data/flink-docs"}
                ]
            }
        }
    ]


def _create_iteration_nodes() -> list:
    """创建迭代节点"""
    return [
        {
            "id": "crawl4ai_call",
            "type": "tool",
            "position": {"x": 100, "y": 100},
            "data": {
                "title": "调用Crawl4AI",
                "type": "tool",
                "provider_id": "crawl4ai_fetcher",
                "tool_name": "crawl4ai_fetcher",
                "tool_parameters": {
                    "urls": "{{current_item}}",
                    "crawler_params": {
                        "wait_for": "pre.code",
                        "remove_overlay_elements": True,
                        "timeout": 30000
                    },
                    "markdown_params": {
                        "include_links": False,
                        "ignore_images": True
                    }
                }
            }
        },
        {
            "id": "content_cleaner",
            "type": "llm",
            "position": {"x": 350, "y": 100},
            "data": {
                "title": "内容清洗",
                "type": "llm",
                "model": {
                    "provider": "openai",
                    "name": "gpt-4o",
                    "mode": "chat",
                    "completion_params": {
                        "temperature": 0.1,
                        "max_tokens": 8000
                    }
                },
                "prompt_template": [
                    {
                        "role": "system",
                        "text": """你是一个大数据技术文档专家。请处理以下从Flink官方文档爬取的Markdown内容。

## 任务要求

1. **删除导航元素**：移除侧边栏、顶部导航栏、版本选择器、面包屑导航、页脚等非正文内容
2. **保留核心内容**：保留所有标题、正文、代码块、表格、图表说明
3. **代码块处理**：确保所有代码块（Java、Scala、SQL、Python、YAML等）格式完整
4. **元数据添加**：为文档添加结构化YAML元数据头部

## 元数据模板

```yaml
---
title: [从标题提取的文章标题]
category: [从URL路径提取的分类]
version: [Flink版本]
language: zh
source_url: [原始URL]
crawled_at: [当前时间]
---
```

请输出清洗后的完整Markdown文档，包含元数据头部。"""
                    },
                    {
                        "role": "user",
                        "text": "URL: {{#crawl4ai_call.results#}}\n\nRaw Markdown:\n{{#crawl4ai_call.markdown#}}\n\n请输出清洗后的完整Markdown文档。"
                    }
                ]
            }
        },
        {
            "id": "save_file",
            "type": "code",
            "position": {"x": 600, "y": 100},
            "data": {
                "title": "保存文件",
                "type": "code",
                "code_language": "python3",
                "code": _get_save_file_code(),
                "outputs": {
                    "success": {"type": "boolean"},
                    "file_path": {"type": "string"},
                    "url": {"type": "string"}
                }
            }
        }
    ]


def _create_workflow_edges() -> list:
    """创建工作流边（连接）"""
    return [
        {"id": "start-sitemap", "source": "start", "target": "sitemap_parser"},
        {"id": "sitemap-batch", "source": "sitemap_parser", "target": "batch_splitter"},
        {"id": "batch-iteration", "source": "batch_splitter", "target": "iteration"},
        {"id": "iteration-aggregator", "source": "iteration", "target": "aggregator"},
        {"id": "aggregator-end", "source": "aggregator", "target": "end"}
    ]


def _get_sitemap_parser_code() -> str:
    """获取sitemap解析器代码"""
    return '''import xml.etree.ElementTree as ET
import requests
from typing import List, Dict

def main(base_url: str, language: str = "zh") -> Dict:
    """解析Flink文档sitemap.xml"""
    sitemap_url = f"{base_url}/sitemap.xml"

    response = requests.get(sitemap_url, timeout=30)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

    url_list = []
    language_prefix = f"/{language}/docs/" if language else "/docs/"

    for url_elem in root.findall('.//ns:url/ns:loc', namespace):
        url = url_elem.text
        if language_prefix in url:
            if '/api/' not in url:
                url_list.append(url)

    return {
        "url_list": url_list,
        "total_count": len(url_list)
    }'''


def _get_batch_splitter_code() -> str:
    """获取分批处理器代码"""
    return '''def main(url_list: List[str], batch_size: int) -> Dict:
    """将URL列表分割成批次"""
    batches = [url_list[i:i + batch_size]
               for i in range(0, len(url_list), batch_size)]

    return {
        "batches": batches,
        "batch_count": len(batches)
    }'''


def _get_aggregator_code() -> str:
    """获取聚合器代码"""
    return '''def main(all_results: List[Dict]) -> Dict:
    """汇总所有处理结果"""
    total = len(all_results)
    success = sum(1 for r in all_results if r.get('success', False))
    failed = total - success

    return {
        'total_processed': total,
        'successful': success,
        'failed': failed,
        'success_rate': f'{(success/total*100):.2f}%' if total > 0 else '0%'
    }'''


def _get_save_file_code() -> str:
    """获取文件保存代码"""
    return '''import os
from datetime import datetime

def main(url: str, markdown: str, output_dir: str = "/data/flink-docs") -> Dict:
    """保存清洗后的Markdown文件"""
    # 从URL生成文件路径
    path_parts = url.replace('https://nightlies.apache.org/flink/flink-docs-stable/', '').split('/')
    path_parts = [p for p in path_parts if p and p not in ['index.html', '']]

    # 构建文件路径
    if path_parts:
        file_path = os.path.join(output_dir, '/'.join(path_parts[:-1]) + '.md')
    else:
        file_path = os.path.join(output_dir, 'index.md')

    # 确保目录存在
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    # 写入文件
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(markdown)

    return {
        'success': True,
        'file_path': file_path,
        'url': url
    }'''


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="导出Dify工作流配置")
    parser.add_argument("--output-dir", "-o", default="./exports", help="输出目录")
    parser.add_argument("--format", "-f", choices=["json", "yaml", "dsl"], default="json", help="导出格式")
    parser.add_argument("--tool", action="store_true", help="导出工具配置而非工作流")

    args = parser.parse_args()

    exporter = WorkflowExporter(Path(args.output_dir))

    if args.tool:
        # 导出工具配置
        from crawl4ai_fetcher import TOOL_CONFIG
        output = exporter.export_tool(TOOL_CONFIG, args.format)
        print(f"Tool configuration exported to: {output}")
    else:
        # 导出工作流配置
        workflow = create_flink_crawler_workflow()
        output = exporter.export_workflow(workflow, args.format)
        print(f"Workflow exported to: {output}")


if __name__ == "__main__":
    main()
