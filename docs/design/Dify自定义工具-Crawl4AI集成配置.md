# Dify自定义工具 - Crawl4AI集成配置指南

## 一、Crawl4AI API服务部署

### 1.1 Docker部署

```bash
# 部署Crawl4AI API服务
docker run -d \
  --name crawl4ai \
  --shm-size=1g \
  -p 11235:11235 \
  -e LOG_LEVEL=info \
  -v /data/crawl4ai-cache:/app/.cache \
  unclecode/crawl4ai:latest
```

### 1.2 Docker Compose部署

```yaml
version: '3.8'

services:
  crawl4ai:
    image: unclecode/crawl4ai:latest
    container_name: crawl4ai
    ports:
      - "11235:11235"
    environment:
      - LOG_LEVEL=info
      - PLAYWRIGHT_HEADLESS=true
    volumes:
      - crawl4ai-cache:/app/.cache
    shm_size: '1gb'
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11235/health"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  crawl4ai-cache:
```

### 1.3 验证服务

```bash
# 检查服务状态
curl http://localhost:11235/health

# 测试爬取
curl -X POST http://localhost:11235/crawl \
  -H "Content-Type: application/json" \
  -d '{
    "urls": ["https://example.com"],
    "bypass_cache": true,
    "markdown_generator": true
  }'
```

## 二、Dify自定义工具配置

### 2.1 创建自定义工具

在Dify控制台进入：`工具` → `自定义工具` → `创建自定义工具`

### 2.2 工具基础配置

```yaml
工具名称: crawl4ai_fetcher
工具描述: 使用Crawl4AI引擎爬取网页并转换为高质量Markdown格式
图标: 🕷️
分类: 数据获取
版本: 1.0.0
```

### 2.3 API配置

#### 请求配置

```yaml
请求类型: POST
API地址: http://crawl4ai:11235/crawl
超时时间: 120  # 秒
```

#### 请求头

```json
{
  "Content-Type": "application/json",
  "Accept": "application/json"
}
```

### 2.4 输入参数Schema

```yaml
schema:
  type: object
  required:
    - urls
  properties:
    urls:
      type: array
      title: 目标URL列表
      description: 需要爬取的网页URL列表
      items:
        type: string
        format: uri
      minItems: 1
      maxItems: 100
      default: []
      examples:
        - ["https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/"]

    crawler_params:
      type: object
      title: 爬虫参数
      description: 控制爬虫行为的参数
      properties:
        bypass_cache:
          type: boolean
          title: 绕过缓存
          description: 是否忽略缓存重新爬取
          default: false

        headless:
          type: boolean
          title: 无头模式
          description: 是否使用无头浏览器
          default: true

        browser_type:
          type: string
          title: 浏览器类型
          description: 使用的浏览器引擎
          enum: [chromium, firefox, webkit]
          default: chromium

        verbose:
          type: boolean
          title: 详细日志
          description: 是否输出详细日志
          default: false

        timeout:
          type: integer
          title: 超时时间
          description: 页面加载超时时间(毫秒)
          default: 30000
          minimum: 5000
          maximum: 120000

        wait_for:
          type: string
          title: 等待元素
          description: CSS选择器，等待特定元素加载完成
          examples:
            - "pre.code"
            - ".main-content"

        remove_overlay_elements:
          type: boolean
          title: 移除覆盖元素
          description: 是否移除浮动按钮、弹窗等覆盖元素
          default: true

        word_count_threshold:
          type: integer
          title: 最小字数阈值
          description: 过滤掉字数少于该值的页面
          default: 10

        exclude_tags:
          type: array
          title: 排除标签
          description: 要排除的HTML标签
          items:
            type: string
          default: ["nav", "footer", "aside", "header"]

    markdown_params:
      type: object
      title: Markdown参数
      description: 控制Markdown转换的参数
      properties:
        include_links:
          type: boolean
          title: 保留链接
          description: 是否在Markdown中保留链接
          default: false

        ignore_images:
          type: boolean
          title: 忽略图片
          description: 是否忽略图片内容
          default: true

        screenshot:
          type: boolean
          title: 截图
          description: 是否生成页面截图
          default: false

        html2tex:
          type: boolean
          title: LaTeX转换
          description: 是否转换HTML表格为LaTeX
          default: false

        skip_external_links:
          type: boolean
          title: 跳过外部链接
          description: 是否只处理同域名链接
          default: true
```

### 2.5 输出参数Schema

```yaml
schema:
  type: array
  title: 爬取结果
  description: 爬取结果列表
  items:
    type: object
    properties:
      url:
        type: string
        title: URL
        description: 被爬取的URL

      markdown:
        type: string
        title: Markdown内容
        description: 转换后的Markdown文本

      success:
        type: boolean
        title: 成功标志
        description: 是否成功爬取

      status_code:
        type: integer
        title: HTTP状态码
        description: 页面返回的HTTP状态码

      error_message:
        type: string
        title: 错误信息
        description: 失败时的错误信息

      media:
        type: object
        title: 媒体信息
        properties:
          images:
            type: array
            items:
              type: string
          videos:
            type: array
            items:
              type: string

      links:
        type: object
        title: 链接信息
        properties:
          internal:
            type: array
            items:
              type: string
          external:
            type: array
            items:
              type: string

      metadata:
        type: object
        title: 元数据
        properties:
          title:
            type: string
          description:
            type: string
          keywords:
            type: array
            items:
              type: string
```

### 2.6 请求体模板

```python
{
  "urls": {{urls}},
  "bypass_cache": {{crawler_params.bypass_cache}},
  "headless": {{crawler_params.headless}},
  "browser_type": {{crawler_params.browser_type}},
  "verbose": {{crawler_params.verbose}},
  "timeout": {{crawler_params.timeout}},
  {% if crawler_params.wait_for %}
  "wait_for": {{crawler_params.wait_for}},
  {% endif %}
  "remove_overlay_elements": {{crawler_params.remove_overlay_elements}},
  "word_count_threshold": {{crawler_params.word_count_threshold}},
  {% if crawler_params.exclude_tags %}
  "exclude_tags": {{crawler_params.exclude_tags}},
  {% endif %}
  "markdown_generator": true,
  "markdown_options": {
    "include_links": {{markdown_params.include_links}},
    "ignore_images": {{markdown_params.ignore_images}},
    "screenshot": {{markdown_params.screenshot}},
    "html2tex": {{markdown_params.html2tex}},
    "skip_external_links": {{markdown_params.skip_external_links}}
  }
}
```

### 2.7 响应处理

```python
# 提取Markdown内容
def extract_markdown(response):
    results = []
    for item in response.get('results', []):
        results.append({
            'url': item.get('url'),
            'markdown': item.get('markdown', ''),
            'success': item.get('success', False),
            'status_code': item.get('status_code'),
            'error_message': item.get('error_message', ''),
            'media': item.get('media', {}),
            'links': item.get('links', {}),
            'metadata': item.get('metadata', {})
        })
    return results
```

## 三、预设配置模板

### 3.1 Flink文档模板

```json
{
  "name": "crawl_flink_docs",
  "description": "Flink官方文档爬取配置",
  "crawler_params": {
    "bypass_cache": false,
    "headless": true,
    "browser_type": "chromium",
    "timeout": 30000,
    "wait_for": "pre.code",
    "remove_overlay_elements": true,
    "exclude_tags": ["nav", "footer", "aside", ".sidebar", ".version-selector"]
  },
  "markdown_params": {
    "include_links": false,
    "ignore_images": true,
    "skip_external_links": true
  }
}
```

### 3.2 快速爬取模板

```json
{
  "name": "quick_crawl",
  "description": "快速爬取配置，适用于简单页面",
  "crawler_params": {
    "bypass_cache": false,
    "headless": true,
    "browser_type": "chromium",
    "timeout": 15000,
    "remove_overlay_elements": true
  },
  "markdown_params": {
    "include_links": true,
    "ignore_images": false
  }
}
```

### 3.3 深度爬取模板

```json
{
  "name": "deep_crawl",
  "description": "深度爬取配置，适用于复杂SPA应用",
  "crawler_params": {
    "bypass_cache": false,
    "headless": true,
    "browser_type": "chromium",
    "timeout": 60000,
    "wait_for": ".content-loaded",
    "remove_overlay_elements": true,
    "verbose": true
  },
  "markdown_params": {
    "include_links": true,
    "ignore_images": false,
    "html2tex": true
  }
}
```

## 四、使用示例

### 4.1 在工作流中调用

```yaml
# 工作流节点配置
node:
  type: tool
  tool: crawl4ai_fetcher
  title: 爬取Flink文档
  inputs:
    urls:
      - "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/"
      - "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/resource-providers/"
    crawler_params:
      wait_for: "pre.code"
      remove_overlay_elements: true
    markdown_params:
      include_links: false
      ignore_images: true
  outputs:
    crawl_results: results
```

### 4.2 错误处理

```python
def handle_crawl_results(results):
    successful = []
    failed = []

    for result in results:
        if result.get('success'):
            successful.append({
                'url': result['url'],
                'markdown': result['markdown']
            })
        else:
            failed.append({
                'url': result['url'],
                'error': result.get('error_message', 'Unknown error')
            })

    return {
        'successful': successful,
        'failed': failed,
        'total': len(results),
        'success_count': len(successful),
        'failed_count': len(failed)
    }
```

## 五、监控与日志

### 5.1 指标监控

```yaml
metrics:
  - name: crawl_requests_total
    type: counter
    description: 总爬取请求数

  - name: crawl_success_rate
    type: gauge
    description: 爬取成功率

  - name: crawl_duration_seconds
    type: histogram
    description: 爬取耗时分布

  - name: crawl_queue_size
    type: gauge
    description: 待处理队列大小
```

### 5.2 日志配置

```yaml
logging:
  level: INFO
  format: json
  outputs:
    - type: console
    - type: file
      path: /var/log/crawl4ai/dify-integration.log
      rotation:
        max_size: 100MB
        max_age: 7d
```
