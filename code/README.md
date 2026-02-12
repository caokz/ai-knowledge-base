# Flink文档爬取系统 - 基于Dify和Crawl4AI

## 项目简介

本项目实现了一个针对 **Flink 官方文档** 的知识库抓取方案，核心在于将 **Crawl4AI** 卓越的网页解析能力与 **Dify** 的工作流编排能力结合，从一个 Base URL 出发，递归抓取、清洗并产出高质量的 Markdown 文档。

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         Dify Workflow                            │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐       │
│  │ URL Discovery│───▶│  Iteration   │───▶│  Aggregation │       │
│  │  (Sitemap)   │    │   Processor  │    │    & Output  │       │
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

## 核心组件

| 组件 | 描述 |
|------|------|
| **Crawl4AI Server** | 执行网页渲染、CSS过滤、Markdown转换的独立API服务 |
| **Dify Workflow** | 控制爬取逻辑，包括URL发现、循环遍历、LLM语义清洗 |
| **自定义工具** | Dify中配置的Crawl4AI调用工具 |
| **内容清洗器** | 使用LLM清洗爬取内容的Python模块 |

## 目录结构

```
ai-knowledge-base/
├── docs/                          # 文档目录
│   ├── design/                    # 设计文档
│   │   ├── Dify工作流设计-基于Crawl4AI.md
│   │   └── Dify自定义工具-Crawl4AI集成配置.md
│   ├── deployment/                # 部署文档
│   │   └── 部署与运维手册.md
│   └── requirements/              # 需求文档
│       └── Crawl4AI_On_Dify网页爬取需求分析和设计.md
│
├── code/                          # 代码目录
│   ├── dify/                      # Dify配置
│   │   ├── tools/                 # 自定义工具配置
│   │   │   └── crawl4ai_fetcher.yaml
│   │   └── workflows/             # 工作流配置
│   │       └── flink_docs_crawler.json
│   │
│   ├── sitemap/                   # Sitemap解析器
│   │   └── sitemap_parser.py
│   │
│   ├── processor/                 # 内容处理器
│   │   └── content_cleaner.py
│   │
│   ├── docker/                    # Docker配置
│   │   ├── docker-compose.yml
│   │   └── .env.example
│   │
│   ├── config/                    # 配置文件
│   │   └── nginx/
│   │       └── nginx.conf
│   │
│   ├── tests/                     # 测试文件
│   │   └── test_sitemap_parser.py
│   │
│   └── utils/                     # 工具脚本
│       ├── deployment_helper.py
│       └── workflow_exporter.py
```

## 快速开始

### 1. 前置要求

- Docker 和 Docker Compose
- Python 3.9+
- 至少 8GB 内存
- 至少 20GB 磁盘空间

### 2. 初始化项目

```bash
# 进入代码目录
cd code

# 运行初始化脚本
python utils/deployment_helper.py init

# 这将创建必要的目录结构并生成配置文件
```

### 3. 配置环境变量

```bash
# 复制环境变量模板
cp docker/.env.example docker/.env

# 编辑.env文件，填入你的配置
# 特别是LLM API配置（如OpenAI API Key）
```

### 4. 部署服务

```bash
# 使用部署脚本
python utils/deployment_helper.py deploy

# 或使用docker-compose
cd docker
docker-compose up -d
```

### 5. 访问Dify

打开浏览器访问: `http://localhost:3000`

首次访问需要创建管理员账号。

### 6. 导入工作流和工具

1. 进入 Dify 控制台
2. **工具** -> **自定义工具** -> 导入 `code/dify/tools/crawl4ai_fetcher.yaml`
3. **工作流** -> **导入工作流** -> 选择 `code/dify/workflows/flink_docs_crawler.json`

### 7. 运行爬取

在工作流页面配置参数并执行：

- **基础URL**: `https://nightlies.apache.org/flink/flink-docs-stable`
- **语言**: `zh` (中文) 或 `en` (英文)
- **批次大小**: `50`

## 常用命令

```bash
# 查看服务状态
python utils/deployment_helper.py status

# 查看日志
python utils/deployment_helper.py logs -f

# 重启服务
python utils/deployment_helper.py restart

# 停止服务
python utils/deployment_helper.py stop

# 备份数据
python utils/deployment_helper.py backup

# 清理资源
python utils/deployment_helper.py cleanup --volumes
```

## 工作流说明

### 节点说明

1. **开始节点** - 配置爬取参数
2. **Sitemap解析器** - 从Flink官网sitemap提取文档URL列表
3. **分批处理** - 将URL列表按批次分割
4. **迭代处理器** - 并发处理每批URL
   - 调用Crawl4AI工具爬取页面
   - 使用LLM清洗内容
   - 保存Markdown文件
5. **结果汇总** - 统计处理结果
6. **结束节点** - 输出汇总信息

### 自定义工具配置

在Dify中创建名为 `crawl4ai_fetcher` 的自定义工具，配置如下：

- **API地址**: `http://crawl4ai:11235/crawl`
- **请求方法**: POST
- **主要参数**:
  - `urls`: URL列表
  - `crawler_params`: 爬虫参数（等待选择器、超时等）
  - `markdown_params`: Markdown转换参数

## 测试

```bash
# 运行sitemap解析器测试
cd code
python -m pytest tests/test_sitemap_parser.py -v

# 测试内容清洗器
python processor/content_cleaner.py --help
```

## 配置参考

### Crawl4AI爬虫参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `wait_for` | CSS选择器，等待元素加载 | `pre.code` |
| `remove_overlay_elements` | 移除浮动元素 | `true` |
| `timeout` | 页面加载超时(ms) | `30000` |
| `exclude_tags` | 排除的HTML标签 | `["nav", "footer", "aside"]` |

### 内容清洗级别

| 级别 | 描述 |
|------|------|
| `basic` | 基础清洗：移除导航、页脚 |
| `standard` | 标准清洗：基础 + 格式规范化 |
| `advanced` | 高级清洗：标准 + 去重、合并 |
| `llm` | LLM增强：高级 + 语义理解 |

## 故障排查

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| Crawl4AI连接失败 | 服务未启动 | `docker-compose restart crawl4ai` |
| 爬取内容为空 | 页面渲染未完成 | 增加 `wait_for` 等待时间 |
| LLM清洗失败 | API配置错误 | 检查API Key配置 |
| 内存不足 | 并发过高 | 降低 `MAX_CONCURRENT` 值 |

## 扩展说明

### 支持其他文档站点

修改 `sitemap_parser.py` 中的配置：

```python
config = SitemapConfig(
    base_url="https://your-docs-site.com",
    language="zh",
    include_patterns=["**/docs/**"],
    exclude_patterns=["**/api/**"]
)
```

### 自定义LLM清洗Prompt

在Dify工作流的LLM节点中修改system prompt，添加特定的清洗规则。

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！

## 相关资源

- [Crawl4AI官方文档](https://github.com/unclecode/crawl4ai)
- [Dify官方文档](https://docs.dify.ai/)
- [Flink官方文档](https://nightlies.apache.org/flink/flink-docs-stable/)
