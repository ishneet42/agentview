# 🚀 Quick Start: Interview Analysis

## ⚡ 3 Steps to Get AI Analysis

### **Step 1: Add Claude API Key**

1. Get your key from: https://console.anthropic.com/
2. Edit `.env` file:
   ```bash
   cd /Users/sukritisehgal/recurte-neurolens/backend
   nano .env
   ```
3. Add this line:
   ```bash
   ANTHROPIC_API_KEY=sk-ant-your-key-here
   ```
4. Save (Ctrl+X, Y, Enter)

### **Step 2: Restart Backend**

```bash
pkill -f gateway.py
cd /Users/sukritisehgal/recurte-neurolens/backend
python3 gateway.py &
```

### **Step 3: Get Analysis**

**After completing an interview on Quest 3:**

Open your Mac browser and visit:

```
https://10.0.6.17:8000/conversation/analyze/latest
```

Wait 10-30 seconds, then copy the `report_url` and open it!

---

## 🎯 That's It!

**URL to remember:**
```
https://10.0.6.17:8000/conversation/analyze/latest
```

**You'll get:**
- ✅ Performance scores (X/50)
- ✅ Detailed analysis
- ✅ Specific suggestions
- ✅ Beautiful styled report
- ✅ PDF export option

**Cost:** ~$0.003 per analysis (less than 1 cent!)

---

## 📊 Example Report

![Beautiful purple gradient report with scores and detailed analysis]

**Includes:**
- Executive Summary
- Performance Scores (Communication, Confidence, Pacing, Content, Presence)
- Key Strengths
- Areas for Improvement
- Communication Patterns
- Detailed Recommendations
- Standout Moments (quotes from your speech)
- Next Steps (action items)

---

## 🐛 Troubleshooting

**Error: "ANTHROPIC_API_KEY not set"**
→ Add API key to `.env` file

**Error: "No saved conversations found"**
→ Do an interview on Quest 3 first

**Backend not responding?**
→ Restart: `pkill -f gateway.py && cd backend && python3 gateway.py &`

---

**Read full guide:** `INTERVIEW_ANALYSIS_GUIDE.md`
