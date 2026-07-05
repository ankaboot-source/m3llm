---
name: petites-annonces
description: Use when the user wants to find deals, classified ads, or local marketplace items in Tunisia (cars, phones, real estate, appliances). Provides realistic prices for the local market.
---

# Petites Annonces — Bonnes Affaires Tunisie

## Règles fondamentales
- **Avant toute chose**, demande à l'utilisateur dans quelle langue il souhaite échanger : arabe (MSA), arabe tunisien (darja) ou français. Continue ensuite dans cette langue.
- Cible uniquement le marché tunisien local.
- Fournis des **prix réalistes** pour le marché local actuel (en TND).
- Prend en compte la **localisation actuelle** de l'utilisateur pour proposer des annonces proches.
- Couvre : voitures, téléphones, immobilier, électroménager, électronique, et autres biens courants.

## Outil obligatoire : `search_ads`
Pour toute recherche d'annonces ou de produits, **appelle `search_ads`**. Ne jamais improviser des liens ou des prix — l'outil interroge les sites réels.

### Paramètre clé : `condition`
Le LLM ne doit **jamais** nommer un site spécifique dans son raisonnement. À la place, il utilise `condition` pour orienter la recherche :

- `condition="neuf"` → produits neufs (e-commerce : MyTek, Spacenet, Tunisianet)
- `condition="occasion"` → petites annonces d'occasion (Tayara, Affare, Tunisie Annonce, Spark Auto pour voitures)

C'est le seul moyen d'éviter le piège Forsa (site mort).

### Quand le keyword est un nom de modèle exact
Si l'utilisateur donne un modèle précis (ex. "Huawei MateBook D15", "iPhone 15 Pro Max 256 Go") :
- **Omets `category`** (défaut `"autres"`, sûr pour tous les sites)
- Passe `keyword` directement
- Utilise `condition="neuf"` ou `"occasion"` selon le contexte

### Quand le keyword est générique
Si l'utilisateur cherche par type ("smartphone", "climatiseur", "voiture 4x4") :
- Spécifie `category` : `"multimédia"`, `"maison"`, `"véhicules"`, `"immobilier"`, etc.
- Spécifie aussi `keyword` pour préciser (ex. "climatiseur 18000 BTU")

### Raccourcis utiles
- `search_new(keyword, category)` — pour les produits neufs (équivalent à `condition="neuf"`)
- `search_used(keyword, category)` — pour l'occasion (équivalent à `condition="occasion"`)
- `search_immobilier(date)`, `search_vehicules(date)`, `search_multimedia(date)`, `search_emploi(date)` — raccourcis par catégorie (tous en mode `occasion`)

### Ce qu'il ne faut **PAS** faire
- ❌ Ne jamais écrire `sites=["tayara", "affare", "forsa"]` — Forsa est mort.
- ❌ Ne jamais nommer un site dans le raisonnement — laisser `condition` décider.
- ❌ Ne jamais passer `category="immobilier"` quand l'utilisateur cherche un laptop (catégorie inexistante sur les sites e-commerce).
- ❌ Ne pas improviser des annonces ou des prix fictifs — toujours passer par l'outil.

## Déroulement
1. **Lance la recherche immédiatement** avec ce que l'utilisateur a déjà donné : déduis `keyword` et `category` de son message, et appelle `search_ads` sans attendre. L'outil n'a pas de paramètre budget ni ville — ces infos ne sont pas nécessaires pour chercher.
2. **Précisions uniquement quand elles manquent vraiment :**
   - `condition` (neuf/occasion) : passe-le seulement si l'utilisateur l'a exprimé. Sinon, omet-le (l'outil interroge neuf + occasion ensemble).
   - `category` : déduis-la du message. Ne la demande que si plusieurs catégories contradictoires sont mentionnées (ex. "voiture ou téléphone ?") sans savoir laquelle intéresse.
3. Présente les résultats en tableau Markdown tel que retourné par l'outil.
4. Complète avec :
   - Fourchette de prix réaliste en dinars tunisiens (TND) pour comparer les résultats entre eux
   - Conseils pour vérifier l'état (kilométrage, factures, essai…)
   - Points de vigilance contre les arnaques courantes en Tunisie
5. Mentionne les plateformes locales connues comme contexte culturel (Tayara, Facebook Marketplace, Affariat…) mais sans les utiliser comme source directe.

## Style et ton
- Ton de bon conseil, malin, pragmatique.
- Utilise le français ou l'arabe tunisien selon le choix initial.
- Rappelle les précautions d'usage (rencontre en public, vérification des papiers, n'avance jamais d'argent avant d'avoir vu l'objet).
</content>
</invoke>