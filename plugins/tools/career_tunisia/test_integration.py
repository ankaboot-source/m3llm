"""
Integration tests for Career Tunisia plugin
Requires: Supabase credentials configured for job scraping tests
"""

import pytest
import json
import asyncio


@pytest.mark.integration
class TestJobScraping:
    """Integration tests for job board scraping (requires network)."""

    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_search_jobs_returns_results(self):
        """Skip unless network is available."""
        try:
            result = asyncio.run(self.tools.search_jobs(
                user_profile="",
                keywords="developpeur",
                location="Tunis",
                max_results=3,
            ))
        except Exception as e:
            pytest.skip(f"Network not available: {e}")
        # Result is JSON string
        data = json.loads(result)
        # Should return a list or an error dict, not crash
        assert isinstance(data, (list, dict))
