# 🎯 Interview Analysis with Claude AI

## ✨ What This Does

After completing an interview session on Quest 3, you can get a **comprehensive AI-powered analysis** of your performance using Claude 3.5 Sonnet. The system will:

1. ✅ Read your full conversation transcript
2. ✅ Analyze speaking patterns, pace, pauses, and content
3. ✅ Generate a detailed performance report with scores
4. ✅ Provide actionable suggestions for improvement
5. ✅ Display a beautiful HTML report in your Mac browser

---

## 🔧 Setup (One-Time)

### 1. Get Claude API Key

1. Go to [https://console.anthropic.com/](https://console.anthropic.com/)
2. Sign up or log in
3. Go to **API Keys** section
4. Click **Create Key**
5. Copy your API key (starts with `sk-ant-...`)

### 2. Add to Environment

Edit your `.env` file:

```bash
cd /Users/sukritisehgal/recurte-neurolens/backend
nano .env
```

Add this line:

```bash
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

Save and exit (Ctrl+X, Y, Enter)

### 3. Install Dependencies

```bash
cd /Users/sukritisehgal/recurte-neurolens/backend
pip3 install anthropic markdown
```

Or install all requirements:

```bash
pip3 install -r requirements.txt
```

### 4. Restart Backend

```bash
pkill -f gateway.py
cd /Users/sukritisehgal/recurte-neurolens/backend
python3 gateway.py &
```

---

## 🎮 How to Use

### Option 1: Analyze Latest Interview (Recommended)

After completing an interview session on Quest 3:

**In your Mac browser, visit:**

```
https://10.0.6.17:8000/conversation/analyze/latest
```

**What happens:**
1. ⏳ Backend finds your most recent interview
2. 🤖 Sends transcript to Claude AI (takes 5-30 seconds)
3. 💾 Saves analysis to JSON file
4. ✅ Returns analysis JSON with report URL

**Response:**
```json
{
  "status": "analyzed",
  "session_id": "live_20251026_001118",
  "analysis": { ... full analysis ... },
  "report_url": "/conversation/report/live_20251026_001118",
  "analysis_file": "backend/logs/conversations/backup_..._analysis.json"
}
```

### Option 2: View Beautiful HTML Report

**Copy the `session_id` from above and visit:**

```
https://10.0.6.17:8000/conversation/report/live_20251026_001118
```

Replace `live_20251026_001118` with your actual session ID.

**You'll see:**
- 🎨 Stylish gradient header
- 📊 Overall performance score (X/50)
- 📈 Session statistics (words, duration, utterances)
- 📝 Comprehensive Claude analysis with:
  - Executive summary
  - Performance scores breakdown
  - Key strengths
  - Areas for improvement
  - Communication patterns
  - Detailed recommendations
  - Standout moments (quotes)
  - Next steps
- 🖨️ Print button for PDF export

---

## 📊 What You'll Get

### **1. Executive Summary**
Brief 2-3 sentence overall assessment

### **2. Performance Scores (out of 10)**
- Communication Clarity: X/10
- Confidence Level: X/10
- Pacing & Flow: X/10
- Content Quality: X/10
- Professional Presence: X/10
- **OVERALL SCORE: XX/50**

### **3. Key Strengths**
3-5 bullet points on what you did well

### **4. Areas for Improvement**
3-5 specific weaknesses with examples

### **5. Communication Patterns**
Analysis of:
- Speaking pace (too fast/slow/optimal?)
- Pause usage (effective or awkward?)
- Filler word frequency
- Sentence structure

### **6. Detailed Recommendations**
5-10 actionable suggestions for improvement

### **7. Standout Moments**
Specific quotes from your interview (good and bad)

### **8. Next Steps**
3-5 concrete action items to practice

---

## 🚀 Quick Start Guide

### **Complete Workflow:**

1. **Do Interview on Quest 3**
   - Put on headset
   - Open NeuroLens (https://10.0.6.17:8443)
   - Click "Start Session"
   - Speak for practice interview
   - Remove headset (session auto-ends)

2. **Analyze on Mac**
   - Open browser
   - Visit: `https://10.0.6.17:8000/conversation/analyze/latest`
   - Wait 5-30 seconds

3. **View Beautiful Report**
   - Copy the `report_url` from response
   - Or visit: `https://10.0.6.17:8000/conversation/report/[session_id]`
   - Read analysis
   - Click "Print Report" to save as PDF

---

## 💰 Cost

**Claude API Pricing:**
- Model: Claude 3.5 Sonnet
- ~$0.003 per analysis (less than half a cent!)
- Analysis takes: 5-30 seconds

**Example:**
- 10-minute interview with 500 words
- Analysis cost: ~$0.003 (0.3 cents)
- Super affordable! 🎉

---

## 🔍 Example Analysis Output

```markdown
# EXECUTIVE SUMMARY
The candidate demonstrated moderate communication clarity with occasional filler words. 
Pacing was slightly rushed in the beginning but improved throughout the session. 
Overall performance shows potential with room for refinement in confidence projection.

# PERFORMANCE SCORES
- Communication Clarity: 7/10
- Confidence Level: 6/10
- Pacing & Flow: 5/10
- Content Quality: 8/10
- Professional Presence: 6/10
**OVERALL SCORE: 32/50**

# KEY STRENGTHS
- Strong content knowledge demonstrated through detailed technical explanations
- Good recovery from stumbles, showing resilience
- Articulate word choice and vocabulary usage

# AREAS FOR IMPROVEMENT
- Reduce filler words ("um", "like") by 50%
- Slow down pace by 15-20 WPM for better comprehension
- Add strategic pauses before important points
```

---

## 🎨 Report Features

### **Styling:**
- ✨ Beautiful purple gradient header
- 📊 Color-coded score card (green/yellow/red)
- 🎯 Clean, modern Apple-style design
- 📱 Responsive layout (works on mobile)
- 🖨️ Print-friendly CSS

### **Interactive:**
- 🖨️ One-click PDF export
- 📋 Markdown formatting preserved
- 🔗 Direct session linking
- ⏱️ Timestamp display

---

## 📁 File Storage

**Conversation:**
```
backend/logs/conversations/backup_live_20251026_001118_20251026_002038.json
```

**Analysis:**
```
backend/logs/conversations/backup_live_20251026_001118_20251026_002038_analysis.json
```

Both files are saved permanently on your Mac.

---

## 🐛 Troubleshooting

### **Error: "ANTHROPIC_API_KEY not set"**
**Fix:** Add API key to `.env` file and restart backend

### **Error: "No saved conversations found"**
**Fix:** Complete at least one interview session first

### **Error: "Analysis not found"**
**Fix:** Run `/conversation/analyze/latest` first before viewing report

### **Claude API Error**
**Check:**
- API key is valid
- You have credits in Anthropic account
- Internet connection is working

---

## 🔐 Privacy & Security

✅ **All data stays local** - Except API call to Claude  
✅ **Claude doesn't store your data** - Deleted after analysis  
✅ **Full control** - Delete files anytime  
✅ **Encrypted transit** - HTTPS API calls  

---

## 📝 API Endpoints Reference

### **GET /conversation/analyze/latest**
Analyze most recent saved conversation
- Returns: Analysis JSON + report URL
- Time: 5-30 seconds
- Cost: ~$0.003

### **POST /conversation/analyze**
Analyze current active conversation
- Returns: Analysis JSON + report URL
- Use: During active session

### **GET /conversation/report/{session_id}**
View beautiful HTML report
- Returns: Styled HTML page
- Printable: Yes
- Export: PDF via browser print

### **GET /conversation/transcript**
Get current conversation text
- Returns: Plain text transcript
- Format: `[0:00] Text...`

---

## 🎯 Best Practices

1. **Complete full interviews** - More data = better analysis
2. **Speak naturally** - AI analyzes real performance
3. **Review reports regularly** - Track improvement over time
4. **Save PDFs** - Build a portfolio of progress
5. **Act on suggestions** - Implement 1-2 tips per session

---

## 🚀 Example Usage

**Terminal:**
```bash
# Start backend
cd /Users/sukritisehgal/recurte-neurolens/backend
python3 gateway.py &

# After interview, analyze latest
curl -k https://10.0.6.17:8000/conversation/analyze/latest
```

**Browser:**
```
# Analyze latest interview
https://10.0.6.17:8000/conversation/analyze/latest

# View report (replace session_id)
https://10.0.6.17:8000/conversation/report/live_20251026_001118
```

---

## ✨ Summary

**One command after interview:**

```
Open browser → https://10.0.6.17:8000/conversation/analyze/latest
```

**Wait 10 seconds → Click report URL → Beautiful analysis! 🎉**

---

**Powered by:**
- 🤖 **Claude 3.5 Sonnet** - Advanced AI analysis
- 📊 **NeuroLens Backend** - Real-time transcription
- 🎨 **Custom HTML Templates** - Beautiful reports
- 💾 **Local Storage** - Your data, your control

**Created for interview practice. Perfect your pitch! 🎯**
