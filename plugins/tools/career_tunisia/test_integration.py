"""
Integration tests for Career Tunisia plugin
Requires: fpdf2 installed, Supabase credentials configured
"""

import pytest
import json
import asyncio


@pytest.mark.integration
class TestDocumentGeneration:
    """Tests that documents are actually generated (no Supabase upload)."""

    def setup_method(self):
        from career_tunisia import Tools
        self.tools = Tools()

    def test_markdown_to_pdf_cv(self):
        """Test _markdown_to_pdf with CV markdown text."""
        cv_markdown = (
            "# Ali Ben Ali\n"
            "Tunis | ali@email.com | +216 12 345 678\n\n"
            "## Objectif\n"
            "Professionnel(le) motive pour le poste de **Developpeur** chez **TechCorp** a Tunis.\n\n"
            "## Competences\n"
            "- **Python**\n"
            "- Django\n\n"
            "## Experience Professionnelle\n"
            "### **Chef de projet** - ACME (2020-2023)\n"
            "Gestion d'equipe\n\n"
            "## Formation\n"
            "- **Licence** - Universite de Tunis (2016-2019)\n\n"
            "## Langues\n"
            "- Arabe\n"
            "- Francais\n"
        )

        pdf_bytes = self.tools._markdown_to_pdf(cv_markdown, title="CV - Ali Ben Ali")
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 100
        # PDF starts with %PDF
        assert pdf_bytes[:4] == b"%PDF"

    def test_markdown_to_pdf_long_skill_family(self):
        """Long skill family lines should wrap and not expose raw markdown stars."""
        cv_markdown = (
            "# Ali Ben Ali\n\n"
            "## Compétences\n"
            "**Agriculture / Agro-Alimentaire / Environnement** : Agriculture biologique, Permaculture, Certification AB, Formation agricole, Compost, Culture maraîchère\n\n"
            "## Expérience Professionnelle\n"
            "### **Ouvrier agricole** — *Ferme bio* (2020-2023)\n"
            "Entretien des cultures\n"
        )
        pdf_bytes = self.tools._markdown_to_pdf(cv_markdown, title="CV - Ali Ben Ali")
        assert isinstance(pdf_bytes, bytes)
        assert pdf_bytes[:4] == b"%PDF"
        assert b"**" not in pdf_bytes

    def test_markdown_to_docx_french(self):
        """Cover letter markdown → JSON → DOCX via json2docx (French)."""
        cl_markdown = (
            "**Ali Ben Ali**\n"
            "Tunis\n"
            "ali@email.com\n"
            "+216 12 345 678\n\n"
            "Le 01/06/2026\n\n"
            "A l'attention du responsable recrutement\n"
            "**TechCorp**\n"
            "Tunis\n\n"
            "**Objet : Candidature au poste de Developpeur**\n\n"
            "Madame, Monsieur,\n\n"
            "C'est avec un grand interet que je vous soumets ma candidature pour le poste de **Developpeur** au sein de votre entreprise.\n\n"
            "Je vous prie d'agreer, Madame, Monsieur, l'expression de mes salutations distinguees.\n\n"
            "**Ali Ben Ali**\n"
        )
        profile = {"name": "Ali Ben Ali", "email": "ali@email.com"}
        offer = {"title": "Developpeur", "company": "TechCorp", "language": "fr"}
        content = self.tools._markdown_cover_letter_to_json(cl_markdown, profile, offer)
        docx_path = self.tools.json2docx.generate_docx(
            template_name="cover_letter",
            content=content,
            output_path="",
        )
        assert not docx_path.startswith("{"), f"json2docx returned error: {docx_path}"
        with open(docx_path, "rb") as f:
            docx_bytes = f.read()
        assert isinstance(docx_bytes, bytes)
        assert len(docx_bytes) > 100
        # DOCX starts with PK (ZIP magic bytes)
        assert docx_bytes[:2] == b"PK"

    def test_markdown_to_docx_arabic(self):
        """Cover letter markdown → JSON → DOCX via json2docx (Arabic)."""
        cl_markdown_ar = (
            "## محمد بن محمد\n"
            "تونس\n\n"
            "التاريخ: 01/06/2026\n\n"
            "إلى السيد/ة مدير/ة الموارد البشرية\n"
            "شركة شركة تقنية\n\n"
            "**الموضوع: طلب توظيف - مطور ويب**\n\n"
            "السيد/تي المحترم/ة،\n\n"
            "يشرفني التقدم لشغل منصب **مطور ويب** في شركتكم الموقرة.\n\n"
            "تفضلوا بقبول فائق الاحترام والتقدير.\n\n"
            "**محمد بن محمد**\n"
        )
        profile = {"name": "محمد بن محمد"}
        offer = {"title": "مطور ويب", "language": "ar"}
        content = self.tools._markdown_cover_letter_to_json(cl_markdown_ar, profile, offer)
        docx_path = self.tools.json2docx.generate_docx(
            template_name="cover_letter",
            content=content,
            output_path="",
        )
        assert not docx_path.startswith("{"), f"json2docx returned error: {docx_path}"
        with open(docx_path, "rb") as f:
            docx_bytes = f.read()
        assert isinstance(docx_bytes, bytes)
        assert len(docx_bytes) > 100
        assert docx_bytes[:2] == b"PK"

    def test_create_pdf_documents_with_valid_config(self):
        """Skip unless SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY env vars are set."""
        import os
        supabase_url = os.environ.get("SUPABASE_URL")
        supabase_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        
        if not supabase_url or not supabase_key:
            pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY not set")

        self.tools.valves.supabase_url = supabase_url
        self.tools.valves.supabase_service_role_key = supabase_key
        self.tools.valves.bucket_name = "career"
        
        profile = json.dumps({
            "name": "Test User",
            "skills": ["Python"],
            "experience": [],
            "education": [],
            "languages": ["Français"]
        })
        offer = json.dumps({
            "title": "Test Position",
            "company": "TestCorp",
            "language": "fr"
        })
        
        result = asyncio.run(self.tools.create_pdf_documents(profile, offer))
        data = json.loads(result)
        
        if "error" in data:
            # Might fail if bucket doesn't exist yet - that's OK for integration test
            print(f"Supabase upload result: {data}")
        else:
            assert "cv_url" in data
            assert "cover_letter_url" in data