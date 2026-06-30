# CV Generation Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix CV PDF generation issues: empty second page, overflowing skills line with raw markdown asterisks, and inaccurate "Autres" skill categorization, by introducing a comprehensive sector-based skill taxonomy.

**Architecture:** Replace the small `_FAMILY_KEYWORDS` dictionary inside `generate_cv` with a large module-level `_SECTOR_KEYWORDS` mapping that mirrors the provided job-sector taxonomy (Agriculture, BTP, Santé, IT, etc.). Update Markdown generation so skill family lines render skills as plain comma-separated text (no inline `**`) and the PDF renderer wraps long family lines across multiple lines instead of a single overflowing cell.

**Tech Stack:** Python 3.9+, `fpdf2`, `pytest`, existing `career_tunisia.py` plugin.

---

## Background

Current behavior in `plugins/tools/career_tunisia/career_tunisia.py`:

- `_FAMILY_KEYWORDS` (lines 19515-19520) only has 4 families: `Tech`, `Data`, `IA`, `Outils`. Everything else falls into `Autres`.
- `generate_cv` (line 19542-19557) writes family lines as `**{family}** : **skill1**, **skill2**, ...`. This inline bold confuses the PDF parser and produces long single-line output.
- `_markdown_to_pdf` (line 20215-20221) renders skill family lines with `_render_segments(_parse_inline(stripped), base_size=9.5)`. `_render_segments` only wraps per segment, not within a long comma list, and because the line itself contains `**skill**` markers, the raw `**` may show when the segment parser mishandles the trailing list.
- The empty second page is caused by the footer being forced to `pdf.set_y(-15)` after the last body element. If the remaining vertical space is very small, fpdf may add a page break before placing the footer, leaving a blank page.

---

## Task 1: Build the sector-based skill taxonomy

**Files:**
- Modify: `plugins/tools/career_tunisia/career_tunisia.py:19514-19528`

Move `_FAMILY_KEYWORDS` and `_categorise` to module level and expand categories to cover all sectors from the provided taxonomy. Example mapping (French keywords, case-insensitive substring match):

- **Administration / Secrétariat**: administrateur, agent de l'administration, archiviste, assistant, assistante, assistante de direction, secrétaire, standardiste, employé de bureau, documentariste, fonctionnaire, haut fonctionnaire
- **Aéronautique / Aviation / Voyages**: agent de voyages, hôtesse de l'air, steward, aviation, pilote, mécanicien avion
- **Agent Polyvalent / Ouvrier Spécialisé**: chauffeur, chef de chantier, commis de cuisine, coursier, déménageur, électricien, femme de chambre, femme de ménage, forgeron, gardien, agent de sécurité, jardinier, maçon, magasinier, mécanicien, menuisier, monteur, ouvrier agricole, ouvrier spécialisé, peintre, plâtrier, plombier, pisciniste, serveur, solier, soudeur, tapissier, travail de la pierre, veilleur de nuit
- **Agriculture / Agro-Alimentaire / Environnement**: agriculture, agroalimentaire, agronome, environnement, jardinier, ouvrier agricole, permaculture, biologique, agriculture biologique, certification ab, compost, conducteur d'engins agricoles, ingénieur agroalimentaire, ingénieur agronome, ingénieur environnement, responsable laboratoires agroalimentaire, responsable sécurité alimentaire, technicien agronome, technicien en environnement
- **Architecture / Immobilier**: agent immobilier, architecte, architecte d'intérieur, dessinateur dao pao, expert immobilier, notaire, paysagiste, promoteur immobilier, urbaniste
- **Artisanat / Métiers De L'Art**: artisan du cuir, forgeron, peintre en décor, restaurateur d'art, technicien du bois, technicien du verre, céramique, métal, travail de la pierre, designer graphique, designer produit
- **Automobile / Moteurs / Engins Mécaniques**: automobile, contrôleur technique, designer automobile, électricien automobile, expert automobile, ingénieur automobile, ingénieur mécanique, ingénieur nautique, mécanicien, mécanicien-réparateur, peintre en carrosserie, pilote d'installations, régleur de machines
- **Banque / Assurances / Finance Marché**: agent de guichets, analyste financier, caissier, conseiller en assurance, conseiller en fusion, conseiller en patrimoine, courtier, développeur de produits, directeur d'agence, gestionnaire de patrimoine, inspecteur, opérateur back, risk-manager, souscripteur
- **Bâtiment Travaux Public Btp**: chef de chantier, chef de projet btp, conducteur d'engins, conducteur de travaux, géomètre, topographe, ingénieur du btp, ingénieur en génie civil, maçon, menuisier, monteur structures, paysagiste, peintre en bâtiment, plâtrier, plombier, solier, technicien du btp
- **Call Center / Télévente**: chef de plateau, superviseur, télé-acteur, télé-conseiller, télé-marketing, télé-opérateur, télé-vendeur
- **Chimie / Biologie / Physique**: analyste sensoriel, aromaticien, bio-informaticien, biologiste, biostatisticien, botaniste, conducteur d'appareils, formulateur, hydraulicien, hydrobiologiste, hydrogéologue, ingénieur chimiste, ingénieur de fabrication
- **Commercial / Vente / Distribution**: administrateur des ventes, agent de recouvrement, assistant commercial, assistant vente export, caissier, chargé de clientèle, chargé de grands comptes, chargé de mission, chargé de prospection, chef de caisse, chef de département, chef de produit, chef de rayon, chef des ventes, commercial, conseiller vendeur, développeur d'enseigne, directeur commercial, directeur de branches, directeur de magasins, directeur de réseau, directeur des opérations, employé libre-service, hôtesse commercial, merchandiser, représentant, responsable merchandising, responsable prospection, responsable secteur, technico-commercial, télé-vendeur, vendeur
- **Comptabilité / Gestion Finance / Audit**: agent de recouvrement, aide comptable, analyste financier, assistant comptable, auditeur, chargé de comptabilité, commissaire aux comptes, comptable, contrôleur de gestion, directeur administratif et financier, directeur financier, expert comptable, responsable reporting, responsable trésorerie, secrétaire comptable, spécialiste consolidation
- **Consultant / Étude / Conseil**: analyste, chargé d'affaires, chargé de mission, chargé d'études, chef de projet, chef d'équipe, conseiller en rh, conseiller en recrutement, consultant, dessinateur dao pao, directeur d'agence, enquêteur, ingénieur mathématique, modérateur, responsable de terrain, superviseur terrain
- **Cosmétique / Parfumerie / Luxe**: coiffeur, esthéticienne, ingénieur cosmétique, joaillier, bijoutier, maquilleur, vendeur produits de luxe, visagiste
- **Culture / Audiovisuel**: accessoiriste, animateur radio, assistante de production, assistant réalisateur, bibliothécaire, cadreur, comédien, costumier, directeur artistique, directeur de production, ingénieur lumière, ingénieur son, moniteur, producteur, réalisateur, scénariste, technicien en lumière, technicien son
- **Direction / Management / Stratégie**: directeur, gérant, manager général, secrétaire général, haut fonctionnaire
- **Droit / Fiscalité / Juridique**: avocat, assistant avocat, fiscaliste, juriste, responsable contentieux, responsable juridique, secrétaire juridique
- **Électronique / Électricité / Énergie**: électricien, électronicien, ingénieur électrique, ingénieur électromécanique, ingénieur électronique, ingénieur énergétique, technicien en électricité, technicien en électromécanique, technicien en électronique
- **Enseignement / Formation**: animateur éducateur, archiviste, bibliothécaire, documentariste, formateur, instituteur, maître de conférences, moniteur, préparateur de laboratoire, professeur, surveillant
- **Export / Transit**: agent de dédouanement, agent transitaire, assistant export, assistant vente export, commercial export, déclarant en douane, directeur export, responsable importation, responsable prospection export
- **Gardiennage / Sécurité**: gardien, agent de sécurité, responsable sécurité, technicien en vidéo surveillance
- **Informatique / Multimédia**: administrateur de base de données, analyste-programmeur, architecte de réseaux, chef de projet informatique, concepteur, consultant sécurité, dessinateur dao pao, développeur, directeur informatique, dsi, flash designer, hotliner, illustrateur, infographiste, ingénieur cfao, ingénieur en informatique industrielle, ingénieur en intelligence artificielle, ingénieur html, ingénieur informatique, opérateur de production salle blanche, rédacteur web, responsable base de données, responsable informatique, responsable système d'information, surfeur web, technicien d'assistance informatique, technicien de maintenance informatique, technicien en informatique, technicien en télécommunication, technicien réseau, traffic manager, veilleur technologique, webmaster
- **Ingénieur / Industrie / Production**: chargé de production, chargé de produit, chef atelier, chef de personnel, directeur de fabrication, directeur de sites de production, directeur d'usine, directeur technique, ingénieur (use only if not already matched; place low priority), responsable chaîne de production, responsable machines outils, responsable ordonnancement, régleur de machines
- **Journalisme / Traduction / Édition**: correcteur, illustrateur, imprimeur, infographiste, journaliste, maquettiste, ouvrier machine d'imprimerie, photoreporter, pigiste, responsable d'édition, responsable relations presse, traducteur littéraire
- **Maintenance / Qualité**: agent de maintenance, chef d'équipe maintenance, directeur maintenance, directeur qualité, magasinier pièces de rechange, régleur, responsable machines, responsable maintenance, responsable qualité, technicien de maintenance, technicien en froid climatisation
- **Marketing / Publicité / Communication**: acheteur d'espaces, assistant marketing, assistant de chef de publicité, chargé de marketing, chargé de produit, chargé d'études, chef de produit, chef de publicité, community manager, consultant en communication, directeur artistique, directeur communication, directeur création, directeur de clientèle, directeur marketing, enquêteur, infographiste, médiaplanner, modérateur, planner stratégique, responsable bases de données, responsable de terrain, responsable événementiel, responsable marketing, responsable merchandising, responsable relations presse, responsable trade marketing, superviseur terrain, technicien web média, télé-marketing, tv producer, vendeur d'espaces
- **Ressources Humaines / Social**: assistant aux ressources humaines, campus manager, chargé de bilan de compétences, chargé de formation, chasseur de têtes, coacher, conseiller en rh, conseiller en recrutement, directeur des ressources humaines, ergonome, graphologue, outplacer, psychanalyste, psychologue, responsable administration du personnel, responsable du personnel, responsable du recrutement, secrétaire aux ressources humaines
- **Santé / Paramédical / Optique**: aide-soignant, ambulancier, anesthésiste, angiologue, assistant dentaire, assistant en gériatrie, chirurgien esthétique, délégué médical, dentiste, diététicien, hygiéniste, infirmier, masseur-kinesithérapeute, médecin, opticien-lunetier, pédicure-podologue, pharmacien, préparateur en pharmacie, psychologue, puéricultrice, radiologue, représentant médical, sage femme, surveillant bloc opératoire, technicien de laboratoire, technicien en équipements médicaux, technicien en optique, technicien en radiologie, technicien instrumentiste
- **Technicien / Industrie / Production**: dessinateur dao pao, géomètre-topographe, infographiste, préparateur de laboratoire, régleur de machines, responsable base de données, tailleur, technicien agronome, technicien audiovisuel, technicien biologiste, technicien dao pao, technicien d'assistance informatique, technicien de laboratoire, technicien de maintenance, technicien de préparation des vols, technicien des études aviation, technicien d'intégration équipements, technicien du bois, technicien du btp, technicien du verre, technicien en céramique, technicien en électricité, technicien en électromagnétique, technicien en électromécanique, technicien en électronique, technicien en environnement, technicien en équipements médicaux, technicien en froid climatisation, technicien en informatique, technicien en logistique, technicien en lumière, technicien en mécanique, technicien en métal, technicien en optique, technicien en radiologie, technicien en robotique, technicien en télécommunication, technicien en vidéo surveillance, technicien hse, technicien nautique, technicien production, technicien production animale, technicien réseau, technicien son, technicien supérieur en génie civil
- **Télécoms / Réseaux**: architecte de réseaux, consultant sécurité, ingénieur réseaux, ingénieur télécom, opérateur salle blanche, responsable système d'information, responsable télécom, technicien réseau
- **Textile / Cuir**: artisan du cuir, brodeuse, créateur textile, designer textile, ingénieur textile, modéliste, patronnier-gradeur, piqueur, responsable coupe, sellier-maroquinier, styliste, tailleur
- **Tourisme / Hôtellerie / Restauration / Loisirs**: agent de voyages, animateur, barman, caissier, chasseur, chauffeur de bus, chef animation, chef cuisinier, chef de rang, chef pâtissier, commis de cuisine, commis de salle, concierge, directeur d'hôtel, directeur restaurant, femme de chambre, gérant de restaurant, gouvernante, guide accompagnateur, hôtesse d'accueil, ingénieur nautique, lingère, maître d'hôtel, maître-nageur, manager point de vente, marin, pâtissier, pisciniste, préparateur de jus, professeur de danse, professeur de sports, réceptionniste, responsable de salle, responsable room service, serveur, sommelier, standardiste, technicien nautique, veilleur de nuit, voiturier
- **Transport / Livraison / Manutention**: agent de manutention, chauffeur, chauffeur de bus, chauffeur de direction, chauffeur livreur, chef de fabrication, conducteur de bus, conducteur de métro, conducteur de tramway, conducteur d'engins, conducteur de train, conducteur routier, conducteurs d'engins agricoles, contrôleur des transports, déménageur, magasinier, magasinier pièces de rechange, responsable flotte mobile

Implementation details:
- Define `_SECTOR_KEYWORDS: dict[str, list[str]]` at module level (near top of file, after imports and font helpers).
- Define a module-level `_categorise_skill(skill: str) -> str` that returns the first matching family; if multiple match, return the first (order matters; keep specific sectors before broad ones like "Ingénieur / Industrie / Production").
- In `generate_cv`, remove the local `_FAMILY_KEYWORDS` and `_categorise`, and call `_categorise_skill`.

- [ ] **Step 1: Add module-level `_SECTOR_KEYWORDS` and `_categorise_skill`**

Insert near the top of `career_tunisia.py` (after the font embedding code, around line 18750 or just before the `Tools` class):

```python
_SECTOR_KEYWORDS: dict[str, list[str]] = {
    "Administration / Secrétariat": [
        "administrateur des biens publics", "agent de l'administration publique", "archiviste",
        "assistant aux achats", "assistant aux ressources humaines", "assistante", "assistante de direction",
        "assistante dentaire", "assistant export", "directeur administratif", "documentariste",
        "employé de bureau", "fonctionnaire", "haut fonctionnaire", "opérateur de saisie",
        "secrétaire", "secrétaire administrative", "secrétaire aux ressources humaines",
        "secrétaire comptable", "secrétaire juridique", "standardiste",
    ],
    "Aéronautique / Aviation / Voyages": [
        "agent de voyages", "hôtesse de l'air", "steward", "ingénieur de l'aviation civile",
        "ingénieur des études et de l'exploitation de l'aviation civile", "ingénieur électromécanique",
        "ingénieur électronicien des systèmes de la sécurité aérienne", "mécanicien avion",
        "pilote de ligne", "responsable agence de voyage", "stratificateur",
        "technicien de préparation des vols", "technicien des études et de l'exploitation de l'aviation civile",
        "technicien d'intégration d'équipements électroniques",
    ],
    "Agent Polyvalent / Ouvrier Spécialisé": [
        "chauffeur", "chauffeur de direction", "chauffeur livreur", "chef de chantier",
        "commis de cuisine", "coursier", "déménageur", "électricien", "électricien automobile",
        "employé de bureau", "femme de chambre", "femme de ménage", "forgeron",
        "gardien", "agent de sécurité", "hygiéniste", "jardinier", "maçon", "magasinier",
        "mécanicien", "menuisier", "monteur structures métalliques", "opérateur de saisie",
        "ouvrier agricole", "ouvrier spécialisé", "peintre en bâtiment", "peintre en carrosserie",
        "pisciniste", "plâtrier", "plombier", "préparateur de jus", "serveur", "solier-moquettiste",
        "soudeur", "tapissier", "travail de la pierre", "veilleur de nuit",
    ],
    "Agriculture / Agro-Alimentaire / Environnement": [
        "chef d'équipe production", "conducteurs d'engins agricoles", "contrôleur qualité",
        "ingénieur agroalimentaire", "ingénieur agronome", "ingénieur environnement", "jardinier",
        "ouvrier agricole", "responsable laboratoires agroalimentaire", "responsable sécurité alimentaire",
        "technicien agronome", "technicien en environnement",
        # Agriculture-specific keywords
        "agriculture", "agriculture biologique", "permaculture", "certification ab",
        "formation agricole", "compost", "agro", "agronomie", "viticulture", "arboriculture",
        "production végétale", "production animale", "culture maraîchère", "agroécologie",
    ],
    "Architecture / Immobilier": [
        "agent immobilier", "responsable d'agence", "architecte", "architecte d'intérieur",
        "dessinateur dao pao", "expert immobilier", "notaire", "paysagiste", "promoteur immobilier",
        "responsable de gestion de patrimoine immobilier", "urbaniste",
    ],
    "Artisanat / Métiers De L'Art": [
        "artisan du cuir", "forgeron", "peintre en décor", "professeur d'arts plastique",
        "restaurateur d'art", "technicien du bois", "technicien du verre", "technicien en céramique",
        "technicien en métal", "travail de la pierre", "architecte d'intérieur", "designer graphique",
        "designer produit",
    ],
    "Automobile / Moteurs / Engins Mécaniques": [
        "contrôleur technique", "designer automobile", "électricien automobile", "expert automobile",
        "ingénieur automobile", "ingénieur mécanique", "ingénieur nautique", "mécanicien",
        "mécanicien-réparateur automobile", "peintre en carrosserie", "pilote d'installations automatisées",
        "régleur de machines", "technicien en mécanique", "technicien nautique",
    ],
    "Banque / Assurances / Finance Marché": [
        "agent de guichets", "analyste financier", "caissier", "conseiller en assurance",
        "conseiller en fusion-acquisition", "conseiller en patrimoine financier", "courtier",
        "développeur de produits", "directeur d'agence bancaire", "directeur d'agences",
        "gestionnaire de patrimoine", "inspecteur-vérificateur", "opérateur back", "opérateur middle office",
        "rédacteur", "responsable base de données", "risk-manager", "souscripteur",
    ],
    "Bâtiment Travaux Public Btp": [
        "chef de chantier", "chef de projet btp", "conducteur d'engins de chantiers",
        "conducteur de travaux", "forgeron", "géomètre-topographe", "ingénieur du btp",
        "ingénieur en génie civil", "maçon", "menuisier", "monteur structures métalliques",
        "paysagiste", "peintre en bâtiment", "plâtrier", "plombier", "solier-moquettiste",
        "technicien du btp", "technicien supérieur en génie civil",
    ],
    "Call Center / Télévente": [
        "chef de plateau", "superviseur", "manager", "télé-acteur", "télé-conseiller",
        "télé-marketing", "télé-opérateur", "télé-vendeur",
    ],
    "Chimie / Biologie / Physique": [
        "analyste sensoriel", "aromaticien parfumeur", "bio-informaticien", "biologiste",
        "biostatisticien", "botaniste", "conducteur d'appareils des industries chimiques",
        "formulateur", "hydraulicien", "hydrobiologiste", "hydrogéologue", "ingénieur chimiste",
        "ingénieur de fabrication", "technicien biologiste",
    ],
    "Commercial / Vente / Distribution": [
        "administrateur des ventes", "agent de recouvrement", "assistante commerciale",
        "assistant vente export", "caissier", "chargé de clientèle", "chargé de grands comptes",
        "chargé de mission", "chargé de prospection", "chef de caisse", "chef de département",
        "chef de produit", "chef de rayon", "chef des ventes", "commercial export", "commercial junior",
        "commercial sénior", "conseiller vendeur en parfumerie", "développeur d'enseigne",
        "directeur commercial", "directeur de branches", "directeur de magasins", "directeur de réseau",
        "directeur des opérations", "directeur de supermarché", "directeur régional des ventes",
        "employé libre-service", "hôtesse commercial", "manager des ventes", "merchandiser",
        "représentant commercial", "représentant médical", "responsable merchandising",
        "responsable prospection export", "responsable secteur", "technico-commercial", "télé-vendeur",
        "vendeur itinérant", "vendeur magasin", "vendeur produits de luxe",
    ],
    "Comptabilité / Gestion Finance / Audit": [
        "agent de recouvrement", "aide comptable", "aide financier", "analyste financier",
        "assistant comptable", "auditeur", "chargé de comptabilité analytique", "commissaire aux comptes",
        "comptable", "contrôleur de gestion", "directeur administratif et financier",
        "directeur financier", "expert comptable", "responsable administratif et financier",
        "responsable reporting", "responsable trésorerie", "secrétaire comptable",
        "spécialiste de la consolidation",
    ],
    "Consultant / Étude / Conseil": [
        "analyste", "chargé d'affaires", "chargé de mission", "chargé d'études",
        "chef de projet informatique", "chef d'équipe", "conseiller en gestion des ressources humaines",
        "conseiller en recrutement", "consultant", "consultant en communication", "consultant junior",
        "consultant sénior", "consultant spécialisé en sécurité des réseaux et systèmes",
        "dessinateur dao pao", "directeur d'agence bancaire", "enquêteur", "ingénieur mathématique",
        "modérateur", "responsable de terrain", "superviseur terrain",
    ],
    "Cosmétique / Parfumerie / Luxe": [
        "coiffeur", "conseiller vendeur en parfumerie", "esthéticienne", "ingénieur cosmétique",
        "joaillier bijoutier", "maquilleur", "vendeur produits de luxe", "visagiste",
    ],
    "Culture / Audiovisuel": [
        "accessoiriste", "animateur radio", "assistante de production", "assistant réalisateur",
        "bibliothécaire", "documentaliste", "cadreur", "comédien", "costumier", "directeur artistique",
        "directeur de production", "ingénieur lumière", "ingénieur son", "moniteur", "producteur",
        "réalisateur", "scénariste", "technicien en lumière", "technicien son",
    ],
    "Direction / Management / Stratégie": [
        "directeur administratif et financier", "directeur d'agences", "directeur de branches",
        "directeur de développement", "directeur de magasins", "directeur de régions",
        "directeur de réseau", "directeur de sites de production", "directeur des opérations",
        "directeur de supermarché", "directeur d'hôtel", "directeur d'usine",
        "directeur filiale étranger", "directeur financier", "directeur général",
        "directeur général adjoint", "directeur régional des ventes", "directeur stratégie",
        "gérant de société", "haut fonctionnaire", "manager général", "secrétaire général",
    ],
    "Droit / Fiscalité / Juridique": [
        "assistant avocat", "avocat", "fiscaliste", "juriste d'affaires", "juriste social",
        "responsable contentieux", "responsable juridique", "secrétaire juridique",
    ],
    "Électronique / Électricité / Énergie": [
        "électricien", "électricien automobile", "électronicien", "ingénieur du btp",
        "ingénieur électrique", "ingénieur électromécanique", "ingénieur électronique",
        "ingénieur énergétique", "technicien en électricité", "technicien en électro mécanique",
        "technicien en électronique",
    ],
    "Enseignement / Formation": [
        "animateur/éducateur de jeunes enfants", "archiviste", "bibliothécaire", "documentaliste",
        "documentariste", "formateur", "instituteur", "maître de conférences", "moniteur",
        "préparateur de laboratoire", "professeur agrégé", "professeur certifié",
        "professeur d'arts plastique", "professeur de danse", "professeur de lycée",
        "professeur des écoles", "professeur de sports", "professeur d'université", "surveillant",
    ],
    "Export / Transit": [
        "agent de dédouanement", "agent transitaire", "assistant export", "assistant vente export",
        "commercial export", "déclarant en douane", "directeur export", "responsable importation",
        "responsable prospection export",
    ],
    "Gardiennage / Sécurité": [
        "gardien", "agent de sécurité", "responsable sécurité bâtiment",
        "technicien en vidéo surveillance",
    ],
    "Informatique / Multimédia": [
        "administrateur de base de données", "analyste-programmeur", "architecte de réseaux",
        "chef de projet informatique", "concepteur", "consultant spécialisé en sécurité des réseaux et systèmes",
        "dessinateur dao pao", "développeur mobile", "développeur multimédia", "développeur web",
        "directeur du service informatique", "directeur informatique", "flash designer", "hotliner",
        "illustrateur sonore", "infographiste", "ingénieur cfao", "ingénieur en informatique industrielle",
        "ingénieur en intelligence artificielle", "ingénieur html", "ingénieur informatique",
        "opérateur de production en salle blanche", "rédacteur web", "responsable base de données",
        "responsable informatique", "responsable système d'information", "surfeur web",
        "technicien d'assistance informatique", "technicien de maintenance informatique",
        "technicien en informatique", "technicien en télécommunication", "technicien réseau",
        "traffic manager", "veilleur technologique", "webmaster",
    ],
    "Ingénieur / Industrie / Production": [
        "chargé de production", "chargé de produit", "chef atelier", "chef de personnel",
        "directeur de fabrication", "directeur de sites de production", "directeur d'usine",
        "directeur technique", "ingénieur agroalimentaire", "ingénieur agronome", "ingénieur automobile",
        "ingénieur cfao", "ingénieur chimiste", "ingénieur cosmétique", "ingénieur dao pao",
        "ingénieur de fabrication", "ingénieur de l'aviation civile",
        "ingénieur des études et de l'exploitation de l'aviation civile", "ingénieur électrique",
        "ingénieur électromécanique", "ingénieur électronicien des systèmes de la sécurité aérienne",
        "ingénieur électronique", "ingénieur en génie civil", "ingénieur en informatique industrielle",
        "ingénieur en intelligence artificielle", "ingénieur en radioactivité", "ingénieur environnement",
        "ingénieur généraliste", "ingénieur génie industrielle", "ingénieur hse", "ingénieur html",
        "ingénieur informatique", "ingénieur lumière", "ingénieur mathématique", "ingénieur mécanique",
        "ingénieur nautique", "ingénieur production", "ingénieur réseaux", "ingénieur son",
        "ingénieur statistique", "ingénieur télécom", "ingénieur textile", "régleur de machines",
        "responsable chaîne de production", "responsable machines outils", "responsable ordonnancement",
    ],
    "Journalisme / Traduction / Édition": [
        "correcteur", "illustrateur", "imprimeur", "infographiste", "journaliste rédacteur",
        "journaliste web", "maquettiste", "ouvrier machine d'imprimerie", "photoreporter", "pigiste",
        "responsable d'édition", "responsable relations publiques et presse", "traducteur littéraire",
    ],
    "Maintenance / Qualité": [
        "agent de maintenance", "chef d'équipe maintenance", "directeur maintenance", "directeur qualité",
        "magasinier dépôt pièces de rechange", "régleur de machines", "responsable machines outils",
        "responsable maintenance", "responsable qualité", "technicien de maintenance électromécanique",
        "technicien de maintenance générale", "technicien de maintenance industrielle",
        "technicien de maintenance informatique", "technicien en froid climatisation",
    ],
    "Marketing / Publicité / Communication": [
        "acheteur d'espaces publicitaires", "acheteurs d'espaces pub", "agence médias",
        "assistant marketing", "assitant de chef de publicité", "chargé de marketing direct",
        "chargé de produit", "chargé d'études", "chef de produit", "chef de publicité",
        "community manager", "consultant en communication", "directeur artistique",
        "directeur communication", "directeur communication interne", "directeur création",
        "directeur de clientèle", "directeur marketing", "enquêteur", "infographiste",
        "médiaplanner", "modérateur", "planner stratégique", "responsable de bases de données",
        "responsable de terrain", "responsable événementiel sponsoring", "responsable marketing",
        "responsable merchandising", "responsable relations publiques et presse",
        "responsable trade marketing", "superviseur terrain", "technicien web média",
        "télé-marketing", "tv producer", "vendeur d'espaces publicitaires",
    ],
    "Ressources Humaines / Social": [
        "assistant aux ressources humaines", "campus manager", "chargé de bilan de compétences",
        "chargé de formation", "chasseur de têtes", "coacher",
        "conseiller en gestion des ressources humaines", "conseiller en recrutement",
        "directeur des ressources humaines", "ergonome", "graphologue", "outplacer",
        "psychanalyste", "psychologue", "responsable de l'administration du personnel",
        "responsable du personnel", "responsable du recrutement", "secrétaire aux ressources humaines",
    ],
    "Santé / Paramédical / Optique": [
        "aide-soignant", "ambulancier", "anesthésiste", "angiologue", "assistante dentaire",
        "assistant en gériatrie", "chirurgien esthétique", "délégué médical", "dentiste",
        "diététicien", "hygiéniste", "infirmier", "masseur-kinesithérapeute", "médecin généraliste",
        "opticien-lunetier", "pédicure-podologue", "pharmacien", "préparateur en pharmacie",
        "psychologue", "puéricultrice", "radiologue", "représentant médical", "sage femme",
        "surveillant bloc opératoire", "technicien de laboratoire", "technicien en équipements médicaux",
        "technicien en optique", "technicien en radiologie", "technicien instrumentiste",
    ],
    "Technicien / Industrie / Production": [
        "dessinateur dao pao", "géomètre-topographe", "infographiste", "préparateur de laboratoire",
        "régleur de machines", "responsable base de données", "tailleur et technicien de fabrication",
        "technicien agronome", "technicien audiovisuel", "technicien biologiste", "technicien dao pao",
        "technicien d'assistance informatique", "technicien de laboratoire",
        "technicien de maintenance électromécanique", "technicien de maintenance générale",
        "technicien de maintenance industrielle", "technicien de maintenance informatique",
        "technicien de préparation des vols", "technicien des études et de l'exploitation de l'aviation civile",
        "technicien d'intégration d'équipements électroniques", "technicien du bois", "technicien du btp",
        "technicien du verre", "technicien en céramique", "technicien en électricité",
        "technicien en électro magnétique", "technicien en électro mécanique", "technicien en électronique",
        "technicien en environnement", "technicien en équipements médicaux", "technicien en froid climatisation",
        "technicien en informatique", "technicien en logistique", "technicien en lumière",
        "technicien en mécanique", "technicien en métal", "technicien en optique",
        "technicien en radiologie", "technicien en robotique", "technicien en télécommunication",
        "technicien en vidéo surveillance", "technicien hse", "technicien nautique",
        "technicien production", "technicien production animale", "technicien réseau", "technicien son",
        "technicien supérieur en génie civil",
    ],
    "Télécoms / Réseaux": [
        "architecte de réseaux", "consultant spécialisé en sécurité des réseaux et systèmes",
        "ingénieur réseaux", "ingénieur télécom", "opérateur de production en salle blanche",
        "responsable système d'information", "responsable télécom", "technicien réseau",
    ],
    "Textile / Cuir": [
        "artisan du cuir", "brodeuse", "créateur ou designer textile", "designer textile",
        "ingénieur textile", "modéliste", "patronnier-gradeur", "piqueur", "responsable coupe",
        "sellier-maroquinier", "styliste", "tailleur et technicien de fabrication",
    ],
    "Tourisme / Hôtellerie / Restauration / Loisirs": [
        "agent de voyages", "animateur", "barman", "caissier", "chasseur", "chauffeur de bus",
        "chef animation", "chef cuisinier", "chef de rang", "chef pâtissiers", "commis de cuisine",
        "commis de salle", "concierge", "directeur adjoint restaurant", "directeur d'hôtel",
        "directeur restaurant", "femme de chambre", "gérant de restaurant", "gouvernante",
        "guide accompagnateur", "hôtesse d'accueil", "ingénieur nautique", "lingère",
        "maître d'hôtel", "maître-nageur", "manager point de vente", "marin", "pâtissier",
        "pisciniste", "préparateur de jus", "professeur de danse", "professeur de sports",
        "réceptionniste", "responsable de salle", "responsable room service", "serveur", "sommelier",
        "standardiste", "technicien nautique", "veilleur de nuit", "voiturier",
    ],
    "Transport / Livraison / Manutention": [
        "agent de manutention", "chauffeur", "chauffeur de bus", "chauffeur de direction",
        "chauffeur livreur", "chef de fabrication", "conducteur de bus", "conducteur de métro",
        "conducteur de tramway", "conducteur d'engins", "conducteur de train", "conducteur routier",
        "conducteurs d'engins agricoles", "contrôleur des transports en commun", "déménageur",
        "magasinier", "magasinier dépôt pièces de rechange", "responsable flotte mobile",
    ],
    "Outils / Méthodologies": [
        "jira", "confluence", "slack", "figma", "notion", "trello", "asana", "ci/cd",
        "github actions", "jenkins", "terraform", "ansible", "aws", "azure", "gcp", "cloud",
        "devops", "agile", "scrum", "kanban", "postman", "vscode", "intellij",
    ],
}


def _categorise_skill(skill: str) -> str:
    s_lower = skill.lower()
    for family, keywords in _SECTOR_KEYWORDS.items():
        if any(kw in s_lower for kw in keywords):
            return family
    return "Autres"
```

- [ ] **Step 2: Replace local `_FAMILY_KEYWORDS` and `_categorise` in `generate_cv`**

Modify `career_tunisia.py` around lines 19514-19528 to remove the local definitions and use the module-level function.

Old code:
```python
            # Categorise skills into families
            _FAMILY_KEYWORDS = {
                "Tech": [...],
                "Data": [...],
                "IA": [...],
                "Outils": [...],
            }

            def _categorise(skill: str) -> str:
                s_lower = skill.lower()
                for family, keywords in _FAMILY_KEYWORDS.items():
                    if any(kw in s_lower for kw in keywords):
                        return family
                return "Autres"

            # Group matched skills
            matched_groups: dict[str, list[str]] = {}
            for s in matched:
                fam = _categorise(s)
                matched_groups.setdefault(fam, []).append(s)

            # Group remaining skills
            remaining_groups: dict[str, list[str]] = {}
            for s in remaining:
                fam = _categorise(s)
                remaining_groups.setdefault(fam, []).append(s)
```

New code:
```python
            # Group matched skills
            matched_groups: dict[str, list[str]] = {}
            for s in matched:
                fam = _categorise_skill(s)
                matched_groups.setdefault(fam, []).append(s)

            # Group remaining skills
            remaining_groups: dict[str, list[str]] = {}
            for s in remaining:
                fam = _categorise_skill(s)
                remaining_groups.setdefault(fam, []).append(s)
```

- [ ] **Step 3: Change Markdown skill family lines to plain text**

Modify lines 19542-19557 so matched and remaining skill family lines are rendered without inline `**` markers and the value is wrapped in `pdf.multi_cell` later. Keep the family label bold using `**{family}** : `, but list skills as plain comma-separated values.

Old:
```python
            # Render: matched families first (with ✅), then remaining
            for family, items in matched_groups.items():
                lines.append(f"**{family}** : {', '.join('**' + s + '**' for s in items)}")
            for family, items in remaining_groups.items():
                if family in matched_groups:
                    # Append to existing family line
                    continue
                lines.append(f"**{family}** : {', '.join(items)}")
            # Merge remaining into already-seen families
            for family, items in remaining_groups.items():
                if family in matched_groups:
                    # Find the line and append
                    for idx, line in enumerate(lines):
                        if line.startswith(f"**{family}**"):
                            lines[idx] = line.rstrip() + f", {', '.join(items)}"
                            break
```

New:
```python
            # Render: matched families first (with ✅), then remaining
            for family, items in matched_groups.items():
                all_items = items[:]
                if family in remaining_groups:
                    all_items.extend(remaining_groups[family])
                lines.append(f"**{family}** : {', '.join(all_items)}")
            for family, items in remaining_groups.items():
                if family in matched_groups:
                    continue
                lines.append(f"**{family}** : {', '.join(items)}")
```

- [ ] **Step 4: Add unit tests for `_categorise_skill`**

Add a new test class in `plugins/tools/career_tunisia/test_unit.py` after `TestGenerateCV` (around line 128):

```python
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
```

- [ ] **Step 5: Fix PDF skill family line rendering and line wrapping**

Modify `_markdown_to_pdf` around lines 20215-20221. The current code renders a family line with `_render_segments`, which does not wrap inside the value list. Replace with a renderer that:
1. Parses the `**Family**` label using `_parse_inline`.
2. Renders the label segment(s) at X=margin.
3. Then renders the plain `: value1, value2, ...` text with `multi_cell` so it wraps to the next lines.

Old:
```python
            # ---- SKILL FAMILY LINE: **Family** : skill1, skill2 ----
            if is_cv and stripped.startswith("**") and " : " in stripped:
                pdf.set_x(margin)
                _render_segments(_parse_inline(stripped), base_size=9.5)
                pdf.ln(3)
                i += 1
                continue
```

New:
```python
            # ---- SKILL FAMILY LINE: **Family** : skill1, skill2 ----
            if is_cv and stripped.startswith("**") and " : " in stripped:
                # Split family label from the value list
                sep_idx = stripped.find(" : ")
                label_part = stripped[:sep_idx]
                value_part = stripped[sep_idx + 3:]
                pdf.set_x(margin)
                # Render bold family label
                label_segs = _parse_inline(label_part)
                for stype, stext in label_segs:
                    if not stext:
                        continue
                    if stype == "bold":
                        pdf.set_font("DejaVu", "B", 9.5)
                        pdf.set_text_color(*DARK)
                    else:
                        pdf.set_font("DejaVu", "", 9.5)
                        pdf.set_text_color(*DARK)
                    pdf.cell(pdf.get_string_width(stext), 5.5, stext)
                # Separator
                pdf.set_font("DejaVu", "", 9.5)
                pdf.set_text_color(*DARK)
                sep_w = pdf.get_string_width(" : ")
                pdf.cell(sep_w, 5.5, " : ")
                # Value list wrapped
                value_x = pdf.get_x()
                value_w = pdf.w - margin - value_x
                pdf.set_xy(value_x, pdf.get_y())
                pdf.set_font("DejaVu", "", 9.5)
                pdf.set_text_color(*DARK)
                pdf.multi_cell(value_w, 5.5, value_part)
                pdf.ln(2)
                i += 1
                continue
```

- [ ] **Step 6: Fix empty second page by controlling footer placement**

Modify the footer block at the end of `_markdown_to_pdf` (lines 20231-20237). Only force the footer if there is enough vertical room; otherwise let it appear naturally on the current/last page. A safer approach is to move footer placement before the final return using `pdf.set_y(max(pdf.get_y(), pdf.h - 20))` only when the current Y is not already near the bottom.

Old:
```python
        # Footer
        pdf.set_y(-15)
        pdf.set_font("DejaVu", "I", 7)
        pdf.set_text_color(170, 170, 170)
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        pdf.cell(content_w, 5, f"Généré par m3llm.cafe — {date_str}", align="C")
```

New:
```python
        # Footer
        footer_h = 10
        # If we are very close to the bottom, the forced footer may trigger a page break.
        # Ensure at least footer_h space; if not, add a controlled page break and place it at the top.
        if pdf.get_y() > pdf.h - pdf.b_margin - footer_h:
            pdf.add_page()
        pdf.set_y(-15)
        pdf.set_font("DejaVu", "I", 7)
        pdf.set_text_color(170, 170, 170)
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        pdf.cell(content_w, 5, f"Généré par m3llm.cafe — {date_str}", align="C")
```

- [ ] **Step 7: Add integration test for skills rendering and page count**

Add a new integration test in `plugins/tools/career_tunisia/test_integration.py` after `test_markdown_to_pdf_cv` (around line 44) to assert that a long skills family line does not produce raw `**` in the PDF and that the page count is reasonable.

```python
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
        # Raw '**' should not appear inside the PDF text stream (stars are literal in PDF text operators, but
        # a simple byte check catches unprocessed markdown markers).
        assert b"**" not in pdf_bytes
```

- [ ] **Step 8: Run tests and verify no regressions**

Run:

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm/plugins/tools/career_tunisia
python -m pytest test_unit.py::TestCategoriseSkill test_unit.py::TestGenerateCV -v
python -m pytest test_integration.py::TestPDFGeneration::test_markdown_to_pdf_cv test_integration.py::TestPDFGeneration::test_markdown_to_pdf_long_skill_family -v
```

Expected: all tests pass.

- [ ] **Step 9: Commit the changes**

```bash
git add plugins/tools/career_tunisia/career_tunisia.py plugins/tools/career_tunisia/test_unit.py plugins/tools/career_tunisia/test_integration.py
git commit -m "fix(career): expand skill taxonomy, wrap skill lines in CV PDF, avoid blank second page"
```

---

## Spec Coverage

| Requirement | Task |
|---|---|
| Stop producing a blank second page | Task 6 |
| Stop showing raw `**` markdown in skills section | Tasks 3, 5 |
| Wrap long skill family lines instead of overflowing | Task 5 |
| Replace inaccurate "Autres" for agriculture skills with proper category | Tasks 1, 2 |
| Use a comprehensive list of skill/sector categories | Task 1 |

## Placeholder Scan

No placeholders, TODOs, or references to undefined symbols.

## Type Consistency

- `_categorise_skill(skill: str) -> str` replaces the local `_categorise` with identical signature.
- `_SECTOR_KEYWORDS` is `dict[str, list[str]]`, compatible with the old `_FAMILY_KEYWORDS` shape.
