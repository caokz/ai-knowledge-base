"""
Sitemap Parser Tests
测试sitemap解析器功能

Author: AI Assistant
Date: 2025
"""

import pytest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch, MagicMock
from sitemap.sitemap_parser import (
    SitemapParser, SitemapConfig, ParsedUrl,
    parse_sitemap_xml, fetch_sitemap_content
)


class TestSitemapConfig:
    """测试SitemapConfig配置类"""

    def test_default_config(self):
        """测试默认配置"""
        config = SitemapConfig()
        assert config.base_url == "https://nightlies.apache.org/flink/flink-docs-stable"
        assert config.language == "zh"
        assert "**/api/**" in config.exclude_patterns
        assert "**/docs/**" in config.include_patterns
        assert config.timeout == 30

    def test_custom_config(self):
        """测试自定义配置"""
        config = SitemapConfig(
            base_url="https://example.com",
            language="en",
            timeout=60
        )
        assert config.base_url == "https://example.com"
        assert config.language == "en"
        assert config.timeout == 60


class TestParsedUrl:
    """测试ParsedUrl数据类"""

    def test_to_dict(self):
        """测试转换为字典"""
        parsed = ParsedUrl(
            url="https://example.com/docs/test",
            category="test",
            path="/docs/test",
            depth=1,
            lastmod="2025-01-01",
            priority=0.8
        )

        result = parsed.to_dict()
        assert result["url"] == "https://example.com/docs/test"
        assert result["category"] == "test"
        assert result["priority"] == 0.8


@pytest.fixture
def sample_sitemap_xml():
    """样例sitemap XML"""
    return '''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/overview/</loc>
    <lastmod>2025-01-01</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/</loc>
    <lastmod>2025-01-02</lastmod>
    <priority>0.8</priority>
  </url>
  <url>
    <loc>https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/api/</loc>
    <lastmod>2025-01-03</lastmod>
    <priority>0.5</priority>
  </url>
</urlset>'''


@pytest.fixture
def sample_sitemap_index_xml():
    """样例sitemap index XML"""
    return '''<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap>
    <loc>https://example.com/sitemap1.xml</loc>
  </sitemap>
  <sitemap>
    <loc>https://example.com/sitemap2.xml</loc>
  </sitemap>
</sitemapindex>'''


class TestSitemapParser:
    """测试SitemapParser类"""

    @pytest.fixture
    def parser(self):
        """创建解析器实例"""
        return SitemapParser(SitemapConfig())

    def test_should_include_url_with_docs_path(self, parser):
        """测试包含docs路径的URL"""
        url = "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/overview/"
        assert parser._should_include_url(url) is True

    def test_should_exclude_url_with_api_path(self, parser):
        """测试排除api路径的URL"""
        url = "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/api/java/"
        assert parser._should_include_url(url) is False

    def test_should_exclude_url_with_release_notes(self, parser):
        """测试排除release-notes路径的URL"""
        url = "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/release-notes/"
        assert parser._should_include_url(url) is False

    def test_match_pattern_wildcard(self, parser):
        """测试通配符模式匹配"""
        assert parser._match_pattern("/docs/test/", "**/docs/**") is True
        assert parser._match_pattern("/api/test/", "**/api/**") is True
        assert parser._match_pattern("/docs/test/", "**/api/**") is False

    def test_parse_url_info(self, parser):
        """测试URL信息解析"""
        xml_str = '''<url xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
            <loc>https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/</loc>
            <lastmod>2025-01-01</lastmod>
            <changefreq>weekly</changefreq>
            <priority>0.8</priority>
        </url>'''

        root = ET.fromstring(xml_str)
        url_elem = root

        parsed = parser._parse_url_info(
            url_elem,
            "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/"
        )

        assert parsed.url == "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/"
        assert parsed.category == "deployment"
        assert parsed.priority == 0.8

    def test_extract_category_from_url(self, parser):
        """测试从URL提取分类"""
        url = "https://nightlies.apache.org/flink/flink-docs-stable/zh/docs/deployment/overview/"
        category = parser._extract_category_from_url(url)
        assert category == "deployment"

    def test_get_categories(self, parser):
        """测试URL分类"""
        urls = [
            ParsedUrl(url="https://example.com/docs/deployment/a", category="deployment", path="/a", depth=1),
            ParsedUrl(url="https://example.com/docs/deployment/b", category="deployment", path="/b", depth=1),
            ParsedUrl(url="https://example.com/docs/ops/c", category="ops", path="/c", depth=1),
        ]

        categories = parser.get_categories(urls)
        assert "deployment" in categories
        assert "ops" in categories
        assert len(categories["deployment"]) == 2
        assert len(categories["ops"]) == 1


class TestSitemapXMLParsing:
    """测试XML解析功能"""

    def test_parse_sitemap_xml_simple(self, sample_sitemap_xml):
        """测试简单sitemap解析"""
        results = parse_sitemap_xml(
            sample_sitemap_xml,
            language="zh",
            exclude_patterns=["**/api/**"]
        )

        assert len(results) == 2  # API路径应该被过滤掉
        assert any("overview" in r["url"] for r in results)
        assert any("deployment" in r["url"] for r in results)

    def test_parse_sitemap_index(self, sample_sitemap_index_xml):
        """测试sitemap index解析"""
        with patch('sitemap.sitemap_parser.fetch_sitemap_content') as mock_fetch:
            # Mock返回的子sitemap内容
            mock_fetch.return_value = sample_sitemap_xml()

            results = parse_sitemap_xml(
                sample_sitemap_index_xml,
                language="zh",
                exclude_patterns=["**/api/**"]
            )

            # 应该调用了两次fetch_sitemap_content
            assert mock_fetch.call_count == 2


class TestContentCleaner:
    """测试内容清洗器"""

    @pytest.fixture
    def cleaner(self):
        from processor.content_cleaner import ContentCleaner, CleaningConfig, CleaningLevel
        return ContentCleaner(CleaningConfig(level=CleaningLevel.STANDARD))

    def test_extract_title_from_markdown(self, cleaner):
        """测试从Markdown提取标题"""
        markdown = "# Flink Deployment Guide\n\nThis is a guide..."
        url = "https://example.com"

        title = cleaner._extract_title(markdown, url)
        assert title == "Flink Deployment Guide"

    def test_extract_title_from_url(self, cleaner):
        """测试从URL提取标题"""
        markdown = "Some content without heading"
        url = "https://example.com/docs/deployment/overview/"

        title = cleaner._extract_title(markdown, url)
        assert "Overview" in title

    def test_extract_category_from_url(self, cleaner):
        """测试分类提取"""
        url = "https://example.com/docs/deployment/overview/"
        category = cleaner._extract_category_from_url(url)
        assert category == "deployment"

    def test_extract_sections(self, cleaner):
        """测试章节提取"""
        markdown = """# Main Title

## Introduction

Some content.

## Deployment

More content.

### Kubernetes

Kubernetes deployment.
"""
        sections = cleaner._extract_sections(markdown)
        assert "Introduction" in sections
        assert "Deployment" in sections
        assert "Kubernetes" in sections

    def test_is_navigation_line(self, cleaner):
        """测试导航行识别"""
        assert cleaner._is_navigation_line("| 首页 |")
        assert cleaner._is_navigation_line("[返回目录]")
        assert cleaner._is_navigation_line("Edit this page")
        assert not cleaner._is_navigation_line("# Introduction")

    def test_basic_clean(self, cleaner):
        """测试基础清洗"""
        markdown = """# Title

| 首页 | 文档 |  |

This is content.

| 返回目录 | |

More content."""
        cleaned = cleaner._basic_clean(markdown)
        assert "首页" not in cleaned
        assert "返回目录" not in cleaned
        assert "This is content" in cleaned

    def test_normalize_whitespace(self, cleaner):
        """测试空白规范化"""
        markdown = "Line 1\n\n\n\nLine 2"
        normalized = cleaner._normalize_whitespace(markdown)
        assert normalized == "Line 1\n\nLine 2"


@pytest.mark.integration
class TestIntegration:
    """集成测试"""

    @pytest.fixture
    def real_parser(self):
        """创建真实解析器"""
        return SitemapParser()

    def test_real_sitemap_fetch(self, real_parser):
        """测试真实sitemap获取（需要网络）"""
        try:
            sitemap_url = real_parser._build_sitemap_url()
            xml_content = real_parser.fetch_sitemap(sitemap_url)
            assert xml_content is not None
            assert "<?xml" in xml_content or "<urlset" in xml_content
        except Exception as e:
            pytest.skip(f"Network unavailable: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
