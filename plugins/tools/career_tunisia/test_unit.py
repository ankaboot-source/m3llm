"""
Unit tests for Career Tunisia plugin
"""

import pytest
import json
from unittest.mock import Mock, patch
import asyncio


class TestValves:
    def test_default_bucket_name(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.bucket_name == "career"

    def test_default_purge_days(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.pdf_purge_days == 30

    def test_supabase_url_default_empty(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.supabase_url == ""


class TestInitialization:
    def test_init(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools is not None
        assert tools.valves is not None
        assert tools.session is not None


class TestBuildUserProfile:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_parse_valid_cv(self):
        cv_text = "Ali Ben Ali\nali@email.com\n+216 12 345 678\nTunis\n\nExperience:\nChef de projet, ACME Corp, 2020-2023"
        result = asyncio.run(self.tools.build_user_profile(cv_text))
        data = json.loads(result)
        assert "name" in data
        assert "raw_cv" in data
        assert data["raw_cv"] == cv_text

    def test_empty_cv_returns_error(self):
        result = asyncio.run(self.tools.build_user_profile(""))
        data = json.loads(result)
        assert "error" in data

    def test_whitespace_only_cv(self):
        result = asyncio.run(self.tools.build_user_profile("   "))
        data = json.loads(result)
        assert "error" in data


class TestParseJobOffer:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_parse_french_offer(self):
        offer_text = "Développeur Web, Société XYZ, Tunis, CDI"
        result = asyncio.run(self.tools.parse_job_offer(offer_text))
        data = json.loads(result)
        assert "language" in data
        assert data["language"] == "fr"
        assert "description" in data

    def test_parse_arabic_offer(self):
        offer_text = "مطلوب مطور ويب للعمل في تونس"
        result = asyncio.run(self.tools.parse_job_offer(offer_text))
        data = json.loads(result)
        assert data["language"] == "ar"

    def test_empty_offer_returns_error(self):
        result = asyncio.run(self.tools.parse_job_offer(""))
        data = json.loads(result)
        assert "error" in data


class TestGenerateCV:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_generate_cv_basic(self):
        profile = json.dumps({
            "name": "Ali Ben Ali",
            "email": "ali@email.com",
            "phone": "+216 12 345 678",
            "city": "Tunis",
            "skills": ["Python", "Django", "React"],
            "experience": [
                {"title": "Chef de projet", "company": "ACME", "period": "2020-2023", "description": "Gestion d'équipe"}
            ],
            "education": [
                {"degree": "Licence", "school": "Université de Tunis", "period": "2016-2019"}
            ],
            "languages": ["Arabe", "Français", "Anglais"]
        })
        offer = json.dumps({
            "title": "Développeur Full Stack",
            "company": "TechCorp",
            "location": "Tunis",
            "language": "fr",
            "required_skills": ["Python", "React"]
        })
        result = asyncio.run(self.tools.generate_cv(profile, offer))
        assert "Ali Ben Ali" in result
        assert "Développeur Full Stack" in result
        assert "TechCorp" in result
        assert "Python" in result

    def test_generate_cv_invalid_profile_json(self):
        result = asyncio.run(self.tools.generate_cv("not json", "{}"))
        data = json.loads(result)
        assert "error" in data

    def test_generate_cv_invalid_offer_json(self):
        result = asyncio.run(self.tools.generate_cv("{}", "not json"))
        data = json.loads(result)
        assert "error" in data


class TestGenerateCoverLetter:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_french_cover_letter(self):
        profile = json.dumps({
            "name": "Ali Ben Ali",
            "email": "ali@email.com",
            "phone": "+216 12 345 678",
            "city": "Tunis"
        })
        offer = json.dumps({
            "title": "Développeur Full Stack",
            "company": "TechCorp",
            "location": "Tunis",
            "language": "fr"
        })
        result = asyncio.run(self.tools.generate_cover_letter(profile, offer))
        assert "Ali Ben Ali" in result
        assert "TechCorp" in result
        assert "Développeur Full Stack" in result
        assert "Madame, Monsieur" in result

    def test_arabic_cover_letter(self):
        profile = json.dumps({
            "name": "محمد بن محمد",
            "city": "تونس"
        })
        offer = json.dumps({
            "title": "مطور ويب",
            "company": "شركة تقنية",
            "language": "ar"
        })
        result = asyncio.run(self.tools.generate_cover_letter(profile, offer))
        assert "محمد بن محمد" in result
        assert "مطور ويب" in result
        assert "طلب توظيف" in result


class TestCreatePdfDocuments:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_missing_supabase_config(self):
        profile = json.dumps({"name": "Test"})
        offer = json.dumps({"title": "Test Offer", "language": "fr"})
        result = asyncio.run(self.tools.create_pdf_documents(profile, offer))
        data = json.loads(result)
        assert "error" in data
        assert "Supabase" in data["error"]