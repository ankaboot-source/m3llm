import sys
sys.path.insert(0, '/home/cyber/Desktop/m3llm/plugins/tools/gardener')
from gardener import PLANT_NAMES

def test_tunisian_names():
    errors = []

    checks = {
        'potato': 'بطاطا',
        'cucumber': 'فقوس',
        'eggplant': 'بتنجان',
        'cabbage': 'كرمب',
        'spinach': 'سبناخ',
        'pepper': 'فلفل',
        'zucchini': 'قرعة',
        'artichoke': 'قنارية',
        'cauliflower': 'بروكلو',
        'okra': 'قناوية',
        'beetroot': 'بطراف',
        'orange': 'برقدان',
        'lemon': 'قارص',
        'apricot': 'مشماش',
        'fig': 'كرموس',
        'strawberry': 'فريز',
        'mandarin': 'مدلينة',
        'plum': 'عوينة',
        'mint': 'نعنع',
        'basil': 'حبق',
        'rosemary': 'اكليل',
        'parsley': 'معدنوس',
        'coriander': 'كسبر',
        'sage': 'شيح',
        'watermelon': 'دلاع',
        'pea': 'جلبانة',
        'corn': 'قطانية',
    }

    plants_with_cal = {'tomato', 'cucumber', 'pepper', 'zucchini', 'eggplant', 'onion',
                       'carrot', 'lettuce', 'cabbage', 'broccoli', 'spinach', 'garlic',
                       'okra', 'mint', 'parsley', 'coriander', 'basil', 'rosemary', 'thyme',
                       'watermelon', 'melon', 'bean', 'pea', 'fava bean', 'corn',
                       'wheat', 'barley', 'olive', 'date palm', 'fig', 'almond',
                       'pomegranate', 'citrus'}

    for plant, expected_ar in checks.items():
        if plant in PLANT_NAMES:
            actual = PLANT_NAMES[plant].get('ar')
            if actual != expected_ar:
                errors.append(f"PLANT_NAMES['{plant}'] ar should be '{expected_ar}', got '{actual}'")
            if plant in plants_with_cal and "months" not in PLANT_NAMES[plant]:
                errors.append(f"PLANT_NAMES['{plant}'] missing calendar fields (months)")
        else:
            errors.append(f"PLANT_NAMES['{plant}'] not found")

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
