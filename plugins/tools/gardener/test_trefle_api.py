"""
Integration test with real Trefle API
Real user questions in French and Arabic
"""

import json
from maghreb_gardener import Tools


def test_search_with_api():
    """Test Trefle API with tomato"""
    tools = Tools()
    result = tools.search_plants("tomate")
    
    print("=" * 60)
    print("TEST: search_plants('tomate') avec API Trefle")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    return "results" in result


def test_search_olive_with_api():
    """Test Trefle API with olive"""
    tools = Tools()
    result = tools.search_plants("olive")
    
    print("=" * 60)
    print("TEST: search_plants('olive') avec API Trefle")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    return "results" in result


def test_search_basil_with_api():
    """Test Trefle API with basil"""
    tools = Tools()
    result = tools.search_plants("basilic")
    
    print("=" * 60)
    print("TEST: search_plants('basilic') avec API Trefle")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    return "results" in result


def test_search_menthe_with_api():
    """Test Trefle API with mint (Arabic: جنيبة)"""
    tools = Tools()
    result = tools.search_plants("menthe")
    
    print("=" * 60)
    print("TEST: search_plants('menthe') - Mint Arabic (جنيبة)")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    return "results" in result


def test_gardening_advice_french():
    """French user question"""
    tools = Tools()
    result = tools.get_gardening_advice(location="Tunis", goal="harvest")
    
    print("=" * 60)
    print("QUESTION FRANÇAIS: Qu'est-ce que je peux planter à Tunis pour récoltes?")
    print("=" * 60)
    print(f"Saison: {result.get('season')}")
    print(f"Lieu: {result.get('location')}")
    print(f"Température: {result.get('temperature')}°C")
    print()
    print("Plantes recommandées:")
    for p in result.get("recommended_plants", [])[:5]:
        print(f"  - {p.get('arabic')} ({p.get('french')}) - {p.get('days_to_harvest')} jours")
        print(f"    Conseil: {p.get('tips')}")
    print()
    return "recommended_plants" in result


def test_gardening_advice_arabic():
    """Arabic user question"""
    tools = Tools()
    result = tools.get_gardening_advice(location="تونس", goal="harvest")
    
    print("=" * 60)
    print(" سؤال عربي: ما الذي يمكنني زراعته في تونس للحصاد؟")
    print("=" * 60)
    print(f"الموسم: {result.get('season')}")
    print(f"الموقع: {result.get('location')}")
    print(f"الحرارة: {result.get('temperature')}°C")
    print()
    print("النباتات الموصى بها:")
    for p in result.get("recommended_plants", [])[:5]:
        print(f"  - {p.get('arabic')} ({p.get('french')}) - {p.get('days_to_harvest')} يوم")
        print(f"    نصيحة: {p.get('tips')}")
    print()
    return "recommended_plants" in result


def test_aromatic_advice():
    """Aromatic plants - fragrance"""
    tools = Tools()
    result = tools.get_gardening_advice(location="Nabeul", goal="aromatic")
    
    print("=" * 60)
    print("QUESTION: What could I plant for good fragrance/odor?")
    print("=" * 60)
    print("نباتات عطريه للمزراعه:")
    for p in result.get("recommended_plants", []):
        print(f"  - {p.get('arabic')} ({p.get('french')}) - {p.get('name')}")
    print()
    return "recommended_plants" in result


def test_olive_tree_advice():
    """Olive tree problem"""
    tools = Tools()
    result = tools.get_plant_info(plant_name="olive")
    
    print("=" * 60)
    print("QUESTION: My olive tree is not well, not giving enough oil")
    print("=" * 60)
    print(f"نبات الزيتون (Olivier): {result.get('arabic')} {result.get('french')}")
    print(f"الري: {result.get('watering')}")
    print(f"الشمس: {result.get('sunlight')}")
    print(f"مقاوم للجفاف: {result.get('drought_tolerant')}")
    print(f"الأيام حتى الحصاد: {result.get('days_to_harvest')} days")
    print(f"نصائح: {result.get('tips')}")
    print()
    return "tips" in result


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("TESTS AVEC TREFLE API")
    print("=" * 60 + "\n")
    
    # API tests
    test_search_with_api()
    test_search_olive_with_api()
    test_search_basil_with_api()
    test_search_menthe_with_api()
    
    # Advice tests
    test_gardening_advice_french()
    test_gardening_advice_arabic()
    test_aromatic_advice()
    test_olive_tree_advice()
    
    print("=" * 60)
    print("TOUS LES TESTS TERMINÉS")
    print("=" * 60)