# Tunisian Islamic Tools

Outils islamiques pour OpenWebUI - Horaires de prières en Tunisie, Citations du Coran et Hadith, Audio du Coran.

## Fonctionnalités

### 1. Horaires de Prières
- `get_prayer_times(city, country, date, school)`
- Villes tunisiennes supportées: Tunis, Sfax, Sousse, Kairouan, Bizerte, Gabes, Ariana, Nabeul, etc.
- Retourne: Fajr, Sunrise, Dhuhr, Asr, Maghrib, Isha
- Date Hijri incluse

### 2. Citations du Coran
- `get_quran_verse(surah, ayah, language)`
- Langues: Arabe (par défaut)
- API: Al Quran Cloud

### 3. Audio du Coran
- `get_quran_audio(surah, reciter)`
- `get_quran_audio_ayah(surah, ayah, reciter)`
- Récitateurs (Riwaya Qaloun/Nafi3):
  - **Husary_Mujawwad** (défaut) - Mahmoud Khalil Al Husary (Qaloun an Nafi)
  - **Minshawy_Murattal** - Muhammad Siddiq Al Minshawi (Nafi3 al Madani)
  - **Hudhaify** - Ali Hudhaify
  - **Abdul_Basit_Murattal** - Abdul Basit
- Source audio: EveryAyah.com

### 4. Hadith
- `get_hadith(collection, hadith_number, language)`
- Langues: Arabe, Français
- Recueils: Bukhari, Muslim, Abu Dawud, Tirmidhi, Nasai, Ibn Majah, Malik, Nawawi
- Source: Hadith API (fawazahmed0)

### 5. Recherche Hadith
- `search_hadith(query, collection, language)`

## Installation

```bash
pip install requests pydantic
```

## Exemples d'utilisation

### Horaires de prières
```python
result = await tools.get_prayer_times(city="Tunis")
# Returns: Fajr, Dhuhr, Asr, Maghrib, Isha + Date Hijri
```

### Citation du Coran
```python
result = await tools.get_quran_verse(surah=1, ayah=1)
# Returns: Sourate Al-Fatiha, verset 1
```

### Audio Coran
```python
result = await tools.get_quran_audio(surah=1, reciter="Husary_Mujawwad")
# Returns: MP3 URL pour Sourate Al-Fatiha
```

### Hadith
```python
result = await tools.get_hadith(collection="bukhari", hadith_number=1, language="fr")
# Returns: Sahih Bukhari hadith 1 en français
```

## APIs Utilisées

| Service | API |
|--------|-----|
| Horaires prières | AlAdhan.com |
| Citations Coran | api.alquran.cloud |
| Audio Coran | everyayah.com |
| Hadith | cdn.jsdelivr.net/gh/fawazahmed0/hadith-api |

## License

MIT