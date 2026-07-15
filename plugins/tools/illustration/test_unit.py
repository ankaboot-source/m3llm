"""
Unit tests for Illustration plugin
"""

import asyncio
import json
from unittest.mock import Mock, patch

import pytest
import curl_cffi.requests as requests


class TestSearchIllustrationsValidation:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    def test_empty_keywords_returns_error(self):
        result = asyncio.run(self.tools.search_illustrations("", "all"))
        data = json.loads(result)
        assert "error" in data
        assert "keywords" in data["error"].lower()

    def test_whitespace_only_keywords_returns_error(self):
        result = asyncio.run(self.tools.search_illustrations("   ", "all"))
        data = json.loads(result)
        assert "error" in data
        assert "keywords" in data["error"].lower()

    def test_invalid_content_type_returns_error(self):
        result = asyncio.run(self.tools.search_illustrations("cat", "invalid"))
        data = json.loads(result)
        assert "error" in data
        assert "content_type" in data["error"]

    def test_valid_content_types_accepted(self):
        """Valid content types must not trigger a content_type validation error.

        Providers are mocked to return [] per spec; the only error that may
        appear is a "no illustrations found" error, never a content_type error.
        """
        from illustration import Tools
        with patch.object(Tools, "_search_undraw", return_value=[]), \
             patch.object(Tools, "_search_inkscape", return_value=[]), \
             patch.object(Tools, "_search_illlustrations", return_value=[]), \
             patch.object(Tools, "_search_libreclipart", return_value=[]), \
             patch.object(Tools, "_search_iconify", return_value=[]), \
             patch.object(Tools, "_search_wikimedia", return_value=[]), \
             patch.object(Tools, "_search_openverse", return_value=[]), \
             patch.object(Tools, "_search_isorepublic", return_value=[]), \
             patch.object(Tools, "_search_searxng", return_value=[]):
            for ct in ["all", "illustration", "sticker", "photo"]:
                result = asyncio.run(self.tools.search_illustrations("test", ct))
                data = json.loads(result)
                if "error" in data:
                    assert "content_type must be one of" not in data["error"], (
                        f"content_type '{ct}' should be accepted, got: {data['error']}"
                    )


class TestUndrawProvider:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_illustrations_matching_keywords(self, mock_get):
        """New endpoint: GET /api/search?q=<kw> returns {"results":[{_id,title,newSlug,media}]}."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "_id": "1",
                    "title": "Working at desk",
                    "newSlug": "working",
                    "media": "https://cdn.undraw.co/illustration/working.svg",
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_undraw("working")
        assert len(result) == 1
        assert result[0]["url"] is None
        assert result[0]["vector"] == "https://cdn.undraw.co/illustration/working.svg"
        assert result[0]["thumbnail"] == "https://cdn.undraw.co/illustration/working.svg"
        assert result[0]["collection"] == "undraw"
        assert result[0]["content_type"] == "illustration"
        assert result[0]["description"] == "Working at desk"
        # Verify the request used the new endpoint with the `q` param
        args, kwargs = mock_get.call_args
        assert "undraw.co/api/search" in args[0]
        assert kwargs.get("params", {}).get("q") == "working"

    @patch("illustration.illustration.requests.Session.get")
    def test_filters_results_without_media(self, mock_get):
        """Results missing the `media` field are dropped."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {"_id": "1", "title": "No media", "newSlug": "no-media", "media": ""},
                {
                    "_id": "2",
                    "title": "Has media",
                    "newSlug": "has-media",
                    "media": "https://cdn.undraw.co/illustration/has-media.svg",
                },
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_undraw("test")
        assert len(result) == 1
        assert result[0]["url"] is None
        assert result[0]["vector"] == "https://cdn.undraw.co/illustration/has-media.svg"

    @patch("illustration.illustration.requests.Session.get")
    def test_uses_q_param_not_query(self, mock_get):
        """Regression: using `query` returns 400 from the API. We must send `q`."""
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        self.tools._search_undraw("working")
        kwargs = mock_get.call_args.kwargs
        params = kwargs.get("params", {})
        assert "q" in params
        assert "query" not in params

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_empty_when_results_key_missing(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_undraw("working")
        assert result == []

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_empty_on_request_error(self, mock_get):
        """A network/HTTP error from the API returns an empty list, not an exception."""
        mock_get.side_effect = requests.RequestsError("connection failed")
        result = self.tools._search_undraw("working")
        assert result == []


class TestInkscapeProvider:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_items_with_file_links(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "items": [
                {
                    "name": "Cat",
                    "author": "Bob",
                    "license": "CC0",
                    "links": {"file": "https://inkscape.org/cat.svg"},
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_inkscape("cat")
        assert len(result) == 1
        assert result[0]["url"] is None
        assert result[0]["vector"] == "https://inkscape.org/cat.svg"
        assert result[0]["collection"] == "inkscape"
        assert result[0]["author"] == "Bob"
        assert result[0]["license"] == "cc0"

    @patch("illustration.illustration.requests.Session.get")
    def test_includes_copyrighted(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "items": [
                {
                    "name": "Secret Cat",
                    "author": "Bob",
                    "license": "(C)",
                    "links": {"file": "https://inkscape.org/secret-cat.svg"},
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_inkscape("cat")
        assert len(result) == 1
        assert result[0]["license"] == "©"

    @patch("illustration.illustration.requests.Session.get")
    def test_skips_items_without_file_link(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "items": [
                {
                    "name": "No Link",
                    "author": "Bob",
                    "license": "CC0",
                    "links": {},
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_inkscape("cat")
        assert result == []


class TestOpenverseProvider:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_photos_with_metadata(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "url": "https://example.com/photo.jpg",
                    "thumbnail": "https://example.com/thumb.jpg",
                    "title": "Sunset",
                    "creator": "Alice",
                    "license": "cc-by",
                    "license_version": "4.0",
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_openverse("sunset")
        assert len(result) == 1
        assert result[0]["url"] == "https://example.com/photo.jpg"
        assert result[0]["vector"] is None
        assert result[0]["collection"] == "openverse"
        assert result[0]["content_type"] == "photo"
        assert result[0]["license"] == "cc-by"
        assert result[0]["author"] == "Alice"

    @patch("illustration.illustration.requests.Session.get")
    def test_skips_results_without_url(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {"title": "No URL", "creator": "Bob", "license": "cc0"},
                {
                    "url": "https://example.com/ok.jpg",
                    "title": "Has URL",
                    "creator": "Eve",
                    "license": "cc0",
                },
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_openverse("test")
        assert len(result) == 1
        assert result[0]["author"] == "Eve"


class TestIsorepublicProvider:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()
        # Reset lazy caches so each test starts clean
        if hasattr(self.tools, "_isorepublic_tags_cache"):
            del self.tools._isorepublic_tags_cache
        if hasattr(self.tools, "_isorepublic_media_cache"):
            del self.tools._isorepublic_media_cache

    @patch("illustration.illustration.requests.Session.get")
    def test_two_step_scrape(self, mock_get):
        """Tag match → photo_post list → media resolution yields full-size URL."""
        # 1st call: media_tags (page 1) — match "sunset"
        tags_resp = Mock()
        tags_resp.json.return_value = [
            {"id": 42, "name": "Sunset", "slug": "sunset", "count": 120},
            {"id": 7, "name": "Beach", "slug": "beach", "count": 90},
        ]
        tags_resp.raise_for_status = Mock()

        # 2nd call: photo_post (tagged)
        photos_resp = Mock()
        photos_resp.json.return_value = [
            {
                "id": 999,
                "slug": "sunset-beach",
                "link": "https://isorepublic.com/sunset-beach/",
                "title": {"rendered": "Sunset Beach Photo"},
                "featured_media": 5555,
                "media_tags": [42, 7],
            }
        ]
        photos_resp.raise_for_status = Mock()

        # 3rd call: media/5555
        media_resp = Mock()
        media_resp.json.return_value = {
            "source_url": "https://isorepublic.com/wp-content/uploads/sunset-full.jpg",
            "alt_text": "Beautiful sunset over the ocean",
            "caption": {"rendered": ""},
            "media_details": {
                "sizes": {
                    "thumbnail": {
                        "source_url": "https://isorepublic.com/wp-content/uploads/sunset-thumb.jpg"
                    }
                }
            },
        }
        media_resp.raise_for_status = Mock()

        def side_effect(url, params=None, timeout=None):
            if "/media_tags" in url:
                return tags_resp
            if "/media/" in url:
                return media_resp
            if "/photo_post" in url:
                return photos_resp
            raise AssertionError(f"Unexpected URL: {url}")

        mock_get.side_effect = side_effect

        result = self.tools._search_isorepublic("sunset")
        assert len(result) == 1
        assert result[0]["url"] == "https://isorepublic.com/wp-content/uploads/sunset-full.jpg"
        assert result[0]["vector"] is None
        assert result[0]["thumbnail"] == "https://isorepublic.com/wp-content/uploads/sunset-thumb.jpg"
        assert result[0]["collection"] == "isorepublic"
        assert result[0]["content_type"] == "photo"
        assert result[0]["description"] == "Sunset Beach Photo"
        assert result[0]["license"] == "cc0"
        assert result[0]["author"] == "IsoRepublic"

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_empty_when_no_post_links(self, mock_get):
        """No matching tags AND no keyword match in recent posts → empty list."""
        tags_resp = Mock()
        tags_resp.json.return_value = [
            {"id": 1, "name": "Forest", "slug": "forest", "count": 50},
        ]
        tags_resp.raise_for_status = Mock()

        recent_resp = Mock()
        recent_resp.json.return_value = [
            {
                "id": 1,
                "slug": "city-night",
                "title": {"rendered": "City at Night"},
                "featured_media": 100,
            }
        ]
        recent_resp.raise_for_status = Mock()

        def side_effect(url, params=None, timeout=None):
            if "/media_tags" in url:
                return tags_resp
            if "/photo_post" in url:
                return recent_resp
            raise AssertionError(f"Unexpected URL: {url}")

        mock_get.side_effect = side_effect

        result = self.tools._search_isorepublic("nothing")
        assert result == []

    @patch("illustration.illustration.requests.Session.get")
    def test_falls_back_to_recent_when_no_tags(self, mock_get):
        """Empty keywords → no tag match → fall back to recent photos (no filter)."""
        tags_resp = Mock()
        tags_resp.json.return_value = [
            {"id": 1, "name": "Forest", "slug": "forest", "count": 50},
        ]
        tags_resp.raise_for_status = Mock()

        recent_resp = Mock()
        recent_resp.json.return_value = [
            {
                "id": 10,
                "slug": "city-night",
                "title": {"rendered": "City at Night"},
                "featured_media": 1000,
            }
        ]
        recent_resp.raise_for_status = Mock()

        media_resp = Mock()
        media_resp.json.return_value = {
            "source_url": "https://isorepublic.com/city.jpg",
            "alt_text": "",
            "caption": {"rendered": ""},
            "media_details": {"sizes": {}},
        }
        media_resp.raise_for_status = Mock()

        def side_effect(url, params=None, timeout=None):
            if "/media_tags" in url:
                return tags_resp
            if "/media/" in url:
                return media_resp
            if "/photo_post" in url:
                return recent_resp
            raise AssertionError(f"Unexpected URL: {url}")

        mock_get.side_effect = side_effect

        result = self.tools._search_isorepublic("")
        # Empty keywords → no filtering, one recent photo returned
        assert len(result) == 1
        assert result[0]["url"] == "https://isorepublic.com/city.jpg"
        assert result[0]["vector"] is None
        assert result[0]["description"] == "City at Night"

    @patch("illustration.illustration.requests.Session.get")
    def test_tags_cache_is_reused(self, mock_get):
        """Second call should NOT re-fetch media_tags (cache hit)."""
        tags_resp = Mock()
        tags_resp.json.return_value = [
            {"id": 5, "name": "Ocean", "slug": "ocean", "count": 200},
        ]
        tags_resp.raise_for_status = Mock()

        photos_resp = Mock()
        photos_resp.json.return_value = [
            {
                "id": 1,
                "slug": "ocean-wave",
                "title": {"rendered": "Ocean Wave"},
                "featured_media": 200,
            }
        ]
        photos_resp.raise_for_status = Mock()

        media_resp = Mock()
        media_resp.json.return_value = {
            "source_url": "https://isorepublic.com/ocean.jpg",
            "alt_text": "Wave",
            "caption": {"rendered": ""},
            "media_details": {"sizes": {}},
        }
        media_resp.raise_for_status = Mock()

        def side_effect(url, params=None, timeout=None):
            if "/media_tags" in url:
                return tags_resp
            if "/media/" in url:
                return media_resp
            if "/photo_post" in url:
                return photos_resp
            raise AssertionError(f"Unexpected URL: {url}")

        mock_get.side_effect = side_effect

        self.tools._search_isorepublic("ocean")
        tags_calls_after_first = sum(
            1 for call in mock_get.call_args_list
            if "/media_tags" in (call.args[0] if call.args else "")
        )
        # Second call: tags should be cached → 0 additional /media_tags calls
        self.tools._search_isorepublic("ocean")
        tags_calls_after_second = sum(
            1 for call in mock_get.call_args_list
            if "/media_tags" in (call.args[0] if call.args else "")
        )
        assert tags_calls_after_first == tags_calls_after_second
        assert tags_calls_after_first >= 1


class TestSearXNGProvider:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_photos_with_metadata(self, mock_get):
        """SearXNG response is mapped to the standard row shape.

        `source` (the real hosting site) is surfaced as `author`, NOT the
        search engine name — so the user knows where the photo actually
        came from.
        """
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "url": "https://example.com/page",
                    "img_src": "https://example.com/image.jpg",
                    "thumbnail_src": "https://example.com/thumb.jpg",
                    "title": "Couscous Osbane",
                    "content": "A traditional Tunisian dish",
                    "source": "Wikipedia",
                    "engine": "bing images",
                    "engines": ["bing images"],
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_searxng("couscous")
        assert len(result) == 1
        assert result[0]["url"] == "https://example.com/image.jpg"
        assert result[0]["vector"] is None
        assert result[0]["thumbnail"] == "https://example.com/thumb.jpg"
        assert result[0]["description"] == "Couscous Osbane"
        assert result[0]["author"] == "Wikipedia"  # NOT "bing images"
        assert result[0]["collection"] == "searxng"
        assert result[0]["content_type"] == "photo"
        assert result[0]["license"] == "©"

    @patch("illustration.illustration.requests.Session.get")
    def test_source_missing_falls_back_to_engine(self, mock_get):
        """When `source` is None/empty, `author` falls back to the engine name."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "url": "https://example.com/page",
                    "img_src": "https://example.com/image.jpg",
                    "thumbnail_src": "https://example.com/thumb.jpg",
                    "title": "No Source Listed",
                    "source": None,
                    "engine": "bing images",
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_searxng("test")
        assert len(result) == 1
        assert result[0]["author"] == "bing images"

    @patch("illustration.illustration.requests.Session.get")
    def test_skips_results_without_img_src(self, mock_get):
        """Results missing `img_src` are dropped (cannot embed a non-image)."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "url": "https://example.com/page",
                    "title": "No Image",
                    "source": "Wikipedia",
                },
                {
                    "url": "https://example.com/page2",
                    "img_src": "https://example.com/has-image.jpg",
                    "thumbnail_src": "https://example.com/has-thumb.jpg",
                    "title": "Has Image",
                    "source": "Flickr",
                },
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_searxng("test")
        assert len(result) == 1
        assert result[0]["author"] == "Flickr"

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_empty_when_results_key_missing(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_searxng("anything")
        assert result == []

    @patch("illustration.illustration.requests.Session.get")
    def test_returns_empty_on_request_error(self, mock_get):
        """A network/HTTP error from SearXNG returns an empty list, not an exception."""
        mock_get.side_effect = requests.RequestsError("connection failed")
        result = self.tools._search_searxng("couscous")
        assert result == []

    @patch("illustration.illustration.requests.Session.get")
    def test_sends_json_format_and_image_category(self, mock_get):
        """The request must use format=json and categories=images so SearXNG
        returns JSON (without format=json it returns 406/HTML)."""
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        self.tools._search_searxng("couscous")
        kwargs = mock_get.call_args.kwargs
        params = kwargs.get("params", {})
        assert params.get("format") == "json"
        assert params.get("categories") == "images"
        assert "q" in params

    @patch("illustration.illustration.requests.Session.get")
    def test_caps_results_at_max(self, mock_get):
        """At most `max_results_per_provider` (default 5) rows are returned."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "img_src": f"https://example.com/img{i}.jpg",
                    "thumbnail_src": f"https://example.com/thumb{i}.jpg",
                    "title": f"Image {i}",
                    "source": "Wikipedia",
                }
                for i in range(20)
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_searxng("test")
        assert len(result) == self.tools.valves.max_results_per_provider


class TestStickerProviders:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_illlustrations_scrapes_homepage(self, mock_get):
        mock_resp = Mock()
        mock_resp.text = (
            '<html><body>'
            '<section class="illus">'
            '<span>130: Covid Virus</span>'
            '<a href="/static/abc123/130-covid-virus.svg">SVG</a>'
            '<a href="/static/abc123/130-covid-virus.png">PNG</a>'
            '</section>'
            '<section class="illus">'
            '<span>045: Star Shape</span>'
            '<a href="/static/def456/045-star-shape.svg">SVG</a>'
            '</section>'
            '</body></html>'
        )
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_illlustrations("star")
        assert len(result) == 1
        assert result[0]["collection"] == "illlustrations.co"
        assert result[0]["content_type"] == "sticker"
        assert result[0]["description"] == "Star Shape"
        assert result[0]["url"] == "https://illlustrations.co/static/def456/045-star-shape.png"
        assert result[0]["vector"] == "https://illlustrations.co/static/def456/045-star-shape.svg"
        assert result[0]["thumbnail"] == "https://illlustrations.co/static/def456/045-star-shape.png"
        assert result[0]["license"] == "cc0"

    @patch("illustration.illustration.requests.Session.get")
    def test_illlustrations_filters_non_matching(self, mock_get):
        mock_resp = Mock()
        mock_resp.text = (
            '<html><body>'
            '<section class="illus">'
            '<span>130: Covid Virus</span>'
            '<a href="/static/abc123/130-covid-virus.svg">SVG</a>'
            '</section>'
            '<section class="illus">'
            '<span>045: Star Shape</span>'
            '<a href="/static/def456/045-star-shape.svg">SVG</a>'
            '</section>'
            '</body></html>'
        )
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_illlustrations("nonexistent")
        assert result == []

    @patch("illustration.illustration.requests.Session.get")
    def test_libreclipart_scrapes_browse(self, mock_get):
        mock_resp = Mock()
        mock_resp.text = (
            '<html><body>'
            '<div class="gallery-image-card">'
            '<a href="https://libreclipart.org/en/vectors/shapes/star-shape/123">'
            '<img src="https://lt-next.sfo3.digitaloceanspaces.com/storage_clipart/123/star.png" alt="Star Shape">'
            '</a>'
            '</div>'
            '<div class="gallery-image-card">'
            '<a href="https://libreclipart.org/en/vectors/nature/flower/456">'
            '<img src="https://lt-next.sfo3.digitaloceanspaces.com/storage_clipart/456/flower.png" alt="Flower">'
            '</a>'
            '</div>'
            '</body></html>'
        )
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        result = self.tools._search_libreclipart("star")
        assert len(result) == 1
        assert result[0]["collection"] == "libreclipart"
        assert result[0]["content_type"] == "sticker"
        assert result[0]["url"] == "https://lt-next.sfo3.digitaloceanspaces.com/storage_clipart/123/star.png"
        assert result[0]["vector"] is None
        assert result[0]["thumbnail"] == "https://lt-next.sfo3.digitaloceanspaces.com/storage_clipart/123/star.png"
        assert result[0]["description"] == "Star Shape"
        assert result[0]["license"] == "cc0"


class TestIconify:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_iconify_search_returns_svg_with_brand_color(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "icons": ["mdi:star", "mdi:heart", "streamline-stickies-color:reward"],
            "total": 3,
            "limit": 10,
        }
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        results = self.tools._search_iconify("star")
        assert len(results) == 3
        # Monochrome icons get brand color
        assert "color=%234a3a30" in results[0]["vector"]
        assert results[0]["url"] is None
        assert results[0]["content_type"] == "sticker"
        assert results[0]["collection"] == "iconify"
        # Colored stickers don't get brand color
        assert "color=" not in results[2]["vector"]
        assert "stickies" in results[2]["vector"]

    @patch("illustration.illustration.requests.Session.get")
    def test_iconify_empty_results(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {"icons": [], "total": 0, "limit": 10}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp
        results = self.tools._search_iconify("nonexistentterm")
        assert results == []

    @patch("illustration.illustration.requests.Session.get")
    def test_iconify_network_error(self, mock_get):
        mock_get.side_effect = requests.RequestsError("timeout")
        results = self.tools._search_iconify("star")
        assert results == []


class TestWikimedia:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    @patch("illustration.illustration.requests.Session.get")
    def test_wikimedia_search_returns_png_and_svg(self, mock_get):
        # First call: search
        search_resp = Mock()
        search_resp.json.return_value = {
            "query": {
                "search": [
                    {"title": "File:Star icon.svg"},
                    {"title": "File:Red star.png"},
                    {"title": "File:Not an image.txt"},  # should be filtered
                ]
            }
        }
        search_resp.raise_for_status = Mock()
        # Second call: imageinfo
        info_resp = Mock()
        info_resp.json.return_value = {
            "query": {
                "pages": {
                    "1": {"title": "File:Star icon.svg", "imageinfo": [{"url": "https://upload.wikimedia.org/star.svg", "extmetadata": {"LicenseShortName": {"value": "CC0"}, "Artist": {"value": "<a>John</a>"}}}]},
                    "2": {"title": "File:Red star.png", "imageinfo": [{"url": "https://upload.wikimedia.org/red_star.png", "extmetadata": {"LicenseShortName": {"value": "CC-BY-4.0"}, "Artist": {"value": "Jane"}}}]},
                }
            }
        }
        info_resp.raise_for_status = Mock()
        mock_get.side_effect = [search_resp, info_resp]

        results = self.tools._search_wikimedia("star")
        assert len(results) == 2
        # SVG result
        assert results[0]["url"] is None
        assert results[0]["vector"] == "https://upload.wikimedia.org/star.svg"
        assert results[0]["license"] == "cc0"
        assert results[0]["author"] == "John"
        # PNG result
        assert results[1]["url"] == "https://upload.wikimedia.org/red_star.png"
        assert results[1]["vector"] is None
        assert results[1]["license"] == "cc-by"
        assert results[1]["collection"] == "wikimedia"

    @patch("illustration.illustration.requests.Session.get")
    def test_wikimedia_no_results(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {"query": {"search": []}}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp
        results = self.tools._search_wikimedia("nonexistent")
        assert results == []

    @patch("illustration.illustration.requests.Session.get")
    def test_wikimedia_network_error(self, mock_get):
        mock_get.side_effect = requests.RequestsError("timeout")
        results = self.tools._search_wikimedia("star")
        assert results == []


class TestErrorHandling:
    def setup_method(self):
        from illustration import Tools
        self.tools = Tools()

    def test_provider_failure_skipped(self):
        """A failing provider should be skipped, successful providers should still contribute."""
        from illustration import Tools
        with patch.object(
            Tools, "_search_undraw",
            side_effect=requests.RequestsError("boom"),
        ), patch.object(
            Tools, "_search_inkscape", return_value=[{"url": "ink"}],
        ), patch.object(
            Tools, "_search_illlustrations", return_value=[{"url": "ill"}],
        ), patch.object(
            Tools, "_search_libreclipart", return_value=[{"url": "lib"}],
        ), patch.object(
            Tools, "_search_iconify", return_value=[{"url": "ico"}],
        ), patch.object(
            Tools, "_search_wikimedia", return_value=[{"url": "wik"}],
        ), patch.object(
            Tools, "_search_openverse", return_value=[{"url": "opv"}],
        ), patch.object(
            Tools, "_search_isorepublic", return_value=[{"url": "iso"}],
        ), patch.object(
            Tools, "_search_searxng", return_value=[{"url": "srx"}],
        ):
            result = asyncio.run(self.tools.search_illustrations("test", "all"))
            data = json.loads(result)
            assert isinstance(data, dict)
            assert "results" in data
            assert "_instruction" in data
            assert isinstance(data["results"], list)
            urls = {item["url"] for item in data["results"]}
            assert "ink" in urls
            assert "ill" in urls
            assert "lib" in urls
            assert "ico" in urls
            assert "wik" in urls
            assert "opv" in urls
            assert "iso" in urls
            assert "srx" in urls
            assert "error" not in data

    def test_all_providers_fail_returns_error(self):
        """When every provider fails, the result is an error JSON object."""
        from illustration import Tools
        with patch.object(
            Tools, "_search_undraw", side_effect=requests.RequestsError("boom1"),
        ), patch.object(
            Tools, "_search_inkscape", side_effect=requests.RequestsError("boom2"),
        ), patch.object(
            Tools, "_search_illlustrations", side_effect=requests.RequestsError("boom3"),
        ), patch.object(
            Tools, "_search_libreclipart", side_effect=requests.RequestsError("boom4"),
        ), patch.object(
            Tools, "_search_iconify", side_effect=requests.RequestsError("boom5"),
        ), patch.object(
            Tools, "_search_wikimedia", side_effect=requests.RequestsError("boom6"),
        ), patch.object(
            Tools, "_search_openverse", side_effect=requests.RequestsError("boom7"),
        ), patch.object(
            Tools, "_search_isorepublic", side_effect=requests.RequestsError("boom8"),
        ), patch.object(
            Tools, "_search_searxng", side_effect=requests.RequestsError("boom9"),
        ):
            result = asyncio.run(self.tools.search_illustrations("test", "all"))
            data = json.loads(result)
            assert "error" in data
            assert isinstance(data, dict)


class TestToolsValves:
    def test_default_max_results(self):
        from illustration import Tools
        tools = Tools()
        assert tools.valves.max_results_per_provider == 5

    def test_default_timeout(self):
        from illustration import Tools
        tools = Tools()
        assert tools.valves.timeout == 15

    def test_init_creates_session(self):
        from illustration import Tools
        tools = Tools()
        assert tools.session is not None
        assert "User-Agent" in tools.session.headers
