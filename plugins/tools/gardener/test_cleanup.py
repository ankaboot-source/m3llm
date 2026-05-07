import re
import sys
sys.path.insert(0, '/home/cyber/Desktop/m3llm/plugins/tools/gardener')
from gardener import CLIMATE_ZONES, SOIL_TYPES

def test_no_chinese():
    chinese_pattern = re.compile(r'[\u4e00-\u9fff]')

    errors = []

    for zone_name, zone in CLIMATE_ZONES.items():
        for i, charac in enumerate(zone.get('characteristics', [])):
            if chinese_pattern.search(charac):
                errors.append(f"Chinese in CLIMATE_ZONES['{zone_name}']['characteristics']: {charac}")
        for i, advice in enumerate(zone.get('advice', [])):
            if chinese_pattern.search(advice):
                errors.append(f"Chinese in CLIMATE_ZONES['{zone_name}']['advice']: {advice}")

    for soil_name, soil in SOIL_TYPES.items():
        for i, charac in enumerate(soil.get('characteristics', [])):
            if chinese_pattern.search(charac):
                errors.append(f"Chinese in SOIL_TYPES['{soil_name}']['characteristics']: {charac}")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        raise AssertionError("Found Chinese characters in data structures")

if __name__ == "__main__":
    try:
        test_no_chinese()
        print("Test PASSED - No Chinese characters found")
    except AssertionError as e:
        print(str(e))
        sys.exit(1)