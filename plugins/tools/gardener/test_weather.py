import sys
sys.path.insert(0, '/home/cyber/Desktop/m3llm/plugins/tools/gardener')
from gardener import Tools

def test_get_weather():
    tools = Tools()
    result = tools.get_weather("Tunis")
    # If httpx is missing, this will throw a NameError
    assert isinstance(result, dict), f"Expected dict, got {type(result)}"
    assert "location" in result or "error" in result
    print("Weather test passed:", result.get("location", result.get("error")))

if __name__ == "__main__":
    test_get_weather()