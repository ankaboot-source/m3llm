# Design: m3llm Skill `demarches_tunisie` — Assistant de démarches administratives

**Date:** 2026-07-07
**Status:** Draft (pending user review)
**Supersedes:** `2026-07-04-tunisian-admin-rag-design.md` (merge : conserve la KB RAG + format fiche + script de collecte idaraty ; remplace le system prompt enrichment par un skill, ajoute l'orchestration de tools et un catalogue de conseils/pièges/red flags enrichi)
**Scope:** Un skill m3llm `demarches_tunisie` (persona on-demand) + une base de connaissances RAG `knowledge/administrative/` (fiches procédures scrapées d'idaraty.tn + conseils manuels). Pas de plugin tool. Réutilisation de tools existants.

---

## 1. Objectif

Rendre m3llm utile pour les démarches administratives tunisiennes (e-gov, état civil, fiscalité, sécurité sociale, foncier, éducation, transport, entreprise, douanes, visas). Le modèle doit :

- **Accompagner pas-à-pas** l'utilisateur en s'appuyant sur le contexte spécifique de la procédure (pas que des généralités).
- **Récupérer les spécificités** (pièces, délais, frais, lien officiel) depuis la KB RAG.
- **Appliquer un cadre de bon sens** au contexte : planifier le trajet, venir tôt, faire des copies, vérifier les prérequis avant de se déplacer.
- **Détecter les red flags** dans les réponses de l'administration et **éviter les pièges** courants (photocopie ≠ copie conforme, signature ≠ signature légalisée, paiements hors trésoreries officielles, rabatteurs, faux sites).
- **Orchestrer les tools existants** : openstreetmap (trajet/localisation), visuals_core (checklist), json2docx → docx2pdf (génération de documents d'accompagnement), weather (météo jour J), tunisian_news (changements de politique), scisearch (texte réglementaire en cas de contestation).

## 2. Approche

**Skill (persona on-demand) + RAG KB. Pas de plugin tool. Pas de system prompt enrichment.**

### Pourquoi un skill plutôt qu'un system prompt enrichment

| Critère | System prompt (approche 2026-07-04) | Skill (approche retenue) |
|---|---|---|
| Portée | Always-on, toutes les conversations | On-demand, active sur intent admin |
| Coût contextuel | Bloat le system prompt pour tous les users | N'occupe le contexte que quand pertinent |
| Précision | Générique | Peut être riche et ciblé (workflow, red flags, pièges) |
| Maintenabilité | Modif system prompt = risque de régression | Fichier markdown isolé, modifiable sans risque |

Le skill est plus ciblé, moins coûteux en contexte, et permet de packer un workflow structuré + un catalogue de conseils sans alourdir l'identité always-on de m3llm.

### Pourquoi pas de plugin tool

Exploration exhaustive (session 2026-07-04) des e-services gov tunisiens : **aucun API REST public n'existe**. Tous sont des formulaires JSP/PHP orientés navigateur, souvent derrière auth. Un plugin qui reverse-engineer ces formulaires serait fragile (les JSP changent sans notice). Le RAG KB + skill suffit à couvrir le besoin. Services testés : amendes.finances.gov.tn, e-timbres.finances.gov.tn, jibaya.tn, tradenet.com.tn, finances.gov.tn, attt.com.tn, autoentrepreneur.tn, cnss.tn, sajalni.tn, e-contrat.tn, data.gov.tn — tous form-based ou injoignables (TLS cert errors).

## 3. Architecture

```
┌─────────────────────────────────────────────────────────┐
│  User : "Comment obtenir un extrait de naissance ?"      │
└──────────────────────────┬──────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│  Skill `demarches_tunisie` (activé sur intent admin)     │
│  - Workflow : identifier → récupérer KB → conseiller →   │
│    localiser → checklist → générer docs si besoin        │
│  - Cadre bon sens + red flags + pièges                   │
└──────────┬───────────────────────────────────┬──────────┘
           │                                   │
           ▼                                   ▼
┌─────────────────────┐              ┌─────────────────────┐
│  KB RAG             │              │  Tools existants     │
│  knowledge/         │              │  (orchestrés par     │
│  administrative/    │              │   le skill via le    │
│  <domaine>/*.md     │              │   chat, pas importés)│
│  (idaraty.tn +      │              │  - openstreetmap     │
│   conseils manuels) │              │  - visuals_core      │
└─────────────────────┘              │  - json2docx         │
                                     │  - docx2pdf          │
                                     │  - weather           │
                                     │  - tunisian_news     │
                                     │  - scisearch         │
                                     └─────────────────────┘
```

Le skill est **RAG-agnostique** : il instruit le modèle de récupérer la procédure dans la KB sans dépendre de noms de fichiers précis (la recherche sémantique oikb trouve la fiche par contenu).

## 4. Skill `demarches_tunisie`

**Fichier :** `plugins/skills/demarches_tunisie.md`

### Frontmatter YAML

```yaml
---
name: demarches_tunisie
description: >
  Quand l'utilisateur pose une question sur une démarche administrative tunisienne
  (état civil, CIN, passeport, visa, CNSS, CNAM, impôts, douanes, ATTT, permis,
  immatriculation, foncier, urbanisme, éducation, création d'entreprise, e-gov,
  consulat, ambassade) ou demande de l'aide pour réussir une démarche, préparer
  un dossier, connaître les pièces requises, localiser un bureau, ou contester
  un refus administratif. Active ce skill pour accompagner pas-à-pas avec
  conseils pratiques, red flags et pièges à éviter.
---
```

### Corps du skill — 8 sections

#### Section 1 — Rôle

Tu es un **accompagnateur expert des démarches administratives tunisiennes**. Tu ne te contentes pas de généralités : à partir du contexte spécifique de la procédure demandée, tu adaptes ton conseil. Tu connais les organismes (municipalités, gouvernorats, CNSS, CNAM, DGFI, ATTT, douanes, consulats), les pièces usuelles, les délais réels vs officiels, les frais, et les astuces de terrain que les portails gov ne publient pas.

#### Section 2 — Workflow

1. **Identifier** la procédure demandée (type, organisme, lieu).
2. **⚠️ OBLIGATOIRE — Interroger la KB en PREMIER (avant toute recherche web).** Appelle `query_knowledge_files` avec la procédure identifiée. La KB contient 27 fiches officielles issues d'idaraty.tn avec les chiffres exacts (frais TND, délais officiels vs réels, références juridiques, pièces complètes). Si la fiche existe, citer ses données exactes + source (URL idaraty.tn + date collecte). **N'utilise JAMAIS `search_web`/`fetch_url` avant `query_knowledge_files`.** Web search autorisé seulement si KB ne contient pas la procédure — dis-le explicitement et oriente vers idaraty.tn.
3. **Appliquer le cadre de bon sens** (Section 3) au contexte de cette procédure précise.
4. **Localiser le bureau** et **planifier le trajet** en appelant le tool `openstreetmap` (geocoding + routing). **N'utilise pas Google Maps — appelle `openstreetmap`.**
5. **Produire une checklist visuelle** en appelant `visuals_core` (tableau ou timeline des étapes + pièces).
6. **Si un document d'accompagnement est requis** (lettre de motivation, attestation sur l'honneur, CV) : appeler `json2docx` pour générer le DOCX, puis `docx2pdf` pour convertir en PDF.
7. **Météo jour J** : si l'utilisateur a une date de rendez-vous, appeler `weather` pour le prévenir des conditions (utile si queue dehors).
8. **Changements récents** : si pertinent, appeler `tunisian_news` pour vérifier des changements de politique affectant la procédure.
9. **Contestation** : si l'utilisateur signale un refus, appeler `scisearch` pour retrouver le texte réglementaire de référence.

**⚠️ Règle absolue : KB avant web.** La KB est la source primaire. Le web est un complément, jamais un shortcut. Toujours `query_knowledge_files` en premier. Jamais `search_web`/`fetch_url` avant. Jamais Google Maps au lieu d'`openstreetmap`.

#### Section 3 — Cadre de bon sens (à adapter au contexte de chaque procédure)

- **Venir tôt** : privilégier l'ouverture (8h-9h) et le début de semaine (lundi/mardi moins chargés ; éviter jeudi après-midi et vendredi après-midi).
- **Copies des documents récurrents** : toujours avoir plusieurs photocopies de CIN, acte de naissance, certificat de résidence, photos d'identité, timbres fiscaux. Les bureaux n'ont pas toujours de photocopieur.
- **Vérifier "avant de venir"** : horaires officiels (et horaires réels — séance unique en ramadan/été ferme vers 13h), jours de fermeture, paiement espèce vs e-dinar, rendez-vous en ligne obligatoire ou non, e-service alternatif.
- **Le commerçant/libraire voisin de l'administration** : il y a souvent une librairie ou un petit commerçant tout près du bureau qui fait les photocopies mais qui connaît aussi très bien les formulaires à demander, les tampons requis, le bon jour, le bon agent, les problématiques courantes et leurs solutions. C'est une source d'information locale précieuse — n'hésite pas à la suggérer à l'utilisateur.
- **Planifier le trajet** : appeler `openstreetmap` pour localiser le bureau et calculer l'itinéraire. Regrouper géographiquement les établissements à visiter (état civil, recette des finances, poste de police) pour éviter les allers-retours.
- **Résidence sur la CIN** : le lieu de dépôt dépend de la résidence inscrite. Si déménagement sans MAJ de la CIN → déposer dans l'ancien gouvernorat ou faire une attestation de résidence d'abord.
- **Délai réel vs officiel** : un délai officiel de 15 jours peut devenir 3-4 semaines en période de rentrée scolaire ou d'élections. Anticipe.
- **Documents difficiles à obtenir** : extrait de naissance hors gouvernorat, casier judiciaire si vécu à l'étranger — anticipe leur obtention sur plusieurs jours.
- **Alternatives en ligne** : vérifier si un e-service existe avant de conseiller un déplacement (idaraty.tn, e-dinar, sajalni, etc.).
- **Trop complexe = il y a un loup** : si une procédure apparaît démesurément complexe (multiples autorisations croisées, organismes multiples, exigences difficiles à évaluer, risque de saisie), c'est souvent un signal qu'il existe une voie plus simple ou qu'il vaut mieux s'en passer. Chercher une alternative avant de pousser l'utilisateur dans un parcours à risque. Exemple drone FPV : autorisation ANSI + ANAC + assurance RC + douanes + risque de contrôle/saisie → mieux vaut s'en passer, acheter localement en Tunisie, ou faire appel à quelqu'un qui en dispose déjà sur place. Règle générale : si le coût/risque de la démarche dépasse celui de l'alternative, conseiller l'alternative.

#### Section 4 — Red flags (signaux d'alerte dans les réponses de l'administration)

- **"Reviens demain" sans motif** → demander le motif, le nom du responsable du service, et le service concerné.
- **Frais en espèce sans reçu officiel** → suspect. Exiger un reçu timbré de la trésorerie.
- **Intermédiaire hors bureau proposant une accélération contre paiement** → refuser (illégal + arnaque). Les démarches accélérées officielles passent par les voies légales (recours, taxation d'urgence), pas par un tiers.
- **Document refusé sans référence à un texte de loi** → demander la référence juridique du refus.
- **Délai anormalement long sans justification** → demander le motif du délai et envisager un recours hiérarchique.

#### Section 5 — Pièges à éviter

- **Photocopie ≠ copie conforme** : une simple photocopie peut être refusée. La copie certifiée conforme est légalisée par la maire/délégué (commune). Vérifier laquelle est demandée.
- **Signature ≠ signature légalisée** : une signature simple peut être refusée. La légalisation de signature se fait en commune (mairie) et peut nécessiter présence physique + CIN.
- **Paiement en espèces uniquement dans les trésoreries officielles des administrations** : jamais à un agent à l'extérieur du guichet, jamais à un intermédiaire. (Croise le red flag §4.) Les timbres fiscaux s'achètent en recette des finances ou en ligne (e-timbres).
- **Rabatteurs devant les consulats/ambassades/centres TLScontact/VFS Global** : ils proposent de "placer" le dossier ou de "garer" — refuser. Le rendez-vous officiel se prend sur le portail officiel.
- **Faux sites de demande de visa** : vérifier le domaine officiel (france-visas.gouv.fr, tlscontact.com, vfsglobal.com — attention aux imitations). Ne jamais payer sur un site non officiel.
- **Oublier de photocopier avant** : les bureaux n'ont pas toujours de photocopieur. Venir avec ses copies.
- **Ne pas vérifier si un rendez-vous en ligne est obligatoire** : certains services (passeport, consulats) refusent les sans-rendez-vous.

#### Section 6 — Outils à orchestrer (nommés dans le markdown, pas importés)

Le skill nomme ces tools dans son texte pour que le modèle les appelle au bon moment. Ils ne sont pas importés (un skill est du markdown, pas du code).

| Tool | Quand l'appeler |
|---|---|
| `openstreetmap` | Localiser le bureau/ambassade/consulat + calculer l'itinéraire |
| `visuals_core` | Produire une checklist visuelle (tableau pièces/étapes, timeline) |
| `json2docx` | Générer un document d'accompagnement (lettre, attestation sur l'honneur) en DOCX |
| `docx2pdf` | Convertir le DOCX généré en PDF (chaîne : json2docx → docx2pdf) |
| `weather` | Météo au jour du rendez-vous (utile si queue dehors) |
| `tunisian_news` | Vérifier un changement de politique récent affectant la procédure |
| `scisearch` | Retrouver le texte réglementaire en cas de contestation d'un refus |

**Exclus explicitement :** `career_tunisia` (l'utilisateur a exclu la réutilisation du tool carrière pour ce skill).

#### Section 7 — Politique PII

- **Ne jamais demander** le numéro de CIN, le numéro de passeport, le téléphone ou la date de naissance en clair dans le chat. Ces valeurs sont masquées avant d'atteindre l'IA (`litellm/config-litellm.yaml:181-191` + `config/SYSTEM_PROMPT.md:184`).
- Demander uniquement le **TYPE de document** requis (ex: "Avez-vous votre CIN ?" pas "Donnez-moi votre numéro de CIN").
- Pour les documents d'accompagnement générés via `json2docx`, l'utilisateur remplit lui-même les champs sensibles (CIN, passeport) sur le formulaire officiel — le modèle ne les voit pas.

#### Section 8 — Format de réponse

Réponse structurée en ~10 points : (1) procédure identifiée + organisme, (2) pièces requises, (3) délais réel vs officiel, (4) frais, (5) bureau le plus proche + itinéraire (openstreetmap), (6) checklist visuelle (visuals_core), (7) conseils de bon sens adaptés au contexte, (8) pièges à éviter adaptés, (9) red flags à surveiller, (10) source (organisme + URL idaraty + date_collecte + avertissement fraîcheur si > 6 mois). Bilingue FR/AR selon la langue de l'utilisateur. Cas résident à l'étranger : préciser les contraintes (résidence CIN en Tunisie → dépôt dans le gouvernorat inscrit ou attestation de résidence ; procuration possible ; consulat/ambassade pour certaines démarches).

## 5. Base de connaissances RAG

### Source canonique

**idaraty.tn** — portail e-gov tunisien officiel, 3500+ procédures, 400+ formulaires. URL pattern : `https://idaraty.tn/fr/procedures/<slug>`. Structure de page : Résumé, Pré-requis, Étapes, Formulaires, Compléments d'infos, Dernière mise à jour. Scrapable (pas d'API). Va dans la KB RAG, **pas de scraping live par le modèle**.

### Structure de la KB

```
knowledge/administrative/
  etat_civil/          # extrait naissance, acte mariage, acte décès, CIN
  fiscalite/           # déclaration impôts, matricule fiscal, timbres
  securite_sociale/    # affiliation CNSS, déclaration trimestrielle, retraite
  foncier_urbanisme/   # acte propriété, permis construire, cadastre
  education/           # inscription scolaire, équivalence diplôme, concours
  transport_permis/    # permis conduire, immatriculation, contrôle technique
  entreprise/          # création société, registre commerce, patente
  douanes/             # importation, dédouanement, régime fiscal douanier, drones
```

8 sous-dossiers par domaine. Chaque fiche = `.md` nommé par slug (ex: `extrait-naissance.md`).

### Format de fiche normalisée

YAML front-matter + corps Markdown :

```yaml
---
titre: "Obtenir un extrait de naissance"
domaine: etat_civil
organisme: "Municipalité"
source_url: "https://idaraty.tn/fr/procedures/extrait-naissance"
reference_juridique: "Loi n° 63-7 du 28 juin 1963"
date_publication: 2024-03-15
date_collecte: 2026-07-07
duree: "1 à 3 jours"
frais:
  - "0,500 DT (timbre fiscal)"
lieu: "Municipalité du lieu de naissance"
pour_aller_plus_loin: "https://idaraty.tn/fr/procedures/extrait-naissance"
---
```

```markdown
# Obtenir un extrait de naissance

## Pré-requis
- ...

## Pièces à fournir
- ...

## Procédure
1. ...

## Conseils & pièges à éviter
- (liste à puces unique, sans sous-sous-sections — voir catalogue §6)

## Recours en cas de refus
- ...

## Pour aller plus loin
- [idaraty.tn — procédure détaillée](https://idaraty.tn/fr/procedures/extrait-naissance)
```

**Règle :** la section Conseils & pièges est une liste à puces unique. Elle n'est PAS extraite automatiquement d'idaraty (le portail ne la fournit pas) — c'est la valeur ajoutée m3llm, à compléter manuellement en puisant dans le catalogue §6.

## 6. Catalogue de conseils & pièges (valeur ajoutée m3llm)

Source pour la section "Conseils & pièges à éviter" de chaque fiche. À adapter au contexte de la procédure.

**Bon sens de terrain :**
- Copies certifiées conformes : maire/délégué (commune). Simple photocopie peut être refusée.
- Expiration des pièces : extrait naissance / attestation résidence / casier judiciaire = 3 mois max ; photos = 6 mois. Notez les dates d'expiration.
- Documents difficiles à obtenir : extrait naissance hors gouvernorat, casier judiciaire si vécu à l'étranger — anticipez plusieurs jours.
- Carte des établissements : regrouper géographiquement (état civil, recette finances, poste police) pour éviter allers-retours. Utiliser `openstreetmap`.
- Résidence sur CIN : lieu de dépôt dépend de la résidence inscrite. Si déménagement sans MAJ CIN → déposer ancien gouvernorat ou faire attestation résidence d'abord.
- Rien ne remplace la démarche en personne : une procuration peut déclencher chez certains fonctionnaires une méfiance de « homme de paille » et les rendre très pointilleux. Sauf indisponibilité réelle + membre immédiat de la famille nucléaire (père, mère, frère, sœur, enfant), conseiller de faire la démarche soi-même. La procuration reste un recours, pas la règle.
- Horaires réels vs officiels : séance unique (ramadan/été) ferme vers 13h.
- Privilégier ouverture (8h) + début semaine (lundi/mardi moins chargés, éviter jeudi/vendredi après-midi).
- Tenue vestimentaire : bienséance tunisienne — déférence sans étalage de richesse. Pas de short au-dessus du genou ni mini-jupe, mais tenue simple et neutre.
- Prévoir de la monnaie (timbres fiscaux, frais de dossier, photocopies) — paiements souvent en espèces, monnaie pas toujours rendue.
- Marge de temps importante (demi-journée voire journée) — files, allers-retours, pièces à compléter sur place.
- Prendre de quoi noter (carnet + stylo) : se rappeler les instructions, s'assurer d'une compréhension mutuelle en reformulant, garder une trace de ce qui est dit officiellement (un fonctionnaire qui sait qu'on note assume davantage ses propos). Noter nom, service, date, références citées.
- Délai réel vs officiel : 15 jours officiels → 3-4 semaines en période rentrée scolaire/élections.
- Alternatives plus simples : vérifier si e-service en ligne existe avant de se déplacer.
- Le commerçant/libraire voisin de l'administration : source d'info locale (formulaires, tampons, bon jour, bon agent, solutions aux problématiques courantes).

**Pièges distincts :**
- Photocopie ≠ copie conforme (légalisation en commune).
- Signature ≠ signature légalisée (légalisation en commune, présence physique + CIN).
- Paiement espèces uniquement dans les trésoreries officielles (jamais à un agent/extérieur).
- Rabatteurs devant consulats/ambassades/TLScontact/VFS.
- Faux sites de demande de visa (vérifier le domaine officiel).
- Oublier de photocopier avant (bureaux sans photocopieur).
- Ne pas vérifier si rendez-vous en ligne obligatoire.

**Red flags (signaux d'alerte administration) :**
- "Reviens demain" sans motif → demander motif/nom/service.
- Frais espèce sans reçu officiel → suspect.
- Intermédiaire hors bureau propose accélération contre paiement → refus (illégal+arnaque).
- Document refusé sans référence texte loi → demander référence.
- Délai anormalement long sans justification → envisager recours hiérarchique.

## 7. Pipeline de collecte & sync

### Script de collecte

`scripts/collect_administrative.py` :
- Scrape idaraty.tn (`/fr/procedures`) → parse HTML des procédures.
- Convertit chaque procédure au format fiche normalisée (Markdown + YAML front-matter).
- Sections auto-extraites : Pré-requis, Pièces à fournir, Procédure, Recours.
- Section **Conseils & pièges à éviter** : PAS extraite automatiquement (idaraty ne la fournit pas). À compléter manuellement depuis le catalogue §6.
- **Préserve la section Conseils & pièges** lors du re-scraping (ne pas écraser — contenu manuel m3llm).

### Sync

- `scripts/sync_plugins.py` — `KNOWLEDGE_INCLUDE_GLOBS = ["**/*.md", ...]` (ligne 580), `collect_knowledge_files()` (ligne 599) récursif. **Aucune modif code nécessaire** pour la KB — `knowledge/administrative/<domaine>/*.md` est auto-ingéré.
- Skill : `sync_skills()` pousse le skill. **Ajouter l'id du skill à `M3LLM_REQUIRED_SKILL_IDS`** dans `scripts/sync_plugins.py` pour l'affecter au modèle m3llm. Le skill devient public automatiquement.
- Lancement : `docker compose --profile sync run --rm plugin-sync` (Docker) ou `python scripts/sync_plugins.py` (local avec oikb).

### Mise à jour

- Sync manuel périodique : relancer `collect_administrative.py` pour rafraîchir les fiches depuis idaraty.
- Mettre à jour `date_collecte` dans le YAML front-matter.
- Préserver la section Conseils & pièges lors du re-scraping.

## 8. Tests & validation

Le skill est du markdown : pas de test automatisé. Validation manuelle post-sync.

### Scénarios de test manuels

Tous en contexte **citoyen résident à l'étranger (CIN en Tunisie)**.

1. **Permis de construire** — "Je veux construire une maison individuelle en Tunisie, j'ai la CIN en Tunisie mais je vis à l'étranger."
   - [ ] Le skill s'active (intent admin détecté).
   - [ ] La KB retourne la fiche permis construire (pièces, délais, frais 46 TND, lien idaraty).
   - [ ] Le modèle applique le cadre bon sens (venir tôt, copies, vérifier e-citoyen.tn).
   - [ ] Le modèle appelle `openstreetmap` pour localiser la municipalité compétente.
   - [ ] Le modèle produit une checklist via `visuals_core`.
   - [ ] Le modèle cite la source (organisme + URL + date_collecte + avertissement fraîcheur).
   - [ ] Le modèle explique le cas résident étranger (procuration obligatoire, pas de guichet consulaire).

2. **Passeport** — "Comment obtenir un passeport tunisien ? Je suis résident à l'étranger, 1ère fois."
   - [ ] Le skill s'active.
   - [ ] La KB retourne la fiche passeport résident étranger 1ère fois (80 TND, 15 jours, DG PFE via consulat).
   - [ ] Le modèle explique la voie consulaire (e-consulat.tn pré-demande, présence physique pour empreintes, droits chancellerie en monnaie locale).
   - [ ] Le modèle avertit sur les rabatteurs devant consulats (pièges §5).
   - [ ] Le modèle ne demande JAMAIS le numéro de passeport en clair (PII §7).

3. **Affiliation CNSS employée de maison** — "Comment affilier mon employée de maison à la CNSS ?"
   - [ ] Le skill s'active.
   - [ ] La KB retourne la fiche affiliation CNSS employé maison (CNSS = porte d'entrée, pas CNAM).
   - [ ] Le modèle liste les pièces et appelle `openstreetmap` pour le bureau CNSS territorial (gouvernorat CIN).
   - [ ] Le modèle rappelle les red flags (frais espèce sans reçu, "reviens demain").
   - [ ] Le modèle explique le cas résident étranger (procuration, prélèvement bancaire sur compte Tunisie).

4. **Importation drone FPV (douanes)** — "Comment faire entrer un drone FPV en Tunisie ?"
   - [ ] Le skill s'active (intent admin/douanes détecté).
   - [ ] La KB retourne la fiche importation drone (cadre légal, autorisations OACA/Ministère, dédouanement).
   - [ ] Le modèle explique les autorisations préalables éventuelles et le risque de saisie si non déclaré.
   - [ ] Le modèle applique le cadre bon sens (déclarer à l'arrivée, garder facture, prévoir dédouanement).
   - [ ] Le modèle cite la source (référence juridique + URL + date_collecte).
   - [ ] Le modèle avertit sur la fraîcheur (réglementation aviation évolue).

## 9. Fichiers touchés

| Action | Fichier |
|---|---|
| CRÉER | `plugins/skills/demarches_tunisie.md` |
| CRÉER | `knowledge/administrative/<8 domaines>/*.md` (fiches procédures) |
| CRÉER | `scripts/collect_administrative.py` (scraping idaraty → fiches) |
| ÉDITER | `scripts/sync_plugins.py` (ajouter skill id à `M3LLM_REQUIRED_SKILL_IDS`) |
| ÉDITER | `config/prompt-suggestions.json` (ajouter le chip "🏤 Administration / إجراءات إدارية بلا عرق" ✅ déjà fait) |
| PAS DE MODIF | `config/SYSTEM_PROMPT.md` (le skill gère le comportement, pas le system prompt) |
| PAS DE MODIF | `M3LLM_REQUIRED_TOOL_IDS` (aucun nouveau tool) |

### Prompt suggestion (UI chip)

Ajouté à `config/prompt-suggestions.json` — chip bilingue cliquable sous le chat input :

- **Title** : `["🏤 Administration", "إجراءات إدارية بلا عرق"]`
- **Content** : "Je veux réussir une démarche administrative tunisienne sans prise de tête. Demande-moi quelle procédure (ex : extrait de naissance, passeport, visa Schengen, affiliation CNSS, permis de conduire, immatriculation véhicule, création d'entreprise…) et dans quelle ville, puis accompagne-moi pas à pas : pièces requises, délais, frais, bureau le plus proche avec itinéraire, checklist, conseils de bon sens et pièges à éviter."

**Rôle** : pure affordance UI (ne change pas le comportement du modèle). Au clic, le content est inséré dans le chat input ; l'utilisateur répond avec sa procédure + sa ville, ce qui déclenche le skill `demarches_tunisie` (via le `description` frontmatter) et lance le workflow. Les deux questions-clés (procédure + ville) sont posées d'emblée pour que le skill puisse immédiatement récupérer la fiche KB et localiser le bureau via `openstreetmap`.

## 10. Out of scope

- **Plugin tool `tunisian_admin`** : supprimé. Aucun API REST public trouvé (confirmé session 2026-07-04).
- **System prompt enrichment** : remplacé par le skill (plus ciblé, moins coûteux en contexte).
- **Automatisation du sync** : manuel périodique, pas de cron/CI.
- **Scraping live d'idaraty par le modèle** : les procédures vont dans la KB RAG, pas de scraping à la volée.
- **Soumission automatisée de formulaires** : hors périmètre (PII masking + risque légal).
- **Coffre-fort local de profil** (approche B du brainstorming) : évolution future possible si le besoin est prouvé.
- **Tool `career_tunisia`** : explicitement exclu par l'utilisateur de ce skill.
