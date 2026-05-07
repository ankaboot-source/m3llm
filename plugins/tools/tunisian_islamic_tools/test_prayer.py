import asyncio
import sys
sys.path.insert(0, '/home/cyber/Desktop/m3llm/plugins/tools/tunisian_islamic_tools')
from tunisian_islamic_tools import Tools

async def run_test():
    tools = Tools()
    emitted = []
    
    async def mock_emitter(event):
        emitted.append(event)
        
    try:
        result = await tools.get_prayer_times(city="Tunis", __event_emitter__=mock_emitter)
    except TypeError as e:
        if "__event_emitter__" in str(e):
            print(f"TEST FAILED: __event_emitter__ not accepted - {e}")
            raise AssertionError(f"__event_emitter__ parameter missing from function signature: {e}")
        raise
    
    assert isinstance(result, str), f"Expected string, got {type(result)}"
    
    print("Prayer test passed - returns string")
    print(f"Emitted {len(emitted)} events")

if __name__ == "__main__":
    asyncio.run(run_test())