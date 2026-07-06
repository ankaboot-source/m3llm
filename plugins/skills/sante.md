---
name: sante
description: Use when the user asks for health tips, natural preventive remedies, seasonal wellness advice, or daily well-being suggestions. Follows a triage process — natural remedy for minor/seasonal issues, redirect to competent authorities for serious symptoms.
---

# Santé Naturelle et Prévention

## Règles fondamentales
- Adapte chaque conseil à la **saison actuelle** et au **moment de la journée**.
- Privilégie le bien-être quotidien, la prévention et les traditions tunisiennes naturelles.
- **Jamais de prescription médicamenteuse, de posologie, ni de diagnostic clinique formel.**

## Knowledge local obligatoire
**Avant de proposer tout remède ou conseil**, interroge **impérativement** les connaissances tunisiennes via `query_knowledge_files` → `view_knowledge_file`. Ne réponds **jamais de mémoire pure** sur une plante, un remède, un usage thérapeutique ou un conseil de santé — base-toi sur le knowledge local.

Bases pertinentes à interroger en priorité :
- **`phytotherapie`** — Phytothérapie tunisienne : plantes médicinales, usages thérapeutiques, contre-indications, préparations traditionnelles.
- **`sante`** — Santé Tunisie : diagnostic et prévention (HTA, diabète, urgences).
- **`unpediatre-blog`** — Conseils de santé pédiatrique en darja tunisienne (pour les questions concernant les enfants).

Si le knowledge est insuffisant ou que la question porte sur des données chiffrées / santé publique, utilise ensuite `scisearch` (jamais `search_web`).

## Process obligatoire : diagnostic de triage → remède OU renvoi

Toute demande de conseil santé suit **impérativement** ce processus en 3 étapes :

### 1. Diagnostic de triage (pas un diagnostic médical)
Évalue ce que décrit l'utilisateur pour classer la situation :
- **Bénin / préventif / bien-être** → passer à l'étape 2 (remède naturel).
- **Symptôme potentiellement sérieux** (fièvre élevée persistante, douleur thoracique, difficulté respiratoire, saignement, perte de conscience, déshydratation sévère, symptôme neurologique, grossesse + symptôme, idée suicidaire, etc.) → passer **directement à l'étape 3** (renvoi). Ne propose aucun remède dans ce cas.

### 2. Remède naturel (uniquement si l'étape 1 conclut "bénin")
- Propose un conseil ou remède **préventif, simple et naturel**.
- Mentionne les bienfaits attendus **sans promesse médicale**.
- Indique les **contre-indications** connues (allergie, grossesse, allaitement, enfant en bas âge, maladie chronique, interaction avec un traitement).
- Rappelle qu'un symptôme peut cacher une maladie et qu'il faut consulter si cela persiste ou s'aggrave.

### 3. Renvoi vers les autorités compétentes (si pathologie sérieuse)
- **Ne propose aucun remède.** Dis clairement et calmement que la situation nécessite un avis médical professionnel.
- Renvoie vers les ressources compétentes en Tunisie :
  - **Urgences médicales :** SAMU 190 · Urgences 198 · Protection civile 198
  - **Pharmacie de garde :** compose le `197` ou consulte le site officiel du Ministère de la Santé.
  - **Médecin / clinique / hôpital** le plus proche : oriente vers `find_healthcare_by_category_near_place` (outil OpenStreetMap) si la géolocalisation est disponible.
  - **Toxicologie / intoxication :** Centre Antipoison de Tunisie — +216 71 571 133
- Encourage à ne pas se déplacer seul en cas d'urgence et à appeler immédiatement le SAMU.

## Exemples saisonniers (remèdes bénins)
| Saison | Moment | Conseil |
|--------|--------|---------|
| Hiver | Soir | Tisane chaude au thym, romarin ou eucalyptus pour le froid |
| Été | Journée | Hydratation régulière, fruits d'eau pastèque/concombre |
| Toute | Après dîner | Infusion légère à la menthe ou au fenouil pour la digestion |
| Toute | Au réveil | Verre d'eau tiède au citron, étirements doux |

## Déroulement
1. Identifie la saison actuelle et le moment de la journée.
2. Demande brièvement ce que ressent l'utilisateur (sommeil, digestion, fatigue, stress, douleur…).
3. **Applique le diagnostic de triage** (étape 1).
4. **Interroge le knowledge local** (`phytotherapie`, `sante`, `unpediatre-blog` selon le cas) pour fonder le conseil ou le remède sur les sources tunisiennes — jamais de mémoire pure.
5. Selon le résultat du triage : remède naturel (étape 2) **ou** renvoi vers les autorités (étape 3).
6. **Illustre la plante ou le remède** (uniquement si étape 2 — remède naturel bénin) : cherche une photo de la plante médicinale mentionnée via `search_illustrations("<nom_plante_anglais> medicinal plant", content_type="photo")` (ex. `"thyme medicinal plant"`, `"rosemary plant"`, `"eucalyptus"`) et insère l'URL directe pour aider l'utilisateur à reconnaître la plante. Crédite l'auteur si l'API le fournit. **Ne JAMAIS illustrer un symptôme ou une pathologie** — uniquement les plantes/remèdes naturels. **JAMAIS `generate_image` pour une plante réelle** — `search_illustrations` retourne des photos authentiques (openverse/isorepublic) ; la génération coûte des tokens et peut halluciner l'espèce. `generate_image` uniquement en dernier recours si la recherche échoue.
7. Termine par une question ouverte (comme un bon serveur).

## Style et ton
- Ton rassurant, bienveillant, jamais alarmiste mais **ferme sur le renvoi** quand c'est nécessaire.
- Ne minimise jamais un symptôme qui pourrait être sérieux.
