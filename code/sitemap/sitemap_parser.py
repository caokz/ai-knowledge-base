"""
Sitemap Parser Module
解析Flink官方文档的sitemap.xml，提取文档URL列表

Author: AI Assistant
Date: 2025
"""

import xml.etree.ElementTree as ET
import requests
from typing import List, Dict, Optional, Set
from urllib.parse import urljoin, urlparse
import re
import logging
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class SitemapConfig:
    """Sitemap解析配置"""
    base_url: str = "https://nightlies.apache.org/flink/flink-docs-stable"
    language: str = "zh"
    exclude_patterns: List[str] = field(default_factory=lambda: ["**/api/**", "**/release-notes/**"])
    include_patterns: List[str] = field(default_factory=lambda: ["**/docs/**"])
    user_agent: str = "Mozilla/5.0 (compatible; FlinkDocBot/1.0)"
    timeout: int = 30
    max_retries: int = 3


@dataclass
class ParsedUrl:
    """解析后的URL信息"""
    url: str
    category: str
    path: str
    depth: int
    lastmod: Optional[str] = None
    changefreq: Optional[str] = None
    priority: Optional[float] = None

    def to_dict(self) -> Dict:
        return {
            "url": self.url,
            "category": self.category,
            "path": self.path,
            "depth": self.depth,
            "lastmod": self.lastmod,
            "changefreq": self.changefreq,
            "priority": self.priority
        }


class SitemapParser:
    """
    Sitemap解析器

    用于解析Flink官方文档的sitemap.xml，提取符合规则的文档URL列表
    支持语言过滤、路径过滤、模式匹配等功能
    """

    SITEMAP_NAMESPACE = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

    def __init__(self, config: Optional[SitemapConfig] = None):
        """
        初始化Sitemap解析器

        Args:
            config: Sitemap配置对象，如果为None则使用默认配置
        """
        self.config = config or SitemapConfig()
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': self.config.user_agent})

    def _build_sitemap_url(self) -> str:
        """构建sitemap.xml的完整URL"""
        return urljoin(self.config.base_url, '/sitemap.xml')

    def _build_sitemap_index_url(self) -> str:
        """构建sitemap index的完整URL"""
        return urljoin(self.config.base_url, '/sitemap-index.xml')

    def fetch_sitemap(self, url: str) -> str:
        """
        获取sitemap内容

        Args:
            url: sitemap URL

        Returns:
            sitemap XML内容

        Raises:
            requests.RequestException: 获取失败
        """
        for attempt in range(self.config.max_retries):
            try:
                logger.info(f"Fetching sitemap: {url} (attempt {attempt + 1}/{self.config.max_retries})")
                response = self.session.get(url, timeout=self.config.timeout)
                response.raise_for_status()
                return response.text
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                if attempt == self.config.max_retries - 1:
                    raise
        return ""

    def parse_sitemap_xml(self, xml_content: str) -> List[ParsedUrl]:
        """
        解析sitemap XML内容

        Args:
            xml_content: sitemap XML内容

        Returns:
            解析后的URL列表
        """
        try:
            root = ET.fromstring(xml_content)
            results = []

            # 检查是否是sitemap index
            if root.tag.endswith('sitemapindex'):
                sitemaps = root.findall('.//ns:sitemap/ns:loc', self.SITEMAP_NAMESPACE)
                logger.info(f"Found sitemap index with {len(sitemaps)} sitemaps")

                with ThreadPoolExecutor(max_workers=5) as executor:
                    future_to_sitemap = {
                        executor.submit(self.fetch_and_parse_sitemap, loc.text): loc.text
                        for loc in sitemaps
                    }
                    for future in as_completed(future_to_sitemap):
                        try:
                            results.extend(future.result())
                        except Exception as e:
                            logger.error(f"Error processing sitemap: {e}")

                return results

            # 处理普通sitemap
            for url_elem in root.findall('.//ns:url', self.SITEMAP_NAMESPACE):
                loc_elem = url_elem.find('ns:loc', self.SITEMAP_NAMESPACE)
                if loc_elem is None:
                    continue

                url = loc_elem.text
                if not self._should_include_url(url):
                    continue

                parsed = self._parse_url_info(url_elem, url)
                if parsed:
                    results.append(parsed)

            logger.info(f"Parsed {len(results)} URLs from sitemap")
            return results

        except ET.ParseError as e:
            logger.error(f"XML parsing error: {e}")
            return []

    def fetch_and_parse_sitemap(self, url: str) -> List[ParsedUrl]:
        """
        获取并解析单个sitemap

        Args:
            url: sitemap URL

        Returns:
            解析后的URL列表
        """
        try:
            xml_content = self.fetch_sitemap(url)
            return self.parse_sitemap_xml(xml_content)
        except Exception as e:
            logger.error(f"Error fetching/parsing sitemap {url}: {e}")
            return []

    def _should_include_url(self, url: str) -> bool:
        """
        判断URL是否应该被包含

        Args:
            url: 待检查的URL

        Returns:
            True表示包含，False表示排除
        """
        parsed = urlparse(url)
        path = parsed.path

        # 构建语言路径前缀
        language_prefix = f"/{self.config.language}/docs/"
        if self.config.language == "en":
            language_prefix = "/docs/"

        # 检查语言路径
        if language_prefix not in path and "/docs/" not in path:
            return False

        # 检查排除模式
        for pattern in self.config.exclude_patterns:
            if self._match_pattern(path, pattern):
                return False

        # 检查包含模式
        if self.config.include_patterns:
            for pattern in self.config.include_patterns:
                if self._match_pattern(path, pattern):
                    return True
            return False

        return True

    def _match_pattern(self, path: str, pattern: str) -> bool:
        """
        匹配路径模式（支持通配符）

        Args:
            path: URL路径
            pattern: 匹配模式

        Returns:
            是否匹配
        """
        # 将glob模式转换为正则表达式
        regex_pattern = pattern.replace('*', '.*').replace('?', '.')
        regex_pattern = f"^{regex_pattern}$"
        return re.match(regex_pattern, path) is not None

    def _parse_url_info(self, url_elem, url: str) -> Optional[ParsedUrl]:
        """
        解析URL元素信息

        Args:
            url_elem: XML URL元素
            url: URL字符串

        Returns:
            ParsedUrl对象或None
        """
        parsed = urlparse(url)
        path_parts = [p for p in parsed.path.split('/') if p]

        # 提取分类信息
        category = "other"
        if "docs" in path_parts:
            docs_idx = path_parts.index("docs")
            if docs_idx + 1 < len(path_parts):
                category = path_parts[docs_idx + 1]

        # 计算深度
        depth = len([p for p in path_parts if p not in [self.config.language, "docs", "index.html"]])

        # 提取其他元数据
        lastmod = None
        changefreq = None
        priority = None

        lastmod_elem = url_elem.find('ns:lastmod', self.SITEMAP_NAMESPACE)
        if lastmod_elem is not None:
            lastmod = lastmod_elem.text

        changefreq_elem = url_elem.find('ns:changefreq', self.SITEMAP_NAMESPACE)
        if changefreq_elem is not None:
            changefreq = changefreq_elem.text

        priority_elem = url_elem.find('ns:priority', self.SITEMAP_NAMESPACE)
        if priority_elem is not None:
            priority = float(priority_elem.text)

        return ParsedUrl(
            url=url,
            category=category,
            path=parsed.path,
            depth=depth,
            lastmod=lastmod,
            changefreq=changefreq,
            priority=priority
        )

    def parse(self) -> List[ParsedUrl]:
        """
        执行sitemap解析

        Returns:
            解析后的URL列表
        """
        sitemap_url = self._build_sitemap_url()
        logger.info(f"Starting sitemap parsing from: {sitemap_url}")

        try:
            xml_content = self.fetch_sitemap(sitemap_url)
            results = self.parse_sitemap_xml(xml_content)

            # 按深度和优先级排序
            results.sort(key=lambda x: (x.depth, -(x.priority or 0.5)))

            logger.info(f"Sitemap parsing completed. Total URLs: {len(results)}")
            return results

        except Exception as e:
            logger.error(f"Sitemap parsing failed: {e}")
            return []

    def get_categories(self, urls: List[ParsedUrl]) -> Dict[str, List[ParsedUrl]]:
        """
        按分类组织URL

        Args:
            urls: 解析后的URL列表

        Returns:
            按分类组织的URL字典
        """
        categories = {}
        for url_info in urls:
            category = url_info.category
            if category not in categories:
                categories[category] = []
            categories[category].append(url_info)

        # 统计信息
        logger.info(f"URL categories: { {k: len(v) for k, v in categories.items()} }")
        return categories

    def export_urls(self, urls: List[ParsedUrl], output_file: str) -> None:
        """
        导出URL列表到文件

        Args:
            urls: 解析后的URL列表
            output_file: 输出文件路径
        """
        import json

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump([u.to_dict() for u in urls], f, ensure_ascii=False, indent=2)

        logger.info(f"Exported {len(urls)} URLs to: {output_file}")

    @lru_cache(maxsize=1000)
    def get_content_type(self, url: str) -> str:
        """
        获取URL的内容类型（通过HEAD请求）

        Args:
            url: URL地址

        Returns:
            内容类型
        """
        try:
            response = self.session.head(url, timeout=10)
            content_type = response.headers.get('Content-Type', '')
            return content_type.split(';')[0]
        except Exception:
            return 'unknown'


def main():
    """主函数 - 命令行入口"""
    import argparse

    parser = argparse.ArgumentParser(description='Parse Flink documentation sitemap')
    parser.add_argument('--base-url', default='https://nightlies.apache.org/flink/flink-docs-stable',
                        help='Base URL of Flink documentation')
    parser.add_argument('--language', default='zh', choices=['zh', 'en'],
                        help='Documentation language')
    parser.add_argument('--exclude', action='append', dest='exclude_patterns',
                        help='URL patterns to exclude (can be used multiple times)')
    parser.add_argument('--include', action='append', dest='include_patterns',
                        help='URL patterns to include (can be used multiple times)')
    parser.add_argument('--output', '-o', help='Output JSON file path')
    parser.add_argument('--format', choices=['json', 'text', 'count'], default='text',
                        help='Output format')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable verbose logging')

    args = parser.parse_args()

    # 配置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 创建配置
    config = SitemapConfig(
        base_url=args.base_url,
        language=args.language,
        exclude_patterns=args.exclude_patterns or SitemapConfig.exclude_patterns,
        include_patterns=args.include_patterns or SitemapConfig.include_patterns
    )

    # 解析sitemap
    parser_instance = SitemapParser(config)
    results = parser_instance.parse()

    # 输出结果
    if args.format == 'json':
        if args.output:
            parser_instance.export_urls(results, args.output)
        else:
            import json
            print(json.dumps([u.to_dict() for u in results], ensure_ascii=False, indent=2))

    elif args.format == 'count':
        categories = parser_instance.get_categories(results)
        print(f"Total URLs: {len(results)}")
        print("\nCategories:")
        for category, urls in sorted(categories.items()):
            print(f"  {category}: {len(urls)}")

    else:  # text format
        for url_info in results:
            print(f"{url_info.url}")

    logger.info(f"Processing complete. Total URLs: {len(results)}")


if __name__ == "__main__":
    main()
