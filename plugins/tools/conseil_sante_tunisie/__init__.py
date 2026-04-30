"""
Conseil Santé Tunisie - Diagnostic et Prévention de 1er niveau
Author: Badreddine
Description: Conseils de santé pour la Tunisie - diagnostic prévention 1er niveau avec phytothérapie
Requirements: requests
Version: 1.0.0
"""

import json
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class Tools:
    def __init__(self):
        self.valves = self.Valves()
    
    class Valves(BaseModel):
        language: str = Field(default="tn", description="Langue: tn (dialecte tunisien), fr (français)")
        disclaimer_enabled: bool = Field(default=True, description="Afficher disclaimer médical")
    
    def _get_disclaimer(self) -> str:
        if self.valves.disclaimer_enabled:
            return """
**DENI MEDICAL IMPORTANT:**

- Ces informations sont donnees a **titre indicatif uniquement**
- Elles **ne remplacent pas** un avis medical professionnel
- En cas de doute, consultez un medecin ou allez aux urgences
- Pour les urgences vitales: appelez le **190** (SAMU)
"""
        return ""
    
    def _tn_result(self, text: str) -> str:
        return f"{text}\n{self._get_disclaimer()}"
    
    async def evaluer_symptomes(self, symptomes: str = "", age: str = "", historique: str = "") -> str:
        if not symptomes:
            return self._tn_result("Veuillez decrire vos symptomes")
        
        symptomes_lower = symptomes.lower()
        conseils = []
        niveau = "info"
        
        if any(s in symptomes_lower for s in ["douleur thoracique", "ghalb", "chest pain"]):
            niveau = "urgent"
            conseils.append("!!! URGENCE Douleur thoracique peut etre grave - consultez immediatement")
        
        if any(s in symptomes_lower for s in ["tete", "ras", "headache"]):
            niveau = "watch"
            conseils.append("Mal a la tete: Reposez-vous, buvez de l'eau")
        
        if any(s in symptomes_lower for s in ["fatigue", "mkel", "tired"]):
            niveau = "info"
            conseils.append("Fatigue: Repos, alimentation equilibree")
        
        if any(s in symptomes_lower for s in ["toux", "kouk", "cough"]):
            niveau = "info"
            conseils.append("Toux: Thym en infusion (2-3 tasses/jour), miel")
        
        if any(s in symptomes_lower for s in ["fievre", "humma", "fever"]):
            niveau = "watch"
            conseils.append("Fievre: Buvez beaucoup d'eau, paracétamol si necessaire")
        
        result = self._format_result(symptomes, niveau, conseils)
        return self._tn_result(result) if niveau != "urgent" else result

    def _format_result(self, symptomes: str, niveau: str, conseils: List[str]) -> str:
        title = {"info": "Conseil", "watch": "Attention", "urgent": "URGENCE"}.get(niveau, "Conseil")
        
        body = f"## {title} pour: {symptomes}\n\n### Conseils:\n"
        for c in conseils:
            body += f"- {c}\n"
        
        if niveau == "urgent":
            body += "\n### Action requise:\nContactez immediatement un medecin ou appelez le 190\n"
        
        return body
    
    async def conseils_prevention(self, pathologie: str = "") -> str:
        if not pathologie:
            return self._tn_result("Veuillez specifier une pathologie")
        
        patho_lower = pathologie.lower()
        conseils = []
        
        if "diab" in patho_lower:
            conseils = [
                "Regime mediterraneen: legumes, fruits, huile d'olive",
                "Activite physique: 30 min/jour de marche",
                "Controle glycemie: 2x/an minimum",
                "Phytotherapie: figues sechees, olivier (feuilles)",
                "Poids: eviter sucre raffine, pain blanc"
            ]
        elif "hypert" in patho_lower or "tension" in patho_lower:
            conseils = [
                "Sel: reduire a <5g/jour",
                "Poids: BMI < 25",
                "Activite: 30 min marche quotidienne",
                "Phytotherapie: ail, thym, feuilles d'olivier",
                "Alcool: limiter, eviter"
            ]
        elif "coeur" in patho_lower or "cardio" in patho_lower:
            conseils = [
                "Regime mediterraneen",
                "Activite physique reguliere",
                "Controle tension et glycemie",
                "Arret du tabac",
                "Poids sante"
            ]
        elif "depress" in patho_lower:
            conseils = [
                "Parler a un proche",
                "Activite physique legere",
                "Routine de sommeil reguliere",
                "Limiter reseaux sociaux",
                "Consulter si > 2 semaines"
            ]
        else:
            conseils = [
                "Alimentation equilibree mediterraneenne",
                "Activite physique reguliere",
                "Sommeil suffisant",
                "Avoir des contacts sociaux"
            ]
        
        body = f"## Prevention: {pathologie.upper()}\n\n### Conseils generaux:\n"
        for c in conseils:
            body += f"- {c}\n"
        
        body += "\n### Sources:\n- Guide INEAS 2021\n- WHO Prevention\n- Medecine traditionnelle Tunisia\n"
        return self._tn_result(body)
    
    async def chercher_plante(self, plante: str = "", usage: str = "") -> str:
        if not plante:
            return self._tn_result("Veuillez specifier un nom de plante")
        
        plante_lower = plante.lower()
        infos = {}
        
        if "thym" in plante_lower:
            infos = {
                "nom": "Thym (Zaa'ta / Tim)",
                "famille": "Lamiacees",
                "proprietes": "Antibacterien, Antitussif, Digestif, Antiseptique",
                "usages": "Tisane: 2-3 tasses/jour, Gargarisme, Inhalation",
                "posologie": "1-2g thym seche pour 200ml eau bouillante",
                "precautions": "Eviter si enceinte, ne pas depasser 3 semaines"
            }
        elif "romarin" in plante_lower:
            infos = {
                "nom": "Romarin (Klil / اكليل الجبل)",
                "famille": "Lamiacees",
                "proprietes": "Stimulant circulatoire, Digestif, Tonique, Memoire",
                "usages": "Infusion: 1-2 tasses/jour, Massage, Bain",
                "posologie": "5g feuilles pour 250ml eau",
                "precautions": "Hypertendus: verifier avec medecin"
            }
        elif "oliv" in plante_lower:
            infos = {
                "nom": "Olivier (Zitoun / زيتون)",
                "famille": "Oleacees",
                "proprietes": "Antihypertensif leger, Antioxidant, Protecteur cardiaque",
                "usages": "Feuilles en infusion, Huiile d'olive extra vierge",
                "posologie": "10g feuilles pour 500ml eau",
                "precautions": "Peut baisse tension - surveiller"
            }
        else:
            infos = {
                "nom": plante.title(),
                "note": "Plante non cataloguee dans notre base",
                "conseil": "Consulter herboriste ou pharmacien"
            }
        
        body = f"## Plante: {infos.get('nom', plante)}\n\n"
        for k, v in infos.items():
            if k != "nom":
                body += f"**{k.title()}:** {v}\n"
        
        body += "\n### Sources:\n- Guide CITET Plantes medicinales\n- Revue Phytotherapie TN (APAM)\n- FAO Filière PAM Tunisia\n"
        return self._tn_result(body)
    
    async def quand_consulter(self, symptomes: str = "") -> str:
        if not symptomes:
            return self._tn_result("Veuillez decrire vos symptomes")
        
        symptomes_lower = symptomes.lower()
        
        urgent = any(s in symptomes_lower for s in ["douleur thoracique", "ghalb", "chest pain", "difficulté respirer", "nefes", "hemorragie", "taf", "perte connaissance"])
        watch = any(s in symptomes_lower for s in ["fievre haute", "humma jayyida", "vomissements", "qai", "douleur abdominale"])
        
        if urgent:
            result = """!!! URGENCE - Consultation immediate!

Appelez le 190 (SAMU) ouendez-vous aux urgences

Ces symptomes necessitent une attention medicale immediate.

En attendant:
- Repos
- Hydratation (eau)
- Eviter automedication
"""
        elif watch:
            result = """Attention - Consultation recommandee aujourd'hui

Veuillez consulter un medecin rapidement

Si les symptomes s'aggravent, appelez le 190.

En attendant:
- Repos
- Hydratation
- Observer evolution
"""
        else:
            result = """Information - Surveillance

Conseils:
- Observez l'evolution pendant 24-48h
- Si aggrave appelez 190
- Consulta mta3 ibenmek si doute

En attendant:
- Repos
- Hydratation (eau)
- Eviter automedication
"""
        
        return self._tn_result(result)
    
    async def numeros_urgences(self) -> str:
        return """## Numeros d'Urgence en Tunisie

| Service | Numero | Description |
|---------|--------|------------|
| SAMU | **190** | Urgences medicales |
| Police | **197** | Police |
| Protection civile | **198** | Incendies, accidents |
| Centre antipoison | 71 393 527 | Tunis |

### Conseils:
- Gardez ces numeros bien en vue
- Donnez l'adresse exacte
- Restez calme et precis
- Ayez vos documents medicaux

### Hopitaux principaux:
- Charles Nicolle, Tunis
- La Rabta, Tunis  
- Hedi Chaker, Sfax
- Fattouma Bourguiba, Monastir
""" + self._get_disclaimer()


class Meta:
    name = "Conseil Santé Tunisie"
    description = "Conseils de santé pour la Tunisie - diagnostic prevention 1er niveau avec phytotherapie tunisienne"
    icon_url = "https://cdn-icons-png.flaticon.com/512/2966/2966333.png"
    category = "health"