"""
Unit tests for the OpenStreetMap tool plugin.
Tests individual classes and methods without requiring network access.
"""

import pytest
import asyncio

from unittest.mock import Mock
from openstreetmap import (
    OsmNavigator, OsmEventEmitter, Tools, NO_RESULTS,
    is_overpass_rate_limited, OVERPASS_FALLBACK_URLS, OVERPASS_REQUEST_TIMEOUT,
)


class DummyEventEmitter:
    """Collects events instead of emitting them."""

    def __init__(self):
        self.events = []

    async def __call__(self, event):
        self.events.append(event)


class TestOsmNavigator:
    """Tests for the OsmNavigator routing helper."""

    def setup_method(self):
        self.tools = Tools()
        self.dummy = DummyEventEmitter()
        self.events = OsmEventEmitter(self.dummy, status_indicators=True)
        self.navigator = OsmNavigator(self.tools.valves, self.tools.user_valves, self.events)

    @pytest.mark.asyncio
    async def test_navigate_returns_no_results_when_route_is_none(self, monkeypatch):
        """When ORS returns no route, navigator should return NO_RESULTS without crashing."""
        start = {"lat": 48.8566, "lon": 2.3522, "name": "Paris"}
        destination = {"lat": 50.4501, "lon": 30.5234, "name": "Kyiv"}

        async def fake_nominatim_search(self, place, limit=1):
            return [start if "Paris" in place else destination]

        def fake_calculate_route(self, from_thing, to_thing):
            return None

        from openstreetmap import OsmSearcher, OrsRouter
        monkeypatch.setattr(OsmSearcher, "nominatim_search", fake_nominatim_search)
        monkeypatch.setattr(OrsRouter, "calculate_route", fake_calculate_route)

        result = await self.navigator.navigate("Paris", "Kyiv")

        assert result == NO_RESULTS
        assert not any(
            event.get("data", {}).get("status") == "error"
            for event in self.dummy.events
        )


class TestOverpassRateLimitDetection:
    """Tests for the is_overpass_rate_limited helper."""

    def test_detects_rate_limited_in_body(self):
        assert is_overpass_rate_limited(
            '<?xml version="1.0" encoding="UTF-8"?>\\n<osm>\\n<note>\\n'
            'The data included in this document is from www.openstreetmap.org.\\n'
            'The document has been truncated due to rate_limited in the request.\\n'
            '</note>\\n</osm>'
        )

    def test_detects_quota_in_body(self):
        assert is_overpass_rate_limited(
            '<?xml version="1.0" encoding="UTF-8"?>\\n<osm>\\n<note>\\n'
            'quota exceeded\\n'
            '</note>\\n</osm>'
        )

    def test_returns_false_for_normal_body(self):
        assert not is_overpass_rate_limited(
            '{"version": 0.6, "elements": []}'
        )

    def test_returns_false_for_empty_string(self):
        assert not is_overpass_rate_limited("")


class FakeResponse:
    """Minimal stand-in for requests.Response."""
    def __init__(self, status_code=200, text=""):
        self.status_code = status_code
        self.text = text


def make_searcher():
    """Build a bare OsmSearcher with default valves for testing _call_overpass."""
    tools = Tools()
    dummy = DummyEventEmitter()
    events = OsmEventEmitter(dummy, status_indicators=True)
    from openstreetmap import OsmSearcher
    return OsmSearcher(tools.valves, tools.user_valves, events)


class TestOverpassCallWithRetries:
    """Tests for OsmSearcher._call_overpass retry and fallback logic."""

    @pytest.mark.asyncio
    async def test_success_on_first_call(self, monkeypatch):
        """Successful response on the first attempt should be returned immediately."""
        searcher = make_searcher()
        ok_response = FakeResponse(200, '{"elements":[]}')
        calls = []

        def fake_get(url, params=None, headers=None, timeout=None):
            calls.append(url)
            return ok_response

        monkeypatch.setattr("requests.get", fake_get)
        result = await searcher._call_overpass({"data": "[out:json];(node(1););out;"}, {})
        assert result == ok_response
        assert len(calls) == 1

    @pytest.mark.asyncio
    async def test_rate_limit_then_success(self, monkeypatch):
        """Rate-limit response triggers retry, then succeeds."""
        searcher = make_searcher()
        rate_limited_response = FakeResponse(
            200,
            '<?xml version="1.0" encoding="UTF-8"?>\\n<osm>\\n<note>'
            'rate_limited</note>\\n</osm>'
        )
        ok_response = FakeResponse(200, '{"elements":[]}')
        call_count = [0]

        def fake_get(url, params=None, headers=None, timeout=None):
            call_count[0] += 1
            if call_count[0] == 1:
                return rate_limited_response
            return ok_response

        monkeypatch.setattr("requests.get", fake_get)
        result = await searcher._call_overpass({"data": "test"}, {})
        assert result == ok_response
        assert call_count[0] == 2

    @pytest.mark.asyncio
    async def test_fallback_on_rate_limit_primary(self, monkeypatch):
        """Rate-limit on primary endpoint triggers fallback to secondary."""
        searcher = make_searcher()

        # Mock the valve so delay is 0.01 (fast test)
        searcher.valves.overpass_retry_delay_seconds = 0.01
        searcher.valves.overpass_max_retries = 2

        rate_limited_response = FakeResponse(
            200,
            '<?xml version="1.0" encoding="UTF-8"?>\\n<osm>\\n<note>'
            'rate_limited</note>\\n</osm>'
        )
        ok_response = FakeResponse(200, '{"elements":[]}')
        called_urls = []

        def fake_get(url, params=None, headers=None, timeout=None):
            called_urls.append(url)
            if "lz4" in url:
                return ok_response
            return rate_limited_response

        monkeypatch.setattr("requests.get", fake_get)
        result = await searcher._call_overpass({"data": "test"}, {})
        assert result == ok_response
        # Should have called primary (retries exhausted) then fallback (success)
        assert len(called_urls) > 1
        assert called_urls[-1] != searcher.overpass_turbo_url

    @pytest.mark.asyncio
    async def test_all_endpoints_fail_raises_friendly_exception(self, monkeypatch):
        """When all endpoints fail after retries, raise a user-friendly message."""
        searcher = make_searcher()
        searcher.valves.overpass_retry_delay_seconds = 0.01
        searcher.valves.overpass_max_retries = 1

        error_response = FakeResponse(503, "Service Unavailable")

        def fake_get(url, params=None, headers=None, timeout=None):
            return error_response

        monkeypatch.setattr("requests.get", fake_get)
        with pytest.raises(Exception) as excinfo:
            await searcher._call_overpass({"data": "test"}, {})
        msg = str(excinfo.value)
        assert "temporarily unavailable" in msg.lower() or "try again" in msg.lower()

    @pytest.mark.asyncio
    async def test_timeout_retries(self, monkeypatch):
        """Timeout exception triggers retry."""
        searcher = make_searcher()
        searcher.valves.overpass_retry_delay_seconds = 0.01
        searcher.valves.overpass_max_retries = 2

        ok_response = FakeResponse(200, '{"elements":[]}')
        call_count = [0]

        def fake_get(url, params=None, headers=None, timeout=None):
            call_count[0] += 1
            if call_count[0] == 1:
                raise requests.exceptions.Timeout("timed out")
            return ok_response

        import requests
        monkeypatch.setattr("requests.get", fake_get)
        result = await searcher._call_overpass({"data": "test"}, {})
        assert result == ok_response
        assert call_count[0] == 2
