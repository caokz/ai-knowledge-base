# Dify工作流设计 - 基于Crawl4AI的Flink文档爬取

## 一、整体架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                         Dify Workflow                            │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐       │
│  │ URL Discovery│───▶│  Iteration   │───▶│  Aggregation │       │
│  │   (Sitemap)  │    │   Processor  │    │    & Output  │       │
│  └──────────────┘    └──────┬───────┘    └──────────────┘       │
│                             │                                    │
│                      ┌──────▼───────┐                           │
│                      │   Crawl4AI   │                           │
│                      │   Custom Tool│                           │
│                      └──────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Crawl4AI Server (Docker)                      │
│              ┌───────────────────────────────────┐               │
│              │  Playwright Renderer              │               │
│              │  CSS Filter + Markdown Converter  │               │
│              └───────────────────────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

## 二、工作流节点详细设计

### 节点1: Start（开始节点）

**节点配置:**
```
变量定义:
- base_url: String = "https://nightlies.apache.org/flink/flink-docs-stable"
- language: String = "zh"
- include_patterns: Array = ["**/docs/**"]
- exclude_patterns: Array = ["**/api/**", "**/release-notes/**"]
```

### 节点2: Sitemap Parser（Sitemap解析器）

**节点类型:** Code节点 (Python)

**输入变量:**
- `base_url`: String
- `language`: String

**Python代码:**
```python
import xml.etree.ElementTree as ET
import requests
from typing import List

def parse_sitemap(base_url: str, language: str = "zh") -> List[str]:
    """
    解析Flink官方文档的sitemap.xml，提取指定语言的文档URL列表

    Args:
        base_url: Flink文档基础URL
        language: 语言版本 (zh/en)

    Returns:
        符合条件的URL列表
    """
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
            # 排除API和版本说明
            if '/api/' not in url and '/release-notes/' not in url:
                url_list.append(url)

    return url_list

# 执行解析
result = parse_sitemap(base_url, language)
```

**输出变量:**
- `url_list`: Array<String> - 解析得到的URL列表
- `total_count`: Number - 总URL数量

### 节点3: URL Batch Splitter（URL分批处理）

**节点类型:** Code节点

**功能:** 将URL列表按批次分割，避免单次处理过多URL

**输入变量:**
- `url_list`: Array<String>
- `batch_size`: Number = 50 (默认每批50个URL)

**Python代码:**
```python
def split_into_batches(url_list: list, batch_size: int) -> list:
    """将URL列表分割成批次"""
    return [url_list[i:i + batch_size] for i in range(0, len(url_list), batch_size)]

batches = split_into_batches(url_list, batch_size)
```

**输出变量:**
- `url_batches`: Array<Array<String>> - 批次URL列表
- `batch_count`: Number - 批次数量

### 节点4: Iteration（迭代处理器）

**节点类型:** Iteration节点

**迭代变量:** `url_batches`

**迭代配置:**
- 并发数: 3 (同时处理3个批次)
- 错误处理: 跳过失败项，继续执行

#### 子节点4.1: Crawl4AI Tool（爬取工具）

**节点类型:** Tool调用节点

**工具配置:**
- 工具名称: `crawl4ai_fetcher`
- 工具类型: 自定义API工具

**输入变量:**
- `urls`: Array<String> (来自迭代当前项)
- `crawler_params`: Object
  ```json
  {
    "bypass_cache": false,
    "headless": true,
    "browser_type": "chromium",
    "verbose": true,
    "timeout": 30000,
    "wait_for": "pre.code",
    "page_timeout": 30000,
    "remove_overlay_elements": true
  }
  ```
- `markdown_params`: Object
  ```json
  {
    "include_links": false,
    "ignore_images": true,
    "screenshot": false,
    "html2tex": false
  }
  ```

**输出变量:**
- `crawl_results`: Array<Object>
  - url: String
  - markdown: String
  - status: String
  - error: String (可选)

#### 子节点4.2: Content Cleaner（内容清洗）

**节点类型:** LLM节点

**模型配置:**
- 模型: GPT-4o / Claude 3.5 Sonnet
- 温度: 0.1
- 最大Token: 8000

**Prompt模板:**
```markdown
你是一个大数据技术文档专家。请处理以下从Flink官方文档爬取的Markdown内容。

## 任务要求

1. **删除导航元素**：移除侧边栏、顶部导航栏、版本选择器、面包屑导航、页脚等非正文内容
2. **保留核心内容**：保留所有标题、正文、代码块、表格、图表说明
3. **代码块处理**：确保所有代码块（Java、Scala、SQL、Python、YAML等）格式完整，包括语法高亮标记
4. **元数据添加**：为文档添加结构化元数据头部
5. **格式规范**：使用标准Markdown语法

## 元数据模板

```markdown
---
title: [从标题提取的文章标题]
category: [从URL路径提取的分类，如: deployment, ops, connectors]
version: [Flink版本，如: 1.20]
language: zh
source_url: [原始URL]
crawled_at: [当前时间]
---

## 清洗后的正文内容
[清洗后的Markdown正文]
```

## 输入数据

URL: {{current_item.url}}
Raw Markdown:
{{current_item.markdown}}

请输出清洗后的完整Markdown文档。
```

**输出变量:**
- `cleaned_markdown`: String

#### 子节点4.3: File Writer（文件写入）

**节点类型:** Code节点

**功能:** 将清洗后的Markdown保存到文件

**Python代码:**
```python
import os
import re
from datetime import datetime

def save_markdown(url: str, markdown: str, output_dir: str = "/app/output") -> dict:
    """
    将清洗后的Markdown保存为文件

    Args:
        url: 原始URL
        markdown: 清洗后的Markdown内容
        output_dir: 输出目录

    Returns:
        保存结果信息
    """
    # 从URL生成文件名
    # 例如: https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/
    # -> docs/deployment/overview.md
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
    }

# 执行保存
result = save_markdown(url, cleaned_markdown, '/data/flink-docs')
```

**输出变量:**
- `save_result`: Object
  - success: Boolean
  - file_path: String
  - url: String

### 节点5: Aggregator（结果汇总）

**节点类型:** Code节点

**功能:** 汇总所有批次处理结果

**Python代码:**
```python
def aggregate_results(all_results: list) -> dict:
    """汇总所有处理结果"""
    total = len(all_results)
    success = sum(1 for r in all_results if r.get('success', False))
    failed = total - success

    return {
        'total_processed': total,
        'successful': success,
        'failed': failed,
        'success_rate': f'{(success/total*100):.2f}%' if total > 0 else '0%',
        'files_created': [r.get('file_path') for r in all_results if r.get('success')]
    }

summary = aggregate_results(all_iteration_results)
```

**输出变量:**
- `summary`: Object - 处理结果摘要

### 节点6: End（结束节点）

**输出:**
```json
{
  "status": "completed",
  "summary": "{{summary}}",
  "output_directory": "/data/flink-docs",
  "completed_at": "{{now()}}"
}
```

## 三、Dify自定义工具配置

### 工具定义: crawl4ai_fetcher

**工具类型:** Custom API Tool

**API配置:**
```yaml
name: crawl4ai_fetcher
description: 使用Crawl4AI引擎爬取并转换网页为Markdown格式
version: 1.0.0

api:
  base_url: http://crawl4ai:11235
  endpoint: /crawl
  method: POST
  headers:
    Content-Type: application/json

schema:
  inputs:
    type: object
    properties:
      urls:
        type: array
        items:
          type: string
        description: 要爬取的URL列表
      crawler_params:
        type: object
        properties:
          bypass_cache:
            type: boolean
            default: false
          headless:
            type: boolean
            default: true
          browser_type:
            type: string
            enum: [chromium, firefox, webkit]
            default: chromium
          wait_for:
            type: string
            description: CSS选择器，等待特定元素加载
          remove_overlay_elements:
            type: boolean
            default: true
      markdown_params:
        type: object
        properties:
          include_links:
            type: boolean
            default: false
          ignore_images:
            type: boolean
            default: true

  outputs:
    type: array
    items:
      type: object
      properties:
        url:
          type: string
        markdown:
          type: string
        status:
          type: string
        error:
          type: string
```

## 四、工作流变量配置

### 全局变量

| 变量名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `base_url` | String | `https://nightlies.apache.org/flink/flink-docs-stable` | Flink文档基础URL |
| `language` | String | `zh` | 文档语言 |
| `batch_size` | Number | `50` | 每批处理的URL数量 |
| `output_dir` | String | `/data/flink-docs` | 输出目录 |
| `max_concurrent` | Number | `3` | 最大并发批次数 |

### 环境变量

| 变量名 | 说明 | 示例值 |
|--------|------|--------|
| `CRAWL4AI_API_URL` | Crawl4AI服务地址 | `http://crawl4ai:11235` |
| `CRAWL4AI_TIMEOUT` | 请求超时时间(秒) | `60` |
| `OUTPUT_DIR` | 输出目录 | `/data/flink-docs` |
| `LOG_LEVEL` | 日志级别 | `INFO` |

## 五、工作流执行顺序

```
Start
  │
  ▼
Sitemap Parser ──┐
  │              │
  ▼              │
URL Batch Splitter───┐
  │                  │
  ▼                  │
Iteration (Loop) ◀───┘
  │
  ├──┬──────────────┬──────────────┐
  ▼  ▼              ▼              ▼
  [Batch1]        [Batch2]       [BatchN]
   │              │              │
   ├─►Crawl4AI    ├─►Crawl4AI    ├─►Crawl4AI
   │              │              │
   ├─►LLM Clean   ├─►LLM Clean   ├─►LLM Clean
   │              │              │
   └─►Write File  └─►Write File  └─►Write File
  │
  ▼
Aggregator
  │
  ▼
End
```

## 六、错误处理与重试策略

### 节点级错误处理

1. **Sitemap Parser失败**
   - 重试3次，间隔5秒
   - 失败后使用备用sitemap URL

2. **Crawl4AI Tool失败**
   - 单URL失败不中断批次
   - 记录失败URL到错误日志
   - 失败URL可在后续单独重试

3. **LLM清洗失败**
   - 保存原始Markdown
   - 标记文件为`_raw.md`后缀

4. **文件写入失败**
   - 重试3次
   - 失败后保存到临时目录

### 工作流级错误处理

```yaml
error_handling:
  policy: continue_on_error
  max_retries: 3
  retry_delay: 5000  # 毫秒
  on_failure:
    action: notify
    notification:
      type: email
      recipients: ["admin@example.com"]
```

## 七、性能优化建议

1. **并发控制**
   - 迭代节点并发数设为3-5
   - 避免过多并发导致Crawl4AI服务压力过大

2. **缓存策略**
   - 开启Crawl4AI的缓存功能
   - 相同URL不重复爬取

3. **批次大小**
   - 根据文档大小动态调整
   - Flink文档建议30-50个URL/批

4. **资源限制**
   - Crawl4AI容器内存限制: 2GB
   - Dify工作流超时: 1小时
