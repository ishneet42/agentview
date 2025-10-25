# Recurte NeuroLens - Prioritized Improvement Plan

**Created:** October 25, 2024  
**Priority System:** 🔴 Critical | 🟡 Important | 🟢 Enhancement

---

## 🔴 Critical (Fix Immediately)

### 1. Fix Dependency Issues ⏱️ 1 hour

**Problem:** Multiple requirements files with conflicting versions.

**Actions:**
```bash
# Update backend/requirements.txt
# Add missing dependencies and standardize versions
```

**File Changes:**
- `backend/requirements.txt` - Add chromadb, standardize uagents version
- Test with: `pip install -r backend/requirements.txt`

**Specific Fix:**
```txt
fastapi==0.104.1
uvicorn[standard]==0.24.0
websockets==12.0
numpy==1.26.2
deepgram-sdk==3.2.0
uagents==0.12.0  # ← Standardize this
rich==13.7.0
python-dotenv==1.0.0
aiohttp==3.9.1
chromadb>=0.4.0  # ← ADD THIS
librosa>=0.10.0
soundfile>=0.12.0
scipy>=1.11.0
```

### 2. Consolidate Frontend Files ⏱️ 2 hours

**Problem:** 15+ HTML/JS files, unclear which is production.

**Actions:**
1. Identify primary files: `index.html` and `app.js`
2. Create archive folder: `frontend/archive/`
3. Move test files: `*-test.html`, `*-debug.js`, `*-fixed.*` to archive
4. Update README to reference only production files

**Commands:**
```bash
cd frontend
mkdir archive
mv *-test.html *-debug.* *-fixed.* diagnostic.html archive/
# Keep only: index.html, app.js, style.css, three.min.js, server.py
```

### 3. Remove Wildcard CORS ⏱️ 30 minutes

**Problem:** `allowed_origins = "*"` is security risk.

**Fix in `backend/gateway.py`:**
```python
# Line 31 - Change from:
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")

# To:
allowed_origins_str = os.getenv("ALLOWED_ORIGINS", "")
if not allowed_origins_str:
    raise ValueError("ALLOWED_ORIGINS must be set in .env file")
allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")]
```

**Update `.env.sample`:**
```bash
# Add clear instructions
ALLOWED_ORIGINS=http://192.168.1.100:5500,http://localhost:5500
```

### 4. Add Queue Size Limits ⏱️ 15 minutes

**Problem:** Unbounded queues can cause memory leaks.

**Fix in `backend/gateway.py` line 43-44:**
```python
# Change from:
audio_queue = asyncio.Queue()
hud_data_queue = asyncio.Queue()

# To:
audio_queue = asyncio.Queue(maxsize=100)  # ~2 seconds at 50ms chunks
hud_data_queue = asyncio.Queue(maxsize=50)  # ~75 seconds at 1.5s intervals
```

---

## 🟡 Important (Fix Within 1 Week)

### 5. Complete or Remove ASI:One Integration ⏱️ 4 hours

**Problem:** TODO comment at `backend/gateway.py:409`

**Option A: Complete Integration**
```python
async def delegate_to_asi_one(session_id: str):
    """Use ASI:One to orchestrate parallel agent execution"""
    asi_api_key = os.getenv("ASI_API_KEY")
    if not asi_api_key:
        return
    
    try:
        async with aiohttp.ClientSession() as session:
            # Create execution plan
            plan = {
                "session_id": session_id,
                "workflow": {
                    "parallel": ["stt_agent", "feature_agent", "trigger_agent"],
                    "sequential": ["tension_agent", "coach_agent", "broadcaster_agent"]
                }
            }
            
            async with session.post(
                "https://api.asi1.ai/v1/orchestrate",
                json=plan,
                headers={"Authorization": f"Bearer {asi_api_key}"}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"✓ ASI:One orchestration started: {data.get('plan_id')}")
                else:
                    print(f"✗ ASI:One orchestration failed: {resp.status}")
    except Exception as e:
        print(f"✗ ASI:One error: {e}")
```

**Option B: Remove Feature (Simpler)**
```python
# Delete lines 393-409 in gateway.py
# Remove use_asi_one parameter from SessionRequest
# Remove ASI_API_KEY from .env.sample
```

### 6. Add Health Check Endpoints ⏱️ 1 hour

**Add to `backend/gateway.py`:**
```python
@app.get("/health")
async def health_check():
    """Comprehensive health check"""
    return {
        "status": "healthy",
        "service": "Recurte NeuroLens Gateway",
        "version": "1.0.0",
        "uptime": time.time() - startup_time,
        "active_sessions": len(active_sessions),
        "hud_subscribers": len(hud_subscribers),
        "queue_sizes": {
            "audio": audio_queue.qsize(),
            "hud": hud_data_queue.qsize()
        },
        "storage": {
            "enabled": storage.enabled,
            "type": "chromadb" if storage.enabled else "disabled"
        }
    }

@app.get("/health/ready")
async def readiness_check():
    """Kubernetes-style readiness probe"""
    # Check critical dependencies
    checks = {
        "gateway": True,
        "storage": storage.enabled or True,  # Optional
        "agents": await check_agents_accessible()
    }
    
    if all(checks.values()):
        return {"status": "ready", "checks": checks}
    else:
        raise HTTPException(status_code=503, detail=checks)
```

**Update docker-compose.yml:**
```yaml
services:
  gateway:
    # ... existing config ...
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

### 7. Improve Error Handling ⏱️ 3 hours

**Add to `backend/gateway.py`:**
```python
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
import traceback

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler"""
    print(f"✗ Unhandled exception: {exc}")
    traceback.print_exc()
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": str(exc) if os.getenv("DEBUG") else "An error occurred",
            "path": str(request.url)
        }
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP exception handler with better formatting"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "path": str(request.url)
        }
    )
```

**Add WebSocket reconnection logic in `frontend/app.js`:**
```javascript
function connectHudWebSocket() {
    let reconnectAttempts = 0;
    const maxReconnectAttempts = 5;
    
    function connect() {
        hudWs = new WebSocket(`${GATEWAY_URL}/ws/hud`);
        
        hudWs.onopen = () => {
            console.log('✓ HUD WebSocket connected');
            reconnectAttempts = 0;
        };
        
        hudWs.onerror = (error) => {
            console.error('✗ HUD WebSocket error:', error);
        };
        
        hudWs.onclose = () => {
            console.log('✗ HUD WebSocket disconnected');
            
            if (reconnectAttempts < maxReconnectAttempts) {
                reconnectAttempts++;
                const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
                console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttempts}/${maxReconnectAttempts})`);
                setTimeout(connect, delay);
            } else {
                updateStatus('⚠ Connection lost. Refresh page.');
            }
        };
        
        hudWs.onmessage = (event) => {
            handleHUDUpdate(JSON.parse(event.data));
        };
    }
    
    connect();
}
```

### 8. Add Unit Tests ⏱️ 8 hours

**Create `backend/tests/` directory:**
```bash
mkdir -p backend/tests
touch backend/tests/__init__.py
```

**Create `backend/tests/test_tension_agent.py`:**
```python
import pytest
from agents.tension_agent import compute_tension_score, Features, TriggerMetrics

def test_tension_score_normal():
    """Test tension calculation with normal values"""
    features = Features(
        pace_wpm=130.0,
        pause_ratio=0.2,
        loudness_var=0.3,
        pitch_instability=0.4,
        created_at="2024-01-01T00:00:00"
    )
    triggers = TriggerMetrics(
        trigger_rate_per_min=5.0,
        trigger_ratio=0.05,
        total_triggers=5,
        total_words=100,
        recent_triggers=[],
        created_at="2024-01-01T00:00:00"
    )
    
    result = compute_tension_score(features, triggers)
    
    assert 0 <= result["tension"] <= 1
    assert "components" in result
    assert result["tension"] < 0.65  # Should be in normal range

def test_tension_score_high_stress():
    """Test tension with high stress indicators"""
    features = Features(
        pace_wpm=180.0,  # Very fast
        pause_ratio=0.5,  # Many pauses
        loudness_var=0.8,  # Very inconsistent
        pitch_instability=0.9,  # Very unstable
        created_at="2024-01-01T00:00:00"
    )
    triggers = TriggerMetrics(
        trigger_rate_per_min=25.0,  # Lots of fillers
        trigger_ratio=0.25,
        total_triggers=25,
        total_words=100,
        recent_triggers=[],
        created_at="2024-01-01T00:00:00"
    )
    
    result = compute_tension_score(features, triggers)
    
    assert result["tension"] > 0.7  # Should be high

def test_tension_score_calm():
    """Test tension with calm indicators"""
    features = Features(
        pace_wpm=130.0,
        pause_ratio=0.1,
        loudness_var=0.1,
        pitch_instability=0.1,
        created_at="2024-01-01T00:00:00"
    )
    triggers = TriggerMetrics(
        trigger_rate_per_min=1.0,
        trigger_ratio=0.01,
        total_triggers=1,
        total_words=100,
        recent_triggers=[],
        created_at="2024-01-01T00:00:00"
    )
    
    result = compute_tension_score(features, triggers)
    
    assert result["tension"] < 0.4  # Should be low
```

**Create `backend/tests/test_coach_agent.py`:**
```python
import pytest
from agents.coach_agent import get_pace_bucket, get_tension_bucket, select_cue

def test_pace_buckets():
    assert get_pace_bucket(100) == "slow"
    assert get_pace_bucket(130) == "ok"
    assert get_pace_bucket(160) == "fast"

def test_tension_buckets():
    assert get_tension_bucket(0.2) == "low"
    assert get_tension_bucket(0.5) == "ok"
    assert get_tension_bucket(0.8) == "high"

def test_cue_selection():
    cue = select_cue("ok", "ok")
    assert isinstance(cue, str)
    assert len(cue.split()) <= 12  # Max 12 words

def test_all_matrix_combinations():
    """Ensure all 9 combinations have cues"""
    pace_buckets = ["slow", "ok", "fast"]
    tension_buckets = ["low", "ok", "high"]
    
    for pace in pace_buckets:
        for tension in tension_buckets:
            cue = select_cue(pace, tension)
            assert cue is not None
            assert len(cue) > 0
```

**Run tests:**
```bash
cd backend
pip install pytest pytest-asyncio
pytest tests/ -v
```

### 9. Add Docker Resource Limits ⏱️ 30 minutes

**Update `docker-compose.yml`:**
```yaml
services:
  gateway:
    # ... existing config ...
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 512M
        reservations:
          cpus: '0.5'
          memory: 256M
    restart: unless-stopped
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

  # Apply similar limits to all agents
  stt_agent:
    # ...
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 256M
    restart: unless-stopped
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

---

## 🟢 Enhancements (Nice to Have)

### 10. Add Logging Framework ⏱️ 2 hours

**Create `backend/logger.py`:**
```python
import logging
import sys
from datetime import datetime

def setup_logger(name: str, level=logging.INFO):
    """Configure structured logging"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    
    logger.addHandler(handler)
    return logger
```

**Use in `backend/gateway.py`:**
```python
from logger import setup_logger

logger = setup_logger("gateway")

# Replace print statements:
logger.info(f"✓ Session {session_id} started")
logger.error(f"✗ Audio WebSocket error: {e}")
logger.warning(f"⚠ ChromaDB not installed")
```

### 11. Add Prometheus Metrics ⏱️ 4 hours

**Install:**
```bash
pip install prometheus-client
```

**Add to `backend/gateway.py`:**
```python
from prometheus_client import Counter, Histogram, Gauge, generate_latest

# Metrics
requests_total = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint'])
session_duration = Histogram('session_duration_seconds', 'Session duration in seconds')
active_sessions_gauge = Gauge('active_sessions', 'Number of active sessions')
hud_update_latency = Histogram('hud_update_latency_seconds', 'HUD update latency')

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(generate_latest(), media_type="text/plain")

# Update metrics in handlers:
@app.post("/start_session")
async def start_session(request: SessionRequest):
    requests_total.labels(method='POST', endpoint='/start_session').inc()
    # ... existing code ...
    active_sessions_gauge.set(len(active_sessions))
```

### 12. Add Session Persistence ⏱️ 4 hours

**Option: Add Redis for session state**
```bash
# docker-compose.yml
redis:
  image: redis:7-alpine
  ports:
    - "6379:6379"
  volumes:
    - redis_data:/data

volumes:
  redis_data:
```

**Update session storage:**
```python
import aioredis

redis = await aioredis.create_redis_pool('redis://redis:6379')

async def save_session_state(session_id: str, data: dict):
    await redis.set(f"session:{session_id}", json.dumps(data))
    await redis.expire(f"session:{session_id}", 86400)  # 24h TTL

async def get_session_state(session_id: str):
    data = await redis.get(f"session:{session_id}")
    return json.loads(data) if data else None
```

### 13. Add Frontend Build Process ⏱️ 3 hours

**Create `frontend/package.json`:**
```json
{
  "name": "recurte-neurolens-frontend",
  "version": "1.0.0",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "devDependencies": {
    "vite": "^5.0.0"
  }
}
```

**Create `frontend/vite.config.js`:**
```javascript
import { defineConfig } from 'vite'

export default defineConfig({
  server: {
    port: 5500,
    https: true
  },
  build: {
    outDir: 'dist',
    minify: 'terser'
  }
})
```

### 14. Add API Documentation ⏱️ 2 hours

**Update `backend/gateway.py`:**
```python
from fastapi.openapi.utils import get_openapi

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="Recurte NeuroLens API",
        version="1.0.0",
        description="Real-time speech coaching system for Meta Quest 3",
        routes=app.routes,
    )
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# Add to each endpoint:
@app.post("/start_session", response_model=SessionResponse, tags=["Sessions"])
async def start_session(request: SessionRequest):
    """
    Start a new coaching session
    
    - **use_asi_one**: Enable ASI:One orchestration (optional)
    
    Returns session_id and status
    """
```

**Access docs at:** `http://localhost:8000/docs`

### 15. Add CI/CD Pipeline ⏱️ 4 hours

**Create `.github/workflows/ci.yml`:**
```yaml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        cd backend
        pip install -r requirements.txt
        pip install pytest pytest-asyncio
    
    - name: Run tests
      run: |
        cd backend
        pytest tests/ -v
    
    - name: Lint
      run: |
        pip install ruff
        ruff check backend/
  
  build:
    runs-on: ubuntu-latest
    needs: test
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Build Docker images
      run: docker-compose build
    
    - name: Test Docker containers
      run: |
        docker-compose up -d
        sleep 10
        curl -f http://localhost:8000/health || exit 1
        docker-compose down
```

---

## 📋 Quick Wins Checklist

Complete these in 1-2 hours for immediate improvement:

- [ ] Add `chromadb` to `requirements.txt`
- [ ] Standardize `uagents` version across all requirements files
- [ ] Remove unused imports (`time`, `JSONResponse` in gateway.py)
- [ ] Add queue size limits (maxsize=100, maxsize=50)
- [ ] Move test HTML files to `frontend/archive/`
- [ ] Update `.env.sample` with better comments
- [ ] Add `/health` endpoint
- [ ] Remove wildcard CORS or add warning comment
- [ ] Add restart policy to docker-compose.yml
- [ ] Update CURRENT_STATUS.md with current date

---

## 📊 Progress Tracking

**Week 1:**
- [ ] Critical issues (1-4)
- [ ] Health checks (#6)
- [ ] Basic tests (#8)

**Week 2:**
- [ ] Error handling (#7)
- [ ] ASI:One decision (#5)
- [ ] Docker improvements (#9)

**Week 3:**
- [ ] Logging (#10)
- [ ] Monitoring (#11)
- [ ] Session persistence (#12)

**Week 4:**
- [ ] Frontend build (#13)
- [ ] API docs (#14)
- [ ] CI/CD (#15)

---

## 🎯 Success Metrics

Track these to measure improvement:

- **Test Coverage:** Target 80%
- **Response Time:** < 100ms for /health
- **HUD Latency:** < 500ms end-to-end
- **Uptime:** > 99.9% for demo period
- **Memory Usage:** < 512MB per container
- **CPU Usage:** < 50% under normal load

---

**Priority Legend:**
- 🔴 **Critical:** Must fix for production use
- 🟡 **Important:** Should fix within 1-2 weeks
- 🟢 **Enhancement:** Nice to have, improves quality

---

**Generated:** October 25, 2024  
**Next Review:** After completing Week 1 tasks
