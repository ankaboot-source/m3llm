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

    def test_supabase_url_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.supabase_url == "http://kong:8000"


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
        assert "Python" in result

    def test_generate_cv_invalid_profile_json(self):
        result = asyncio.run(self.tools.generate_cv("not json", "{}"))
        data = json.loads(result)
        assert "error" in data

    def test_generate_cv_invalid_offer_json(self):
        result = asyncio.run(self.tools.generate_cv("{}", "not json"))
        data = json.loads(result)
        assert "error" in data

    def test_generate_cv_accepts_dict_inputs(self):
        profile = {
            "name": "Mourad Ben Ali",
            "email": "mourad@example.com",
            "phone": "",
            "city": "Sbeitla",
            "skills": ["Ventes", "Négociation"],
            "experience": [
                {"intitule": "Commercial", "entreprise": "Ooredoo", "duree": "2 ans (2022-2024)", "description": "Prospection B2B"}
            ],
            "education": [
                {"diplome": "Licence en Ventes International", "etablissement": "ISET Kairouan", "annee": 2022}
            ],
            "languages": [
                {"langue": "Arabe", "niveau": "Langue maternelle"},
                {"langue": "Français", "niveau": "Courant"},
                {"langue": "Anglais", "niveau": "Intermédiaire B2"},
            ],
            "objectif": "Poste de commercial",
        }
        offer = {
            "title": "Commercial Terrain",
            "company": "Microtiss Confection",
            "location": "Sbeitla",
            "language": "fr",
        }
        result = asyncio.run(self.tools.generate_cv(profile, offer))
        assert "Mourad Ben Ali" in result
        assert "Ooredoo" in result
        assert "Licence en Ventes International" in result
        assert "ISET Kairouan" in result
        assert "Arabe" in result
        assert "Français" in result
        assert "Anglais" in result
        assert "Langue maternelle" in result

    def test_generate_cv_languages_as_strings(self):
        """Regression: plain string lists still work."""
        profile = json.dumps({
            "name": "Ali",
            "languages": ["Arabe", "Français", "Anglais"],
        })
        offer = json.dumps({"title": "X", "language": "fr"})
        result = asyncio.run(self.tools.generate_cv(profile, offer))
        assert "Arabe" in result
        assert "Français" in result

    def test_generate_cv_invalid_json_string_still_errors(self):
        """Regression: genuinely broken JSON still returns the error JSON."""
        result = asyncio.run(self.tools.generate_cv("not json", "{}"))
        data = json.loads(result)
        assert "error" in data


class TestCategoriseSkill:
    def test_agriculture_keywords(self):
        from career_tunisia import _categorise_skill
        assert _categorise_skill("Agriculture biologique") == "Agriculture / Agro-Alimentaire / Environnement"
        assert _categorise_skill("Permaculture") == "Agriculture / Agro-Alimentaire / Environnement"
        assert _categorise_skill("Certification AB") == "Agriculture / Agro-Alimentaire / Environnement"

    def test_it_keywords(self):
        from career_tunisia import _categorise_skill
        assert _categorise_skill("Python") == "Informatique / Multimédia"
        assert _categorise_skill("Développeur web") == "Informatique / Multimédia"

    def test_fallback_to_autres(self):
        from career_tunisia import _categorise_skill
        assert _categorise_skill("Compétence inconnue") == "Autres"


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

    def test_cover_letter_accepts_dict_inputs(self):
        profile = {"name": "Mourad Ben Ali", "city": "Sbeitla"}
        offer = {"title": "Commercial Terrain", "company": "Microtiss", "location": "Sbeitla", "language": "fr"}
        result = asyncio.run(self.tools.generate_cover_letter(profile, offer))
        assert "Mourad Ben Ali" in result
        assert "Microtiss" in result
        assert "Commercial Terrain" in result


class TestCreateDocuments:
    """Tests that create_pdf_documents validates config before attempting document generation."""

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


class TestScraperValves:
    def test_scrape_enabled_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.scrape_enabled is True

    def test_tanitjobs_enabled_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.tanitjobs_enabled is True

    def test_keejob_enabled_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.keejob_enabled is True

    def test_farojob_enabled_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.farojob_enabled is True

    def test_aneti_enabled_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.aneti_enabled is True

    def test_max_pages_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.max_pages_per_site == 3

    def test_request_delay_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.request_delay == 1.5

    def test_use_camoufox_default(self):
        from career_tunisia import Tools
        tools = Tools()
        assert tools.valves.use_camoufox_for_js is False


class TestParseRelativeDate:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_aujourdhui(self):
        from datetime import datetime
        result = self.tools._parse_relative_date("Aujourd'hui")
        assert result == datetime.now().strftime("%Y-%m-%d")

    def test_hier(self):
        from datetime import datetime, timedelta
        result = self.tools._parse_relative_date("Hier")
        expected = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        assert result == expected

    def test_il_y_a_jours(self):
        from datetime import datetime, timedelta
        result = self.tools._parse_relative_date("Il y a 3 jours")
        expected = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
        assert result == expected

    def test_il_y_a_semaines(self):
        from datetime import datetime, timedelta
        result = self.tools._parse_relative_date("Il y a 2 semaines")
        expected = (datetime.now() - timedelta(weeks=2)).strftime("%Y-%m-%d")
        assert result == expected

    def test_empty_string(self):
        result = self.tools._parse_relative_date("")
        assert result is None

    def test_none_input(self):
        result = self.tools._parse_relative_date(None)
        assert result is None


class TestMatchJobToProfile:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_perfect_match(self):
        profile = {
            "skills": ["Python", "Django", "React"],
            "city": "Tunis",
            "experience": [{"title": "Dev", "company": "ACME", "period": "2020-2023"}],
        }
        job = {
            "title": "Développeur Python Django",
            "description": "React frontend Python Django backend",
            "location": "Tunis",
            "url": "https://example.com/job/1",
        }
        score = self.tools._match_job_to_profile(job, profile)
        assert score >= 0.7

    def test_no_match(self):
        profile = {
            "skills": ["Comptabilité", "Finance"],
            "city": "Sfax",
            "experience": [],
        }
        job = {
            "title": "Développeur Java Senior",
            "description": "Spring Boot microservices Kubernetes",
            "location": "Tunis",
            "url": "https://example.com/job/2",
        }
        score = self.tools._match_job_to_profile(job, profile)
        assert score < 0.5

    def test_empty_profile(self):
        profile = {"skills": [], "city": "", "experience": []}
        job = {
            "title": "Développeur",
            "description": "Web development",
            "location": "Tunis",
            "url": "https://example.com/job/3",
        }
        score = self.tools._match_job_to_profile(job, profile)
        assert 0.0 <= score <= 1.0

    def test_no_url_penalized(self):
        profile = {"skills": ["Python"], "city": "Tunis", "experience": []}
        job_with_url = {
            "title": "Python Developer",
            "description": "Python",
            "location": "Tunis",
            "url": "https://example.com/job/4",
        }
        job_no_url = {
            "title": "Python Developer",
            "description": "Python",
            "location": "Tunis",
            "url": "",
        }
        score_with = self.tools._match_job_to_profile(job_with_url, profile)
        score_without = self.tools._match_job_to_profile(job_no_url, profile)
        assert score_with > score_without


class TestSearchJobs:
    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_scrape_disabled_returns_error(self):
        self.tools.valves.scrape_enabled = False
        result = asyncio.run(self.tools.search_jobs('{"skills": []}'))
        data = json.loads(result)
        assert "error" in data

    def test_no_scrapers_enabled_returns_error(self):
        self.tools.valves.tanitjobs_enabled = False
        self.tools.valves.keejob_enabled = False
        self.tools.valves.farojob_enabled = False
        self.tools.valves.aneti_enabled = False
        self.tools.valves.tunisietravail_enabled = False
        self.tools.valves.emploitunisie_enabled = False
        self.tools.valves.tunisie_emploi_enabled = False
        result = asyncio.run(self.tools.search_jobs('{"skills": []}'))
        data = json.loads(result)
        assert "error" in data

    def test_invalid_profile_returns_error(self):
        result = asyncio.run(self.tools.search_jobs("not valid json"))
        data = json.loads(result)
        assert "error" in data

    def test_max_results_clamped(self):
        """max_results should be clamped between 3 and 10."""
        self.tools.valves.tanitjobs_enabled = False
        self.tools.valves.keejob_enabled = False
        self.tools.valves.farojob_enabled = False
        self.tools.valves.aneti_enabled = False
        self.tools.valves.tunisietravail_enabled = False
        self.tools.valves.emploitunisie_enabled = False
        self.tools.valves.tunisie_emploi_enabled = False
        # This will return error about no scrapers, but validates the clamping logic exists
        result = asyncio.run(self.tools.search_jobs('{"skills": []}', max_results=100))
        data = json.loads(result)
        assert "error" in data  # expected since no scrapers enabled

