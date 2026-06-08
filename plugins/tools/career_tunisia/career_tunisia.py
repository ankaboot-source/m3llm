"""
title: Career Tunisia
author: M3LLM Team
description: Tunisia career assistant — builds user profiles from CV text, parses job offers, generates tailored CVs and cover letters as PDFs uploaded to Supabase Storage
requirements: requests, supabase, fpdf2
version: 1.0.0
"""

import json
import random
import string
from datetime import datetime, timezone
from typing import Optional
import os

import requests
from pydantic import BaseModel, Field

from fpdf import FPDF


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "CareerTunisia-OpenWebUI/1.0"})

    class Valves(BaseModel):
        supabase_url: str = Field(
            default="",
            description="Supabase project URL (e.g. https://xxx.supabase.co)",
        )
        supabase_service_role_key: str = Field(
            default="",
            description="Supabase service_role key for Storage admin operations",
        )
        bucket_name: str = Field(
            default="career",
            description="Supabase Storage bucket for career documents",
        )
        pdf_purge_days: int = Field(
            default=30,
            description="Number of days after which PDFs should be purged",
        )

    # ---- Helpers ----

    def _random_suffix(self, length: int = 5) -> str:
        return "".join(random.choices(string.ascii_letters + string.digits, k=length))

    def _sanitize_filename(self, text: str) -> str:
        # Keep alphanumeric, spaces, underscores, dashes; strip the rest
        return "".join(c for c in text if c.isalnum() or c in (" ", "_", "-")).strip()

    def _detect_language(self, text: str) -> str:
        """Detect if text contains Arabic script; default to FR."""
        for ch in text:
            if "\u0600" <= ch <= "\u06ff":
                return "ar"
        return "fr"

    # ---- Public methods ----

    async def build_user_profile(self, cv_text: str) -> str:
        """
        Parse a CV (plain text) into a structured user profile.
        The LLM is expected to call this with the raw CV text provided by the user.

        Returns JSON with: name, email, phone, city, education (list), experience (list),
        skills (list), languages (list), raw_cv (the original text for memory storage).
        """
        if not cv_text or not cv_text.strip():
            return json.dumps({"error": "Le texte du CV est vide. Veuillez fournir un CV valide."})
        
        # Store raw CV — the LLM will extract structured fields
        profile = {
            "name": "",
            "email": "",
            "phone": "",
            "city": "",
            "education": [],
            "experience": [],
            "skills": [],
            "languages": [],
            "raw_cv": cv_text.strip(),
        }
        return json.dumps(profile, indent=2, ensure_ascii=False)

    async def parse_job_offer(self, offer_text: str) -> str:
        """
        Parse a job offer (plain text) into a structured dict.
        The LLM is expected to call this with the offer text copy-pasted by the user.

        Returns JSON with: title, company, location, required_skills (list),
        required_experience, contract_type, description, language (detected).
        """
        if not offer_text or not offer_text.strip():
            return json.dumps({"error": "Le texte de l'offre est vide. Veuillez copier-coller l'offre d'emploi."})

        lang = self._detect_language(offer_text)
        offer = {
            "title": "",
            "company": "",
            "location": "",
            "required_skills": [],
            "required_experience": "",
            "contract_type": "",
            "description": offer_text.strip(),
            "language": lang,
        }
        return json.dumps(offer, indent=2, ensure_ascii=False)

    async def generate_cv(self, user_profile: str, job_offer: str) -> str:
        """
        Generate a tailored CV in Markdown based on user profile and job offer.

        Both params are JSON strings from build_user_profile and parse_job_offer.
        Returns a Markdown string (the LLM will format and display it).
        """
        try:
            profile = json.loads(user_profile)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile JSON"})

        try:
            offer = json.loads(job_offer)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer JSON"})

        name = profile.get("name", "Candidat")
        title = offer.get("title", "")
        company = offer.get("company", "")
        location = offer.get("location", "")
        skills = profile.get("skills", [])
        required_skills = offer.get("required_skills", [])
        experience = profile.get("experience", [])
        education = profile.get("education", [])
        languages = profile.get("languages", [])
        email = profile.get("email", "")
        phone = profile.get("phone", "")
        city = profile.get("city", "")
        lang = offer.get("language", "fr")

        # Build Markdown CV
        lines = []
        # Header
        lines.append(f"# {name}")
        if city:
            lines.append(f"📍 {city}")
        if email:
            lines.append(f"📧 {email}")
        if phone:
            lines.append(f"📞 {phone}")
        lines.append("")

        # Objective
        if title and company:
            lines.append(f"## {'Objectif' if lang == 'fr' else 'الهدف'}")
            if lang == "fr":
                lines.append(f"Professionnel(le) motivé(e) pour le poste de **{title}** chez **{company}** {('à ' + location) if location else ''}.")
            else:
                lines.append(f"محترف متحمس لشغل منصب **{title}** في **{company}** {('في ' + location) if location else ''}.")
            lines.append("")

        # Skills (intersection with required)
        if skills:
            lines.append(f"## {'Compétences' if lang == 'fr' else 'المهارات'}")
            matched = [s for s in skills if any(r.lower() in s.lower() or s.lower() in r.lower() for r in required_skills)]
            remaining = [s for s in skills if s not in matched]
            for s in matched:
                lines.append(f"- ✅ **{s}**")
            for s in remaining:
                lines.append(f"- {s}")
            lines.append("")

        # Experience
        if experience:
            lines.append(f"## {'Expérience Professionnelle' if lang == 'fr' else 'الخبرة المهنية'}")
            for exp in experience:
                if isinstance(exp, dict):
                    period = exp.get("period", "")
                    title_e = exp.get("title", "")
                    company_e = exp.get("company", "")
                    desc = exp.get("description", "")
                    header = f"**{title_e}**"
                    if company_e:
                        header += f" — *{company_e}*"
                    if period:
                        header += f" ({period})"
                    lines.append(f"### {header}")
                    if desc:
                        lines.append(desc)
                    lines.append("")
                else:
                    lines.append(f"- {exp}")
                    lines.append("")

        # Education
        if education:
            lines.append(f"## {'Formation' if lang == 'fr' else 'التعليم'}")
            for edu in education:
                if isinstance(edu, dict):
                    period_e = edu.get("period", "")
                    degree = edu.get("degree", "")
                    school = edu.get("school", "")
                    header = f"**{degree}**"
                    if school:
                        header += f" — *{school}*"
                    if period_e:
                        header += f" ({period_e})"
                    lines.append(f"- {header}")
                else:
                    lines.append(f"- {edu}")
            lines.append("")

        # Languages
        if languages:
            lines.append(f"## {'Langues' if lang == 'fr' else 'اللغات'}")
            for l in languages:
                lines.append(f"- {l}")
            lines.append("")

        return "\n".join(lines)

    async def generate_cover_letter(self, user_profile: str, job_offer: str) -> str:
        """
        Generate a cover letter in Markdown. Language matches the offer (FR or AR).
        """
        try:
            profile = json.loads(user_profile)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile JSON"})

        try:
            offer = json.loads(job_offer)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer JSON"})

        name = profile.get("name", "Candidat")
        title = offer.get("title", "")
        company = offer.get("company", "")
        location = offer.get("location", "")
        city = profile.get("city", "")
        email = profile.get("email", "")
        phone = profile.get("phone", "")
        lang = offer.get("language", "fr")
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")

        lines = []
        
        if lang == "ar":
            # Arabic cover letter (RTL structure)
            if name:
                lines.append(f"## {name}")
            if city:
                lines.append(f"📍 {city}")
            if email:
                lines.append(f"📧 {email}")
            if phone:
                lines.append(f"📞 {phone}")
            lines.append("")
            lines.append(f"التاريخ: {date_str}")
            lines.append("")
            lines.append(f"إلى السيد/ة مدير/ة الموارد البشرية")
            if company:
                lines.append(f"شركة {company}")
            if location:
                lines.append(location)
            lines.append("")
            lines.append(f"**الموضوع: طلب توظيف — {title if title else 'فرصة عمل'}**")
            lines.append("")
            lines.append("السيد/تي المحترم/ة،")
            lines.append("")
            lines.append(f"يشرفني التقدم لشغل منصب **{title}** في شركتكم الموقرة.")
            lines.append("")
            lines.append("أمتلك خبرة قوية ومهارات تتماشى مع متطلبات هذا المنصب، وأنا متأكد أن بإمكاني المساهمة الفاعلة في نجاح فريقكم.")
            lines.append("")
            lines.append("أرفقت سيرتي الذاتية للاطلاع على تفاصيل مسيرتي المهنية، وأنا على أتم الاستعداد لإجراء مقابلة في الوقت الذي يناسبكم.")
            lines.append("")
            lines.append("تفضلوا بقبول فائق الاحترام والتقدير.")
            lines.append("")
            lines.append(f"**{name}**")
        else:
            # French cover letter
            if name:
                lines.append(f"**{name}**")
            if city:
                lines.append(city)
            if email:
                lines.append(email)
            if phone:
                lines.append(phone)
            lines.append("")
            lines.append(f"Le {date_str}")
            lines.append("")
            lines.append(f"À l'attention du responsable recrutement")
            if company:
                lines.append(f"**{company}**")
            if location:
                lines.append(location)
            lines.append("")
            lines.append(f"**Objet : Candidature au poste de {title if title else '[titre du poste]'}**")
            lines.append("")
            lines.append("Madame, Monsieur,")
            lines.append("")
            lines.append(f"C'est avec un grand intérêt que je vous soumets ma candidature pour le poste de **{title}** au sein de votre entreprise.")
            lines.append("")
            lines.append("Mon parcours professionnel et mes compétences sont en adéquation avec les exigences de ce poste, et je suis convaincu(e) de pouvoir apporter une contribution significative à votre équipe.")
            lines.append("")
            lines.append("Je me tiens à votre disposition pour un entretien afin de vous exposer plus en détail mes motivations.")
            lines.append("")
            lines.append("Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.")
            lines.append("")
            lines.append(f"**{name}**")

        return "\n".join(lines)

    async def create_pdf_documents(self, user_profile: str, job_offer: str) -> str:
        """
        Generate CV + cover letter PDFs, upload to Supabase Storage, return public URLs.

        Requires supabase_url and supabase_service_role_key in valves.
        """
        try:
            profile = json.loads(user_profile)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile JSON"})

        try:
            offer = json.loads(job_offer)
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer JSON"})

        supabase_url = self.valves.supabase_url or os.environ.get("SUPABASE_URL") or os.environ.get("SH_SUPABASE_PROJECT_URL", "")
        supabase_key = self.valves.supabase_service_role_key or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SH_SUPABASE_SERVICE_ROLE_KEY", "")
        bucket = self.valves.bucket_name

        if not supabase_url or not supabase_key:
            return json.dumps({
                "error": "Configuration Supabase manquante. Configurez supabase_url et supabase_service_role_key dans les valves du plugin, ou définissez SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY en variables d'environnement."
            })

        name = profile.get("name", "Candidat")
        lang = offer.get("language", "fr")
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        offer_title = self._sanitize_filename(offer.get("title", "Offre"))
        suffix = self._random_suffix()

        # Generate CV as Markdown then convert to PDF
        try:
            cv_markdown = await self.generate_cv(user_profile, job_offer)
            cv_pdf_bytes = self._markdown_to_pdf(cv_markdown, title=f"CV - {name}")
        except Exception as e:
            return json.dumps({"error": f"Erreur lors de la génération du CV PDF: {str(e)}"})

        # Generate cover letter as Markdown then convert to PDF
        try:
            cl_markdown = await self.generate_cover_letter(user_profile, job_offer)
            cl_pdf_bytes = self._markdown_to_pdf(cl_markdown, title=f"Lettre de motivation - {name}")
        except Exception as e:
            return json.dumps({"error": f"Erreur lors de la génération de la lettre de motivation PDF: {str(e)}"})

        # Upload to Supabase Storage
        try:
            # Use requests to interact with Supabase Storage API directly
            storage_url = f"{supabase_url}/storage/v1/object/{bucket}"
            sanitized_name = self._sanitize_filename(name).replace(" ", "_")
            
            cv_filename = f"CV_{sanitized_name}_{date_str}_{offer_title}-{suffix}.pdf"
            cl_filename = f"LM_{sanitized_name}_{date_str}_{offer_title}-{suffix}.pdf"

            headers = {
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/pdf",
            }

            # Upload CV
            cv_upload = self.session.post(
                f"{storage_url}/{cv_filename}",
                headers=headers,
                data=cv_pdf_bytes,
                timeout=30,
            )
            if cv_upload.status_code not in (200, 201):
                return json.dumps({
                    "error": f"Erreur lors du téléchargement du CV PDF: {cv_upload.status_code} — {cv_upload.text[:500]}"
                })

            # Upload cover letter
            cl_upload = self.session.post(
                f"{storage_url}/{cl_filename}",
                headers=headers,
                data=cl_pdf_bytes,
                timeout=30,
            )
            if cl_upload.status_code not in (200, 201):
                return json.dumps({
                    "error": f"Erreur lors du téléchargement de la lettre de motivation PDF: {cl_upload.status_code} — {cl_upload.text[:500]}"
                })

            cv_url = f"{storage_url}/{cv_filename}"
            cl_url = f"{storage_url}/{cl_filename}"

            result = {
                "cv_url": cv_url,
                "cover_letter_url": cl_url,
                "cv_filename": cv_filename,
                "cl_filename": cl_filename,
                "name": name,
                "offer_title": offer.get("title", ""),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            return json.dumps(result, indent=2, ensure_ascii=False)

        except Exception as e:
            return json.dumps({"error": f"Erreur lors du téléchargement vers Supabase: {str(e)}"})

    def _strip_emojis(self, text: str) -> str:
        """Remove common emojis from text for PDF rendering."""
        emojis = {"📍", "📧", "📞", "✅", "💼", "📅", "🎯", "🏢", "📄", "✉️", "📨", "📌"}
        for e in emojis:
            text = text.replace(e, "")
        return text.strip()

    def _markdown_to_pdf(self, markdown_text: str, title: str = "Document") -> bytes:
        """Render Markdown text as professionally styled PDF using m3llm brand colors.

        Uses a state machine parser that handles:
        - CV mode (# Name header, contact lines, section/subsection/bullet structure)
        - Cover letter mode (**Name** header, date, recipient, subject, body, signature)
        - Arabic text via DejaVu Sans Unicode support

        Returns PDF bytes.
        """
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Register all 4 DejaVu Sans variants from bundled fonts folder
        _font_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
        pdf.add_font("DejaVu", "", os.path.join(_font_dir, "DejaVuSans.ttf"))           # regular
        pdf.add_font("DejaVu", "B", os.path.join(_font_dir, "DejaVuSans-Bold.ttf"))     # bold
        pdf.add_font("DejaVu", "I", os.path.join(_font_dir, "DejaVuSans-Oblique.ttf"))  # oblique → I
        pdf.add_font("DejaVu", "BI", os.path.join(_font_dir, "DejaVuSans-BoldOblique.ttf"))  # bold+oblique → BI

        # m3llm brand palette
        DARK = (61, 43, 32)
        ACCENT = (114, 6, 3)
        MUTED = (138, 122, 106)
        BORDER = (212, 196, 180)

        margin = 15
        content_w = pdf.w - 2 * margin

        lines = markdown_text.split("\n")
        i = 0

        # Auto-detect document type from first content line
        first_line = ""
        for line in lines:
            s = line.strip()
            if s:
                first_line = s
                break
        is_cv = first_line.startswith("# ") and not first_line.startswith("## ")
        is_letter = first_line.startswith("**")

        # Helper: parse inline **bold** and *italic* segments from a string
        def _parse_inline(text):
            """Return list of (style, segment) tuples. Style is 'bold', 'italic', or 'plain'."""
            segments = []
            j = 0
            n = len(text)
            while j < n:
                # Bold: **...**
                if text[j:j+2] == "**":
                    end = text.find("**", j + 2)
                    if end == -1:
                        segments.append(("plain", text[j:]))
                        break
                    segments.append(("bold", text[j + 2:end]))
                    j = end + 2
                # Italic: *...* (single star, not **)
                elif text[j] == "*" and (j == 0 or text[j - 1] != "*") and j + 1 < n and text[j + 1] != "*":
                    end = text.find("*", j + 1)
                    if end == -1 or (end + 1 < n and text[end + 1] == "*"):
                        # orphan star or part of ** — treat as plain
                        segments.append(("plain", text[j]))
                        j += 1
                    else:
                        segments.append(("italic", text[j + 1:end]))
                        j = end + 1
                else:
                    # Plain text run up to next marker
                    start = j
                    while j < n:
                        if text[j:j+2] == "**":
                            break
                        if text[j] == "*" and (j == 0 or text[j - 1] != "*") and j + 1 < n and text[j + 1] != "*":
                            break
                        j += 1
                    segments.append(("plain", text[start:j]))
            return segments

        # Helper: render parsed segments on the current line
        def _render_segments(segs, base_size=10, base_color=DARK, italic_size=None, muted_color=None):
            """Render a list of (style, text) segments horizontally, wrapping if needed."""
            x0 = pdf.get_x()
            for stype, stext in segs:
                if not stext:
                    continue
                if stype == "bold":
                    pdf.set_font("DejaVu", "B", base_size)
                    pdf.set_text_color(*DARK)
                elif stype == "italic":
                    sz = italic_size or base_size
                    pdf.set_font("DejaVu", "I", sz)
                    pdf.set_text_color(*(muted_color or DARK))
                else:
                    pdf.set_font("DejaVu", "", base_size)
                    pdf.set_text_color(*(muted_color or base_color))
                seg_w = pdf.get_string_width(stext)
                avail = pdf.w - margin - pdf.get_x()
                if seg_w > avail and pdf.get_x() > x0:
                    pdf.ln()
                    pdf.set_x(margin)
                pdf.cell(seg_w, 6, stext)
            pdf.ln()

        while i < len(lines):
            line = lines[i].rstrip()
            stripped = line.strip()

            if not stripped:
                pdf.ln(4)
                i += 1
                continue

            # ---- CV HEADER: # Name ----
            if is_cv and stripped.startswith("# ") and not stripped.startswith("## "):
                name = stripped[2:].strip()
                pdf.set_font("DejaVu", "B", 22)
                pdf.set_text_color(*ACCENT)
                pdf.cell(content_w, 12, name, align="C")
                pdf.ln(12)

                # Collect contact lines until first empty line or ##
                i += 1
                contact_parts = []
                while i < len(lines):
                    cl = lines[i].rstrip()
                    cs = cl.strip()
                    if not cs or cs.startswith("## "):
                        break
                    clean = self._strip_emojis(cs)
                    if clean:
                        contact_parts.append(clean)
                    i += 1

                if contact_parts:
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*MUTED)
                    pdf.cell(content_w, 8, " | ".join(contact_parts), align="C")
                    pdf.ln(10)

                # Accent bar
                pdf.set_draw_color(*ACCENT)
                pdf.set_line_width(2)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(8)
                continue

            # ---- COVER LETTER HEADER: **Name** ----
            if is_letter and stripped.startswith("**") and stripped.endswith("**") and i < 3:
                name_text = stripped.strip("*").strip()
                pdf.set_font("DejaVu", "B", 16)
                pdf.set_text_color(*DARK)
                pdf.cell(content_w, 10, name_text)
                pdf.ln(10)

                # Collect contact lines (non-empty until blank line)
                i += 1
                while i < len(lines):
                    cl = lines[i].rstrip()
                    cs = cl.strip()
                    if not cs:
                        i += 1
                        break
                    clean = self._strip_emojis(cs)
                    if clean:
                        pdf.set_font("DejaVu", "", 9.5)
                        pdf.set_text_color(*MUTED)
                        pdf.cell(content_w, 6, clean)
                        pdf.ln(6)
                    i += 1

                # Accent bar
                pdf.set_draw_color(*ACCENT)
                pdf.set_line_width(2)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(8)
                continue

            # ---- SECTIONS: ## Title ----
            if stripped.startswith("## ") and not stripped.startswith("### "):
                # Page break check
                if pdf.get_y() > pdf.h - 50:
                    pdf.add_page()

                text = stripped[3:].strip()
                pdf.set_font("DejaVu", "B", 11)
                pdf.set_text_color(*ACCENT)
                pdf.cell(content_w, 7, text.upper())
                pdf.ln(7)

                # Section border line
                pdf.set_draw_color(*BORDER)
                pdf.set_line_width(1.5)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(6)
                i += 1
                continue

            # ---- SUBSECTIONS: ### **Title** — *Company* (Period) ----
            if stripped.startswith("### "):
                text = stripped[4:].strip()
                pdf.set_x(margin)
                _render_segments(_parse_inline(text), base_size=10.5, italic_size=10)
                pdf.ln(4)
                i += 1

                # Read description lines that follow (until next marker or blank)
                while i < len(lines):
                    nl = lines[i].rstrip()
                    ns = nl.strip()
                    if not ns:
                        i += 1
                        break
                    if ns.startswith("- ") or ns.startswith("- "):
                        break
                    if ns.startswith("##") or ns.startswith("###"):
                        break
                    pdf.set_x(margin + 8)
                    pdf.set_font("DejaVu", "", 9.5)
                    pdf.set_text_color(*MUTED)
                    clean_ns = ns.replace("**", "")
                    pdf.multi_cell(content_w - 8, 5, clean_ns)
                    pdf.ln(4)
                    i += 1
                continue

            # ---- BULLET LIST: - text ----
            if stripped.startswith("- ") or stripped.startswith("- "):
                bullet_text = stripped[2:].strip()

                # ✅ **skill** → bold skill in accent color
                if bullet_text.startswith("✅ ") or bullet_text.startswith("✅"):
                    skill_text = bullet_text.replace("✅", "").strip()
                    if skill_text.startswith("**") and skill_text.endswith("**"):
                        skill_text = skill_text[2:-2].strip()
                    pdf.set_x(margin + 8)
                    pdf.set_font("DejaVu", "B", 10)
                    pdf.set_text_color(*ACCENT)
                    pdf.cell(pdf.get_string_width(f"• {skill_text}") + 4, 6, f"• {skill_text}")
                    pdf.ln(8)
                    i += 1
                    continue

                # **degree** — *school* (period): inline formatted
                if "**" in bullet_text:
                    # Check if there's a * outside ** (italic marker, not bold)
                    no_bb = bullet_text.replace("**", "")
                    has_italic = "*" in no_bb
                    if has_italic:
                        pdf.set_x(margin + 8)
                        pdf.set_font("DejaVu", "", 10)
                        pdf.set_text_color(*DARK)
                        # Bullet character
                        pdf.cell(5, 6, "• ")
                        _render_segments(_parse_inline(bullet_text), base_size=10, italic_size=9.5)
                        pdf.ln(4)
                        i += 1
                        continue

                # Regular bullet
                pdf.set_x(margin + 8)
                pdf.set_font("DejaVu", "", 10)
                pdf.set_text_color(*DARK)
                clean_bullet = bullet_text.replace("**", "")
                pdf.multi_cell(content_w - 8, 6, f"• {clean_bullet}")
                pdf.ln(2)
                i += 1
                continue

            # ---- COVER LETTER SPECIFIC HANDLING ----
            if is_letter:
                # **Objet : ...** → subject line
                if stripped.startswith("**") and stripped.endswith("**"):
                    obj_text = stripped[2:-2].strip()
                    pdf.set_font("DejaVu", "B", 11)
                    pdf.set_text_color(*ACCENT)
                    pdf.multi_cell(content_w, 7, obj_text)
                    pdf.ln(6)
                    i += 1
                    continue

                # Madame, Monsieur → bold salutation
                lower = stripped.strip(",").lower()
                if lower in ("madame, monsieur", "madame, monsieur", "madame, monsieur,"):
                    pdf.set_font("DejaVu", "B", 11)
                    pdf.set_text_color(*DARK)
                    pdf.cell(content_w, 7, stripped)
                    pdf.ln(8)
                    i += 1
                    continue

                # Date line: "Le XX/XX/XXXX" → right aligned
                if stripped.startswith("Le ") and "/" in stripped:
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*MUTED)
                    pdf.cell(content_w, 7, stripped, align="R")
                    pdf.ln(8)
                    i += 1
                    continue

                # Recipient block
                if stripped.startswith("À l'attention") or "à l'attention" in stripped.lower():
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*DARK)
                    # Handle bold inline in recipient line
                    segs = _parse_inline(stripped)
                    if any(s[0] != "plain" for s in segs):
                        _render_segments(segs, base_size=10)
                    else:
                        pdf.cell(content_w, 6, stripped)
                    pdf.ln(6)
                    i += 1
                    continue

                # Closing: "Je vous prie..."
                je_vous_prie = stripped.lower().startswith("je vous prie")
                if je_vous_prie:
                    pdf.set_font("DejaVu", "I", 10.5)
                    pdf.set_text_color(*DARK)
                    pdf.multi_cell(content_w, 6, stripped)
                    pdf.ln(6)
                    i += 1
                    continue

            # ---- PARAGRAPH / BODY TEXT ----
            pdf.set_font("DejaVu", "", 10.5)
            pdf.set_text_color(*DARK)
            clean_text = stripped.replace("**", "")
            pdf.multi_cell(content_w, 6, clean_text)
            pdf.ln(4)
            i += 1

        # Footer
        pdf.set_y(-15)
        pdf.set_font("DejaVu", "I", 7)
        pdf.set_text_color(170, 170, 170)
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        pdf.cell(content_w, 5, f"Généré par m3llm.cafe — {date_str}", align="C")

        result = pdf.output()
        return bytes(result) if isinstance(result, bytearray) else result
