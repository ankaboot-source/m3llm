import sys
sys.path.insert(0, '/home/cyber/Desktop/m3llm/plugins/tools/gardener')
from gardener import PLANT_NAMES, PLANTING_CALENDAR

def test_tunisian_names():
    errors = []
    
    checks = {
        'watermelon': 'دلاع',
        'pea': 'جلبانة', 
        'cabbage': 'كرنب',
        'corn': 'قطانية',
        'oats': 'شوفان',
    }
    
    for plant, expected_ar in checks.items():
        if plant in PLANT_NAMES:
            if PLANT_NAMES[plant].get('ar') != expected_ar:
                errors.append(f"PLANT_NAMES['{plant}'] should be '{expected_ar}', got '{PLANT_NAMES[plant].get('ar')}'")
        else:
            errors.append(f"PLANT_NAMES['{plant}'] not found")

    for item in PLANTING_CALENDAR:
        if item['plant'] == 'pea' and item.get('arabic') != 'جلبانة':
            errors.append(f"Calendar pea should be 'جلبانة', got '{item.get('arabic')}'")
        if item['plant'] == 'watermelon' and item.get('arabic') != 'دلاع':
            errors.append(f"Calendar watermelon should be 'دلاع', got '{item.get('arabic')}'")
        if item['plant'] == 'cabbage' and item.get('arabic') != 'كرنب':
            errors.append(f"Calendar cabbage should be 'كرنب', got '{item.get('arabic')}'")
        if item['plant'] == 'corn' and item.get('arabic') != 'قطانية':
            errors.append(f"Calendar corn should be 'قطانية', got '{item.get('arabic')}'")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        raise AssertionError("Tunisification checks failed")

if __name__ == "__main__":
    try:
        test_tunisian_names()
        print("Test PASSED - Tunisian names verified")
    except AssertionError as e:
        print(str(e))
        sys.exit(1)