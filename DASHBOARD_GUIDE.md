# 📊 NeuroLens Dashboard Guide

## ✨ Beautiful Interview Analytics Dashboard

Your stylish dashboard is now live! View all your interview sessions with beautiful metrics visualization.

---

## 🎯 Access Dashboard

### **Open in Your Mac Browser:**

```
https://10.0.0.26:8000/dashboard
```

---

## 📊 What You'll See

### **1. Aggregate Statistics (Top Cards)**

Four beautiful stat cards showing:
- **Total Sessions** - Number of interview sessions recorded
- **Words Spoken** - Total words across all sessions
- **Utterances** - Total number of speech segments
- **Average Duration** - Average session length

### **2. Session Cards Grid**

Each session displayed as a card with:

**Header:**
- Session number badge (#1, #2, etc.)
- Date & time (e.g., "Oct 26, 2025 @ 6:45 AM")

**Session ID:**
- Unique identifier (e.g., `live_20251026_064506`)

**Metrics:**
- **Words** - Total words in this session
- **Utterances** - Number of speech segments
- **Duration** - Session length (MM:SS format)

**Actions:**
- **View Transcript** - See full conversation text
- **Analyze with AI** - Get Claude analysis & report

### **3. Color Coding**

Session cards have colored left borders:
- 🟢 **Green** - Rich sessions (200+ words)
- 🟡 **Yellow** - Medium sessions (50-200 words)
- 🔵 **Blue** - Short sessions (<50 words)

---

## 🎨 Design Features

### **Styling:**
- ✨ Purple gradient background
- 🎯 Clean, modern Apple-style cards
- 📱 Responsive grid layout
- 🎨 Smooth hover animations
- 🌈 Color-coded session cards

### **Interactive:**
- 🖱️ Hover effects on cards
- 🔗 Direct links to transcripts
- 🤖 One-click AI analysis
- 🔄 Refresh button at bottom

---

## 🚀 How to Use

### **View Dashboard:**
```
https://10.0.0.26:8000/dashboard
```

### **View Specific Transcript:**
Click "View Transcript" on any session card

### **Analyze with AI:**
Click "Analyze with AI" to get:
- Performance scores
- Communication analysis
- Detailed recommendations
- Beautiful HTML report

### **Refresh Data:**
Click "🔄 Refresh Dashboard" at bottom

---

## 📈 Current Stats

As of now, your dashboard shows:
- **48 total sessions** recorded
- All conversations from Quest 3
- Full transcripts saved
- Ready for AI analysis

---

## 🎯 Quick Actions

### **Most Common Workflows:**

#### 1. **Review Latest Session:**
```
Dashboard → Click first card → View Transcript
```

#### 2. **Get AI Analysis:**
```
Dashboard → Click any card → Analyze with AI → View Report
```

#### 3. **Compare Sessions:**
```
Dashboard → Scroll through cards → Compare metrics
```

---

## 💡 Dashboard Sections

### **Top Section - Aggregate Stats**
```
┌─────────────┬─────────────┬─────────────┬─────────────┐
│   Total     │    Words    │  Utterances │     Avg     │
│  Sessions   │   Spoken    │             │  Duration   │
│     48      │   12,456    │     892     │    8:34     │
└─────────────┴─────────────┴─────────────┴─────────────┘
```

### **Middle Section - Session Cards**
```
┌──────────────────────────────────────┐
│ #1              Oct 26, 2025 @ 6:45  │
│ live_20251026_064506                 │
│                                      │
│  574 Words  │  34 Utterances │ 16:00 │
│                                      │
│ [View Transcript] [Analyze with AI]  │
└──────────────────────────────────────┘
```

### **Bottom Section - Footer**
- Refresh button
- System info
- Credits

---

## 🔍 Features

### **✅ What's Included:**

- Real-time session counting
- Word count aggregation
- Utterance tracking
- Duration calculation
- Date/time formatting
- Direct transcript links
- AI analysis integration
- Auto-refresh capability
- Beautiful responsive design
- Hover animations
- Color-coded metrics

---

## 🌐 URL Reference

| Page | URL |
|------|-----|
| **Dashboard** | `https://10.0.0.26:8000/dashboard` |
| **Health Check** | `https://10.0.0.26:8000/health` |
| **Analyze Latest** | `https://10.0.0.26:8000/conversation/analyze/latest` |
| **View Transcript** | `https://10.0.0.26:8000/conversation/transcript` |

---

## 📱 Mobile Responsive

The dashboard automatically adjusts for:
- Desktop (1400px+ width)
- Tablet (768px - 1400px)
- Mobile (< 768px)

Grid columns adapt based on screen size!

---

## 🎨 Color Scheme

**Primary Colors:**
- Purple: `#667eea`
- Dark Purple: `#764ba2`
- Success Green: `#10b981`
- Warning Yellow: `#f59e0b`
- Info Blue: `#6366f1`

**Backgrounds:**
- Gradient: Purple → Dark Purple
- Cards: White
- Text: Dark gray

---

## 🔧 Technical Details

**Backend:**
- FastAPI endpoint: `/dashboard`
- Parses all JSON files in `backend/logs/conversations/`
- Calculates metrics in real-time
- Generates HTML dynamically

**Frontend:**
- Pure HTML/CSS (no frameworks needed)
- Embedded styles for portability
- Responsive grid layouts
- CSS animations

---

## ✨ Example Screenshot

```
╔══════════════════════════════════════════════════════╗
║         🎯 NeuroLens Dashboard                       ║
║   AI-Powered Interview Analysis & Performance       ║
╠══════════════════════════════════════════════════════╣
║                                                      ║
║  [48]        [12,456]      [892]        [8:34]      ║
║  Total       Words         Utterances   Avg         ║
║  Sessions    Spoken                     Duration    ║
║                                                      ║
╠══════════════════════════════════════════════════════╣
║                                                      ║
║  📚 Interview Sessions                               ║
║                                                      ║
║  ┌────────────┐  ┌────────────┐  ┌────────────┐    ║
║  │ Session #1 │  │ Session #2 │  │ Session #3 │    ║
║  │ 574 words  │  │ 250 words  │  │ 892 words  │    ║
║  └────────────┘  └────────────┘  └────────────┘    ║
║                                                      ║
╚══════════════════════════════════════════════════════╝
```

---

## 🚀 Getting Started

1. **Open your Mac browser**
2. **Navigate to:** `https://10.0.0.26:8000/dashboard`
3. **Explore your sessions!**

---

**Your beautiful dashboard is ready! Open it now and explore your interview data!** 🎉
