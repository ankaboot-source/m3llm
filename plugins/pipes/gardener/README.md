# Maghreb Gardener - Installation Guide for OpenWebUI

## Quick Install

### Option 1: From Admin Panel (Recommended)
1. Go to OpenWebUI → Settings → Plugins
2. Click "Import Plugin" or use community plugins
3. Copy/paste the contents of `maghreb_gardener.py`

### Option 2: Manual Installation
```bash
# Copy plugin file to OpenWebUI plugins directory
cp maghreb_gardener.py /path/to/openwebui/plugins/

# Create .env file with API keys
cat > /path/to/openwebui/plugins/maghreb_gardener.env << EOF
TREFLE_API_KEY=your_trefle_key
OPENWEATHER_API_KEY=your_openweather_key
EOF
```

---

## Get API Keys (Free)

### 1. Trefle API (Plant Database)
1. Go to https://trefle.io/
2. Click "Sign Up" (free)
3. Get your API token: https://trefle.io/dashboard
4. Token format: `usr-...`

### 2. OpenWeatherMap (Weather)
1. Go to https://openweathermap.org/api
2. Sign up for free account
3. Get API key from: https://home.openweathermap.org/api_keys
4. Free: 1000 calls/day

---

## Configure in OpenWebUI

### Method 1: Via Settings
1. Open OpenWebUI
2. Go to **Settings** → **Plugins**
3. Find Maghreb Gardener
4. Configure API keys in **Valves**:
   - `trefle_api_key`: Your Trefle token
   - `openweather_api_key`: Your OpenWeatherMap key

### Method 2: Via .env file
```bash
# In the plugins directory, create .env:
TREFLE_API_KEY=usr-BO-wfVoP4YmUBZPr1sJXrY4Dhc3aarUQzu9YrrwiPxo
OPENWEATHER_API_KEY=
```

---

## Testing the Plugin

### Test 1: Basic Search
In chat, type:
```
Search for tomato
```

### Test 2: Using Arabizi
```
Search for tmatem
```

### Test 3: Using Arabic Script
```
اريد زراعة طماطم
```

### Test 4: Gardening Advice
```
What could I plant today in Tunis for harvest?
```

### Test 5: Olive Tree Help
```
My olive tree is not well, what could I do?
```

### Test 6: Aromatic Plants
```
Which plants could I plant for fragrance?
```

---

## Example Responses

### Response 1 - Planting Advice
```
Available plants for harvest in Tunis:
- سلطة (Laitue) - 45 days
- فقوس (Courgette) - 50 days  
- لوبياء (Haricot) - 55 days
```

### Response 2 - Olive Tree
```
Olive tree (زيتون)
- Water: low (minimal)
- Sun: full sun
- Tips: Prune yearly. Alternate bearing.
```

### Response 3 - Aromatics
```
نباتات عطريه:
- جنيبة (Menthe)
- ريحان (Basilic)
- زعتر (Thym)
```

---

## Troubleshooting

### No results from API
- Check API keys are configured in Valves
- Fallback to offline data is automatic

### "Invalid API key" error
- Verify Trefle token is correct
- Check token hasn't expired

### Weather not working
- OpenWeatherMap API key needed
- Use offline calendar (no weather needed)

---

## Files Structure
```
m3llm/
├── maghreb_gardener.py      # Main plugin (~1150 lines)
├── .env                   # API keys (keep private!)
├── test_unit.py          # Unit tests
├── test_integration.py   # Integration tests  
├── pyproject.toml        # Project config
└── README.md            # This file
```

---

## Plugin Features

| Feature | Status |
|---------|--------|
| Plant search (Trefle API) | ✓ |
| Arabizi normalization | ✓ |
| Arabic script support | ✓ |
| Offline fallback | ✓ |
| Weather (OpenWeatherMap) | ✓ |
| Weather caching (10 min) | ✓ |
| 141 plant database | ✓ |
| 24 Tunisia governorates | ✓ |
| Planting calendar | ✓ |
| French + Arabic names | ✓ |