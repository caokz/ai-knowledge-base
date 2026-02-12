"""
Content Cleaner Module
使用LLM清洗和优化爬取的文档内容

Author: AI Assistant
Date: 2025
"""

import re
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import hashlib

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class CleaningLevel(Enum):
    """清洗级别"""
    BASIC = "basic"           # 基础清洗：移除导航、页脚等
    STANDARD = "standard"     # 标准清洗：基础 + 格式规范化
    ADVANCED = "advanced"     # 高级清洗：标准 + 内容去重、合并
    LLM_ENHANCED = "llm"      # LLM增强清洗：高级 + 语义理解


@dataclass
class CleaningConfig:
    """清洗配置"""
    level: CleaningLevel = CleaningLevel.STANDARD
    preserve_code_blocks: bool = True
    preserve_tables: bool = True
    preserve_images: bool = False
    min_content_length: int = 100
    remove_empty_sections: bool = True
    normalize_headings: bool = True
    add_metadata: bool = True
    max_section_length: int = 10000


@dataclass
class DocumentMetadata:
    """文档元数据"""
    title: str
    category: str
    version: str
    language: str
    source_url: str
    crawled_at: str
    content_hash: str
    word_count: int
    sections: List[str] = field(default_factory=list)

    def to_yaml_frontmatter(self) -> str:
        """生成YAML前置元数据"""
        metadata = {
            "title": self.title,
            "category": self.category,
            "version": self.version,
            "language": self.language,
            "source_url": self.source_url,
            "crawled_at": self.crawled_at,
            "content_hash": self.content_hash,
            "word_count": self.word_count
        }

        if self.sections:
            metadata["sections"] = self.sections

        lines = ["---"]
        for key, value in metadata.items():
            if isinstance(value, list):
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
            else:
                lines.append(f"{key}: {value}")
        lines.append("---")
        lines.append("")
        return "\n".join(lines)


class ContentCleaner:
    """
    内容清洗器

    用于清洗和优化爬取的Markdown文档内容
    支持多种清洗级别和自定义规则
    """

    # 常见的导航和页脚元素模式
    NAVIGATION_PATTERNS = [
        r'^\[?\[?首页\]?\]?',
        r'^\[?\[?返回\]?\]?',
        r'^\[?\[?目录\]?\]?',
        r'^\[?\[?导航\]?\]?',
        r'^版本选择',
        r'^语言选择',
        r'^跳转到.*',
        r'^Edit this page',
        r'^Last updated:',
        r'^Contributors:',
        r'^Table of Contents',
        r'^On this page',
        r'^Was this page helpful\?',
    ]

    # 空章节模式
    EMPTY_SECTION_PATTERNS = [
        r'^#+\s*$',
        r'^#+\s+\.{3,}\s*$',
        r'^#+\s+-+\s*$',
    ]

    def __init__(self, config: Optional[CleaningConfig] = None):
        """
        初始化内容清洗器

        Args:
            config: 清洗配置对象
        """
        self.config = config or CleaningConfig()
        self._compile_patterns()

    def _compile_patterns(self):
        """编译正则表达式模式"""
        self.nav_patterns = [re.compile(p, re.MULTILINE | re.IGNORECASE) for p in self.NAVIGATION_PATTERNS]
        self.empty_patterns = [re.compile(p, re.MULTILINE) for p in self.EMPTY_SECTION_PATTERNS]

    def clean(self, raw_markdown: str, url: str, metadata: Optional[Dict] = None) -> Tuple[str, DocumentMetadata]:
        """
        清洗Markdown内容

        Args:
            raw_markdown: 原始Markdown内容
            url: 来源URL
            metadata: 额外的元数据

        Returns:
            (清洗后的内容, 文档元数据)元组
        """
        logger.info(f"Cleaning content from: {url}")

        # 提取元数据
        doc_metadata = self._extract_metadata(raw_markdown, url, metadata)

        # 根据清洗级别执行不同的清洗策略
        if self.config.level == CleaningLevel.BASIC:
            cleaned = self._basic_clean(raw_markdown)
        elif self.config.level == CleaningLevel.STANDARD:
            cleaned = self._standard_clean(raw_markdown)
        elif self.config.level == CleaningLevel.ADVANCED:
            cleaned = self._advanced_clean(raw_markdown)
        else:  # LLM_ENHANCED
            cleaned = self._llm_enhanced_clean(raw_markdown, doc_metadata)

        # 添加元数据
        if self.config.add_metadata:
            frontmatter = doc_metadata.to_yaml_frontmatter()
            cleaned = frontmatter + cleaned

        logger.info(f"Content cleaned. Word count: {doc_metadata.word_count}")
        return cleaned, doc_metadata

    def _extract_metadata(self, markdown: str, url: str, extra_metadata: Optional[Dict]) -> DocumentMetadata:
        """从内容中提取元数据"""
        # 提取标题
        title = self._extract_title(markdown, url)

        # 从URL提取分类
        category = self._extract_category_from_url(url)

        # 从URL提取版本
        version = self._extract_version_from_url(url)

        # 提取语言
        language = self._extract_language_from_url(url)

        # 计算内容哈希
        content_hash = hashlib.md5(markdown.encode()).hexdigest()

        # 统计字数
        word_count = len(markdown.split())

        # 提取章节
        sections = self._extract_sections(markdown)

        return DocumentMetadata(
            title=title,
            category=category,
            version=version,
            language=language,
            source_url=url,
            crawled_at=datetime.now().isoformat(),
            content_hash=content_hash,
            word_count=word_count,
            sections=sections
        )

    def _extract_title(self, markdown: str, url: str) -> str:
        """提取文档标题"""
        # 首先尝试从Markdown中提取第一个一级标题
        match = re.search(r'^#\s+(.+)$', markdown, re.MULTILINE)
        if match:
            return match.group(1).strip()

        # 从URL路径提取
        from urllib.parse import urlparse
        path = urlparse(url).path
        parts = [p for p in path.split('/') if p and p not in ['index.html', 'index.htm']]
        if parts:
            # 将路径转为标题格式
            title = parts[-1].replace('-', ' ').replace('_', ' ').title()
            return title

        return "Untitled Document"

    def _extract_category_from_url(self, url: str) -> str:
        """从URL提取分类"""
        from urllib.parse import urlparse
        path = urlparse(url).path
        parts = path.split('/')

        if 'docs' in parts:
            idx = parts.index('docs')
            if idx + 1 < len(parts):
                return parts[idx + 1]

        return "general"

    def _extract_version_from_url(self, url: str) -> str:
        """从URL提取版本"""
        match = re.search(r'flink-docs-([\w.-]+)', url)
        if match:
            return match.group(1)
        return "1.20"  # 默认版本

    def _extract_language_from_url(self, url: str) -> str:
        """从URL提取语言"""
        if '/zh/' in url or '/zh-CN/' in url:
            return 'zh'
        return 'en'

    def _extract_sections(self, markdown: str) -> List[str]:
        """提取文档章节"""
        sections = []
        for match in re.finditer(r'^#{2,4}\s+(.+)$', markdown, re.MULTILINE):
            section = match.group(1).strip()
            if section and len(section) < 100:  # 排除过长的"标题"
                sections.append(section)
        return sections

    def _basic_clean(self, markdown: str) -> str:
        """基础清洗"""
        lines = markdown.split('\n')
        cleaned_lines = []

        for line in lines:
            # 跳过导航相关行
            if self._is_navigation_line(line):
                continue

            cleaned_lines.append(line)

        return '\n'.join(cleaned_lines)

    def _standard_clean(self, markdown: str) -> str:
        """标准清洗"""
        result = self._basic_clean(markdown)

        # 移除空章节
        if self.config.remove_empty_sections:
            result = self._remove_empty_sections(result)

        # 规范化标题
        if self.config.normalize_headings:
            result = self._normalize_headings(result)

        # 清理多余空行
        result = self._normalize_whitespace(result)

        return result

    def _advanced_clean(self, markdown: str) -> str:
        """高级清洗"""
        result = self._standard_clean(markdown)

        # 移除重复段落
        result = self._remove_duplicates(result)

        # 合并连续的代码块
        if self.config.preserve_code_blocks:
            result = self._merge_code_blocks(result)

        # 优化表格格式
        if self.config.preserve_tables:
            result = self._optimize_tables(result)

        return result

    def _llm_enhanced_clean(self, markdown: str, metadata: DocumentMetadata) -> str:
        """LLM增强清洗（返回原始内容，由Dify LLM节点处理）"""
        logger.warning("LLM enhanced cleaning should be handled by Dify LLM node")
        return self._standard_clean(markdown)

    def _is_navigation_line(self, line: str) -> bool:
        """判断是否为导航行"""
        stripped = line.strip()
        for pattern in self.nav_patterns:
            if pattern.match(stripped):
                return True
        return False

    def _remove_empty_sections(self, markdown: str) -> str:
        """移除空章节"""
        lines = markdown.split('\n')
        result = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # 检查是否为标题行
            if re.match(r'^#+\s', line):
                # 收集该节内容
                section_content = []
                j = i + 1
                while j < len(lines) and not re.match(r'^#+\s', lines[j]):
                    section_content.append(lines[j])
                    j += 1

                # 检查是否为空章节
                content_text = '\n'.join(section_content).strip()
                if content_text and len(content_text) > self.config.min_content_length:
                    result.append(line)
                    result.extend(section_content)
                # 否则跳过该空章节

                i = j
            else:
                result.append(line)
                i += 1

        return '\n'.join(result)

    def _normalize_headings(self, markdown: str) -> str:
        """规范化标题层级"""
        lines = markdown.split('\n')
        result = []

        for line in lines:
            # 确保标题前后有空行
            if re.match(r'^#+\s', line):
                if result and result[-1].strip():
                    result.append('')
                result.append(line)
                if len(lines) > lines.index(line) + 1:
                    next_line = lines[lines.index(line) + 1]
                    if next_line.strip() and not re.match(r'^#+\s', next_line):
                        result.append('')
            else:
                result.append(line)

        return '\n'.join(result)

    def _normalize_whitespace(self, markdown: str) -> str:
        """规范化空白字符"""
        # 将连续的空行压缩为单行
        normalized = re.sub(r'\n{3,}', '\n\n', markdown)
        return normalized.strip()

    def _remove_duplicates(self, markdown: str) -> str:
        """移除重复段落"""
        lines = markdown.split('\n')
        seen = set()
        result = []

        for line in lines:
            stripped = line.strip()
            if stripped and stripped in seen:
                continue
            if stripped:
                seen.add(stripped)
            result.append(line)

        return '\n'.join(result)

    def _merge_code_blocks(self, markdown: str) -> str:
        """合并连续的代码块"""
        # 查找被空行分隔的相同语言代码块
        pattern = r'```(\w+)?\n([\s\S]*?)```'

        def replacer(match):
            lang = match.group(1) or ''
            content = match.group(2).strip()
            return f'```{lang}\n{content}\n```'

        result = re.sub(pattern, replacer, markdown)
        return result

    def _optimize_tables(self, markdown: str) -> str:
        """优化表格格式"""
        # 确保表格对齐
        lines = markdown.split('\n')
        result = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # 检测表格
            if '|' in line and i + 1 < len(lines) and re.match(r'^\|[\s\-:]+\|$', lines[i + 1]):
                # 提取表格所有行
                table_lines = [line]
                j = i + 1
                while j < len(lines) and '|' in lines[j]:
                    table_lines.append(lines[j])
                    j += 1

                # 优化表格对齐
                optimized = self._align_table(table_lines)
                result.extend(optimized)
                i = j
            else:
                result.append(line)
                i += 1

        return '\n'.join(result)

    def _align_table(self, table_lines: List[str]) -> List[str]:
        """对齐表格列"""
        # 解析表格
        rows = [line.split('|')[1:-1] for line in table_lines]
        cols = len(rows[0])

        # 计算每列最大宽度
        col_widths = [0] * cols
        for row in rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(cell.strip()))

        # 重新构建表格
        aligned = []
        for row in rows:
            cells = [cell.strip().ljust(col_widths[i]) for i, cell in enumerate(row)]
            aligned.append('| ' + ' | '.join(cells) + ' |')

        return aligned


class BatchContentCleaner:
    """批量内容清洗器"""

    def __init__(self, config: Optional[CleaningConfig] = None):
        self.config = config or CleaningConfig()
        self.cleaner = ContentCleaner(self.config)
        self.stats = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'skipped': 0
        }

    def clean_batch(self, items: List[Dict]) -> List[Dict]:
        """
        批量清洗内容

        Args:
            items: 包含url和markdown的字典列表

        Returns:
            清洗后的结果列表
        """
        results = []

        for item in items:
            self.stats['total'] += 1

            try:
                url = item.get('url', '')
                markdown = item.get('markdown', '')
                metadata = item.get('metadata', {})

                if not markdown:
                    self.stats['skipped'] += 1
                    continue

                cleaned, doc_metadata = self.cleaner.clean(markdown, url, metadata)

                results.append({
                    'url': url,
                    'original_markdown': markdown,
                    'cleaned_markdown': cleaned,
                    'metadata': doc_metadata,
                    'success': True
                })
                self.stats['success'] += 1

            except Exception as e:
                logger.error(f"Error cleaning {item.get('url', 'unknown')}: {e}")
                results.append({
                    'url': item.get('url', ''),
                    'error': str(e),
                    'success': False
                })
                self.stats['failed'] += 1

        logger.info(f"Batch cleaning completed: {self.stats}")
        return results


def main():
    """命令行入口"""
    import argparse
    import json

    parser = argparse.ArgumentParser(description='Clean and optimize crawled Markdown content')
    parser.add_argument('input', help='Input JSON file with crawled content')
    parser.add_argument('output', help='Output file for cleaned content')
    parser.add_argument('--level', choices=['basic', 'standard', 'advanced', 'llm'],
                        default='standard', help='Cleaning level')
    parser.add_argument('--preserve-code', action='store_true',
                        help='Preserve code blocks formatting')
    parser.add_argument('--add-metadata', action='store_true', default=True,
                        help='Add YAML frontmatter metadata')
    parser.add_argument('--min-length', type=int, default=100,
                        help='Minimum content length for sections')

    args = parser.parse_args()

    # 加载输入文件
    with open(args.input, 'r', encoding='utf-8') as f:
        items = json.load(f)

    # 配置清洗器
    config = CleaningConfig(
        level=CleaningLevel(args.level),
        preserve_code_blocks=args.preserve_code,
        add_metadata=args.add_metadata,
        min_content_length=args.min_length
    )

    # 执行清洗
    batch_cleaner = BatchContentCleaner(config)
    results = batch_cleaner.clean_batch(items)

    # 保存结果
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)

    print(f"Cleaning complete. Output saved to: {args.output}")
    print(f"Statistics: {batch_cleaner.stats}")


if __name__ == "__main__":
    main()
