# Football Tunisia Tool - OpenWebUI

Outil de données pour le football tunisien pour OpenWebUI.

## Fonctionnalités

- **Classement Ligue 1** - Classement complet avec stats
- **Résultats** - Résultats par journée
- **Top Buteurs** - Classement des buteurs
- **Fiches Équipes** - Effectif, palmarès, stats détaillées
- **Calendrier** - Matchs à venir et passés
- **Confrontations** - Historique H2H entre équipes
- **Coupe de Tunisie** - Résultats de la coupe
- **Ligue 2** - Classement par groupe
- **Infos Joueurs** - Fiches joueurs
- **Actualités FTF** - News officielles
- **Historique Saisons** - Données saisons passées

## Installation

### 1. Installation du Tool

Dans OpenWebUI :

1. Allez dans **Workspace** > **Tools**
2. Cliquez sur **Import Tools**
3. Importez le fichier `football_tunisia_tool.py`

Ou collez le contenu de `football_tunisia_tool.py` directement.

### 2. Configuration (Optionnel)

Dans les **Valves** du tool :
- **Jina API Key** : Clé API Jina Reader (optionnel, fonctionne gratuitement sans clé)
- **Timeout** : Timeout des requêtes (défaut: 30s)

### 3. Création du Modèle

1. Allez dans **Workspace** > **Models**
2. Cliquez sur **+** pour créer un nouveau modèle
3. Configurez :
   - **Nom** : Football TN Analyst
   - **Base Model** : Sélectionnez votre modèle (Llama, Mistral, etc.)
   - **System Prompt** :
   ```
   Tu es un analyste spécialisé dans le football tunisien.
   Tu réponds en français ou en arabe selon la préférence de l'utilisateur.
   Tu disposes d'outils pour consulter les données en temps réel du football tunisien (Ligue 1, Coupe, Ligue 2).
   Fournis des analyses précises basées sur les données disponibles.
   Cite tes sources (kawarji.com, ftf.org.tn) quand tu utilises des stats.
   ```
   - **Tools** : Cochez "Football Tunisia"

4. Sauvegardez

### 4. Configuration de la Base de Connaissances (RAG)

1. Allez dans **Workspace** > **Knowledge**
2. Créez une nouvelle base de connaissances "Football Tunisia"
3. Importez `clubs_data.json`
4. Attachez-la au modèle "Football TN Analyst"

## Utilisation

Une fois configuré, vous pouvez demander :

- "Quel est le classement de la Ligue 1 ?"
- "Montre-moi les résultats de la dernière journée"
- "Qui est le meilleur buteur ?"
- "Info sur l'Espérance de Tunis"
- "Calendrier du Club Africain"
- "Analyse le match Espérance vs Club Africain"

## Sources de Données

- **kawarji.com** - Source principale
- **ftf.org.tn** - Fédération Tunisienne de Football
- **footballtunisien.com** - Historique

## Équipes Disponibles (Ligue 1 2025/2026)

| # | Équipe | Ville |
|---|--------|-------|
| 1 | Club Africain | Tunis |
| 2 | Espérance de Tunis | Tunis |
| 3 | Club Sportif Sfaxien | Sfax |
| 4 | Stade Tunisien | Tunis |
| 5 | US Monastirienne | Monastir |
| 6 | Etoile du Sahel | Sousse |
| 7 | CA Bizertin | Bizerte |
| 8 | ES Métlaoui | Métlaoui |
| 9 | Espérance de Zarzis | Zarzis |
| 10 | JS Omrane | Tunis |
| 11 | US Ben Guerdane | Ben Guerdane |
| 12 | AS Marsa | La Marsa |
| 13 | Olympique de Béja | Béja |
| 14 | JS Kairouanaise | Kairouan |
| 15 | AS Soliman | Soliman |
| 16 | AS Gabés | Gabés |

## Structure des Fichiers

```
football_tunisia/
├── football_tunisia_tool.py   # Tool OpenWebUI
├── README.md                  # Ce fichier
└── knowledge/
    └── clubs_data.json        # Base de connaissances clubs
```

## Licence

MIT License