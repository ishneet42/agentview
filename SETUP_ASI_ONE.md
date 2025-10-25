# 🤖 ASI:One Integration Setup

Your NeuroLens system now supports **AI-powered coaching** using Fetch.ai's ASI:One!

---

## ✅ What's Been Added:

1. **ASI:One API Integration** in `coach_agent.py`
   - Generates personalized coaching cues based on live metrics
   - Falls back to rule-based 3×3 matrix if unavailable

2. **Demo Mode Enhancement** in `gateway.py`
   - Generates AI coaching cues every 7.5 seconds (every 5th update)
   - Shows mixed ASI:One + rule-based cues

---

## 🔑 Getting an ASI:One API Key:

1. **Visit**: https://docs.asi1.ai/
2. **Sign up** for an account
3. **Get API key** from the dashboard
4. **Copy the key** (starts with something like `sk-...`)

---

## 📝 Configure the System:

### **Option 1: Add to .env file**

```bash
cd /Users/sukritisehgal/recurte-neurolens
echo "ASI_ONE_API_KEY=your_api_key_here" >> .env
```

Replace `your_api_key_here` with your actual key.

### **Option 2: Test Without Rebuilding**

If you just want to test quickly:

```bash
export ASI_ONE_API_KEY="your_key_here"
docker-compose restart gateway
```

---

## 🚀 Rebuild and Restart:

After adding the API key to `.env`:

```bash
cd /Users/sukritisehgal/recurte-neurolens
docker-compose build gateway
docker-compose up -d gateway
```

---

## ✅ Verify It's Working:

Check the logs:

```bash
docker-compose logs gateway | grep -i "asi"
```

You should see:
```
✓ Demo data generator started with ASI:One coaching
```

If you see this instead, the key wasn't loaded:
```
✓ Demo data generator started (rule-based cues)
```

---

## 🎮 In Quest 3:

Reload the page:
```
https://10.0.6.17:8443/index-backend.html
```

**Every ~7.5 seconds** (every 5th update), you'll get an **AI-generated coaching cue**!

The cues will be:
- ✅ **Personalized** based on current pace & tension
- ✅ **Concise** (max 10-12 words)
- ✅ **Dynamic** (not from a fixed template)
- ✅ **Contextual** (adapts to your metrics)

---

## 📊 How It Works:

### **With ASI:One API Key:**
```
Metrics → ASI:One API → AI-generated cue → HUD
         (every 5th update)   ↓
                        fallback to templates
```

### **Without API Key:**
```
Metrics → Rule-based 3×3 matrix → Template cue → HUD
```

---

## 💡 Pro Tips:

1. **Cost**: ASI:One has usage limits - check their pricing
2. **Timeout**: API calls timeout after 2-3 seconds to avoid lag
3. **Fallback**: System always works even if ASI:One fails
4. **Demo Mode**: Perfect for testing - no microphone needed!

---

## 🔧 Troubleshooting:

**"ASI:One cue generation error"** in logs:
- Check API key is correct
- Verify internet connection from Docker container
- Ensure you haven't exceeded API limits

**Not seeing AI cues:**
- Check `.env` file has the key
- Restart gateway after adding key
- Look for "with ASI:One coaching" in logs

---

## 🎯 For CalHacks Demo:

**Without ASI API key**: System works perfectly with rule-based cues
**With ASI API key**: Shows off AI integration + multi-agent architecture

Both are impressive! 🚀
