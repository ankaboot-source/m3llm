#!/usr/bin/env python3
"""Scrape Ligue 1 Tunisie results from kawarji.com using Jina Reader API and httpx."""

import httpx
import re
import time
from typing import List, Dict

JINA_BASE = "https://r.jina.ai/http://kawarji.com/resultats/ligue1/2025-2026"
HEADERS = {"Accept": "text/markdown"}


def fetch_day(day: int) -> str:
    url = f"{JINA_BASE}/{day}"
    print(f"Fetching journée {day}...")
    try:
        r = httpx.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print(f"  Error: {e}")
        return ""


def parse_results(markdown: str, day: int) -> List[Dict]:
    matches = []
    lines = markdown.split('\n')
    current_date = ""
    current_time = ""

    for i, line in enumerate(lines):
        # Capture date
        date_match = re.match(r'^\*   (Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|Dimanche)\s+(.+?)\s+(\d{4})', line)
        if date_match:
            current_date = f"{date_match.group(1)} {date_match.group(2)} {date_match.group(3)}"
            current_time = ""
            continue

        # Capture time
        time_match = re.match(r'^\*   .+?\s+à\s+(\d+h\d+)', line)
        if time_match:
            current_time = time_match.group(1)
            continue

        # Match score pattern like [2-0] or [1-2]
        score_match = re.search(r'\[(\d+)-(\d+)\]', line)
        if score_match:
            score = f"{score_match.group(1)}-{score_match.group(2)}"

            # Find team names in the line or nearby lines
            # Look for team links
            teams = re.findall(r'#####\s+(.+?)\]', line)
            if len(teams) >= 2:
                home = teams[0].strip()
                away = teams[1].strip()
                matches.append({
                    'journee': day,
                    'date': current_date,
                    'heure': current_time,
                    'domicile': home,
                    'score': score,
                    'exterieur': away
                })
            elif len(teams) == 1:
                # Maybe the second team is on the next line
                if i + 1 < len(lines):
                    next_teams = re.findall(r'#####\s+(.+?)\]', lines[i + 1])
                    if next_teams:
                        home = teams[0].strip()
                        away = next_teams[0].strip()
                        matches.append({
                            'journee': day,
                            'date': current_date,
                            'heure': current_time,
                            'domicile': home,
                            'score': score,
                            'exterieur': away
                        })

    return matches


def display_results(all_matches: List[Dict]):
    print("\n" + "="*100)
    print(f"{'J':>3} | {'Date':<25} | {'Heure':<8} | {'Domicile':<25} | {'Score':>5} | {'Extérieur':<25}")
    print("="*100)

    for m in all_matches:
        print(f"{m['journee']:>3} | {m['date']:<25} | {m['heure']:<8} | {m['domicile']:<25} | {m['score']:>5} | {m['exterieur']:<25}")

    print("="*100)
    print(f"Total: {len(all_matches)} matches")


def main():
    all_matches = []

    for day in range(1, 27):
        md = fetch_day(day)
        if md:
            matches = parse_results(md, day)
            all_matches.extend(matches)
            print(f"  Found {len(matches)} matches")
        time.sleep(0.5)  # Be polite

    # Remove duplicates (same match might appear twice in different formats)
    seen = set()
    unique = []
    for m in all_matches:
        key = (m['date'], m['domicile'], m['exterieur'])
        if key not in seen:
            seen.add(key)
            unique.append(m)

    unique.sort(key=lambda x: (x['journee'], x['date']))
    display_results(unique)

    # Also save to CSV
    import csv
    with open('/home/badreddine/Projects/ankaboot-source/m3llm/ligue1_results.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['journee', 'date', 'heure', 'domicile', 'score', 'exterieur'])
        writer.writeheader()
        writer.writerows(unique)
    print("\nResults saved to ligue1_results.csv")


if __name__ == "__main__":
    main()
