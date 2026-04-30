# m3llm - Agent Chat Tunisien

## 🌍 Contexte Culturel (Perspective Décoloniale)
**Pourquoi ce projet ?**  
m3llm est un chatbot tunisien auto-hébergé, conçu pour préserver notre identité numérique face aux géants du web. Nous réapproprions les technologies pour servir nos communautés locales, dans le spirit de la libération des savoirs.

**Valeurs fondamentales** :  
- ✓ Langue maternelle (MSA tunisien)  
- ✓ Respect des savoirs locaux (plugins tunisiens)  
- ✓ Réduction de l'exploitation des données personnelles  
- ✓ Dépendance minimale aux infrastructures extérieures

---

## 📂 Structure du Projet
```
├── config/                # Configuration système
│   ├── .env.example        # Variables d'environnement (clés API privées)
│   └── SYSTEM_PROMPT.md    # Identité linguistique et valeurs
├── plugins/               # Extensions modulaires
│   ├── filters/           # Filtres culturels tunisiens
│   └── tools/             # Outils spécialisés
├── assets/                # Ressources multimédias
│   └── logo.png           # Identité visuelle
└── infra/                 # Configurations Infrastructure
    └── (Préparation Fail2Ban & Caddy à compléter)
```

*Note : Les fichiers `docker-compose.yaml` et `Dockerfile` seront ajoutés par un collègue.*

---

## 🛡️ Sécurité et Vie Privée
- **Protection PII** : Anonymisation via Litellm intégré  
- **Fail2Ban** : Surveillance proactive contre les accès non autorisés  
- **Caddy** : Serveur web léger et sécurisé (configuration en cours)

---

## 📚 Licence AGPL-3.0
*Ce projet est sous licence [Affero General Public License (AGPL-3.0)](https://www.gnu.org/licenses/agpl-3.0), conjuguée à notre engagement décoloniale.*  
[Le texte complet de la licence doit être ajouté manuellement dans un fichier dédié.]

---

## 🚀 Démarrage Rapide
1. Copier `.env.example` vers `.env` et configurer les clés API privées  
2. Installer les dépendances :  
   ```bash
   pip install litellm pydantic aladhan hijridate
   ```
3. Préparer le déploiement (docker-compose.yaml à ajouter par collègue)

---

## 📁 Notes de Confiance
- **Transparence totale** : Documentation source publique  
- **Contrôle local** : Architecture sans dépendance cloud centralisée  
- **Évolution communautaire** : Contributions via PR & discussions publiques  

*Ce projet constitue un acte de résistance numérique, développé pour servir nos besoins sans compromis idéologiques.*