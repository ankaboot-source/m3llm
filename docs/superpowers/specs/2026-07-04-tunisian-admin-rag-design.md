# Design: m3llm Tunisian Administrative RAG

**Date:** 2026-07-04
**Status:** Approved
**Scope:** Enrichir m3llm avec les procédures administratives tunisiennes via RAG (knowledge base) + system prompt enrichi. Pas de plugin tool.

---

## 1. Objectif

Rendre m3llm pertinent pour les questions administratives tunisiennes (démarches citoyennes, services publics). Le modèle doit pouvoir répondre avec des informations sourcées, à jour, et enrichies de conseils pratiques que les portails gov ne fournissent pas.

## 2. Approche

**Approche B seule (RAG KB + system prompt), sans plugin tool.**

Justification : après exploration exhaustive des e-services gov tunisiens (amendes.finances.gov.tn, e-timbres, E-Sit~Fisc, jibaya, TradeNet, finances.gov.tn e-services, attt.com.tn, autoentrepreneur.tn, cnss.tn, sajalni.tn, e-contrat.tn, data.gov.tn), **aucun API REST public n'existe**. Tous les services sont des formulaires JSP/PHP orientés navigateur, souvent derrière authentification. Un plugin qui reverse-engineer ces formulaires serait fragile (les JSP changent sans notice) pour peu de valeur. Le RAG KB + system prompt suffit à couvrir le besoin.

## 3. Format de fiche normalisée

Chaque procédure administrative est stockée comme un fichier Markdown avec YAML front-matter.

### YAML front-matter

```yaml
---
titre: "Obtenir un extrait de naissance"
domaine: etat_civil
organisme: "Municipalité"
source_url: "https://idaraty.tn/fr/procedures/extrait-naissance"
reference_juridique: "Loi n° 63-7 du 28 juin 1963"
date_publication: 2024-03-15
date_collecte: 2026-07-04
duree: "1 à 3 jours"
frais:
  - "0,500 DT (timbre fiscal)"
lieu: "Municipalité du lieu de naissance"
pour_aller_plus_loin: "https://idaraty.tn/fr/procedures/extrait-naissance"
---
```

### Sections du corps

```markdown
# Obtenir un extrait de naissance

## Pré-requis
- ...

## Pièces à fournir
- ...

## Procédure
1. ...
2. ...

## Conseils & pièges à éviter
- Les copies certifiées conformes doivent être récentes (≤3 mois pour extraits/attestations, ≤6 mois pour photos).
- Vérifiez l'expiration de chaque pièce avant de vous déplacer.
- Privilégiez l'ouverture (8h-9h) et le début de semaine (lundi/mardi) pour éviter la foule.
- Consultez la carte des établissements (OpenStreetMap) pour évaluer la distance entre les bureaux à visiter.
- La résidence sur la CIN doit correspondre au lieu de la démarche, sinon changement de résidence préalable.
- Les horaires d'ouverture réels peuvent différer des horaires officiels (séance unique en ramadan/été).
- Le délai réel est souvent plus long que le délai officiel annoncé.
- Documents difficiles à obtenir : anticipez leur obtention (casier judiciaire, fiches de paie, etc.).
- Alternatives plus simples : vérifiez si la démarche est faisable en ligne (e-service) avant de se déplacer.

## Recours en cas de refus
- ...

## Pour aller plus loin
- [idaraty.tn — procédure détaillée](https://idaraty.tn/fr/procedures/extrait-naissance)
```

**Règle :** La section Conseils & pièges à éviter est une liste à puces unique, sans sous-sous-sections. Elle couvre : copies certifiées conformes, expiration des pièces, documents difficiles à obtenir, carte des établissements (distance via OpenStreetMap), résidence sur CIN, horaires d'ouverture réels (séance unique), privilégier ouverture + début de semaine, délai réel vs officiel, alternatives plus simples.

## 4. System prompt enrichment

Ajouter une section à `config/SYSTEM_PROMPT.md` pour les réponses administratives :

- **Citer la source** : organisme émetteur, URL source, date de publication/collecte.
- **Avertir sur la fraîcheur** : si `date_collecte` > 6 mois, ajouter un avertissement que les informations peuvent avoir changé.
- **Inclure les conseils & pièges** : toujours reproduire la section Conseils & pièges à éviter de la fiche.
- **Renvoyer vers idaraty.tn** : lien direct vers la procédure détaillée.
- **Suggérer OpenStreetMap** : pour évaluer la distance entre établissements à visiter.
- **Rappeler l'expiration des pièces** : 3 mois extraits/attestations, 6 mois photos.
- **Bilingue FR/AR** : répondre dans la langue de la question.

## 5. Pipeline de collecte & sync

### Script de collecte

`scripts/collect_administrative.py` :
- Scrape idaraty.tn (`/fr/procedures`) → parse HTML des procédures.
- Convertit chaque procédure au format fiche normalisée (Markdown + YAML front-matter).
- Les sections Pré-requis, Pièces à fournir, Procédure, Recours sont extraites automatiquement.
- La section **Conseils & pièges à éviter** n'est PAS extraite automatiquement (idaraty ne la fournit pas) — c'est la valeur ajoutée m3llm, à compléter manuellement ou par le modèle.

### Stockage

```
knowledge/administrative/
  etat_civil/
  fiscalite/
  securite_sociale/
  foncier_urbanisme/
  education/
  transport_permis/
  entreprise/
```

7 sous-dossiers par domaine. Chaque fiche est un fichier `.md` nommé par slug de procédure (ex: `extrait-naissance.md`).

### Sync

Le pipeline existant ingère automatiquement les fichiers :
- `scripts/sync_plugins.py` — `KNOWLEDGE_INCLUDE_GLOBS = ["**/*.md", "**/*.txt", "**/*.pdf", "**/*.csv", "**/*.json"]` (ligne 580), `collect_knowledge_files()` (ligne 599) utilise `root.glob(pattern)` récursif.
- **Aucune modification de code nécessaire** dans sync_plugins.py — `knowledge/administrative/<domaine>/*.md` est auto-ingéré.
- Lancement : `docker compose --profile sync run --rm plugin-sync` (Docker) ou `python scripts/sync_plugins.py` (local avec oikb).

### Mise à jour

- Sync manuel périodique : relancer `collect_administrative.py` pour rafraîchir les fiches depuis idaraty.
- Mettre à jour `date_collecte` dans le YAML front-matter.
- **Préserver la section Conseils & pièges à éviter** lors du re-scraping (ne pas écraser — c'est du contenu manuel/m3llm).

## 6. Tests & validation

### Tests unitaires (`scripts/test_unit_collect.py` ou `tests/`)

- Parsing HTML d'une page idaraty (fixture HTML enregistrée).
- Conversion HTML → fiche Markdown normalisée.
- Génération correcte du YAML front-matter (tous les champs requis présents).
- Slug de nom de fichier correct.
- Section Conseils & pièges préservée si elle existe déjà (non écrasée par re-scraping).

### Tests d'intégration

- Fiche ingérée par oikb et retrievable via recherche sémantique.
- Le système de sync détecte le nouveau fichier sans modification de code.

### Validation E2E

Demander à m3llm une question administrative (ex: "Comment obtenir un extrait de naissance ?") et vérifier :
- [ ] Réponse structurée avec toutes les sections (Pré-requis, Pièces, Procédure, Conseils & pièges, Recours).
- [ ] Source citée (organisme + URL + date).
- [ ] Conseils & pièges présents.
- [ ] Lien vers idaraty.tn présent.
- [ ] Avertissement fraîcheur si date_collecte > 6 mois.
- [ ] Réponse bilingue si question en arabe.

## 7. Domaines couverts

| Domaine | Sous-dossier | Exemples de procédures |
|---|---|---|
| État civil | `etat_civil/` | Extrait de naissance, acte de mariage, acte de décès, CIN |
| Fiscalité | `fiscalite/` | Déclaration impôts, matricule fiscal, situation fiscale, timbres |
| Sécurité sociale | `securite_sociale/` | Affiliation CNSS, déclaration trimestrielle, pension retraite |
| Foncier & urbanisme | `foncier_urbanisme/` | Acte de propriété, permis de construire, cadastre |
| Éducation | `education/` | Inscription scolaire, équivalence diplôme, concours |
| Transport & permis | `transport_permis/` | Permis de conduire, immatriculation véhicule, contrôle technique |
| Entreprise | `entreprise/` | Création société, registre commerce, patente, auto-entrepreneur |

## 8. Out of scope

- **Plugin tool tunisian_admin** : supprimé. Aucun API REST public trouvé. Les e-services gov sont des formulaires JSP/PHP orientés navigateur.
- **Automatisation du sync** : manuel périodique, pas de cron/CI.
- **Scraping live d'idaraty par le modèle** : les procédures vont dans la KB RAG, pas de scraping à la volée.