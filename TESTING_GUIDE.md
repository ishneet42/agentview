# Testing Guide - Verifying All Fixes

**Quick guide to test all the improvements made to Recurte NeuroLens**

---

## 🚀 Quick Start (5 minutes)

### 1. **Verify Dependencies**
```bash
cd backend
pip install -r requirements.txt
```

**Expected:** All packages install successfully, including `chromadb`

---

### 2. **Run Unit Tests**
```bash
pip install -r requirements-test.txt
pytest tests/ -v
```

**Expected Output:**
```
tests/test_coach_agent.py::TestPaceBuckets::test_slow_pace_lower_bound PASSED
tests/test_coach_agent.py::TestPaceBuckets::test_ok_pace_middle PASSED
tests/test_tension_agent.py::TestSigmoid::test_sigmoid_zero PASSED
tests/test_tension_agent.py::TestTensionScoring::test_normal_speaking PASSED
...
==================== 40+ tests passed ====================
```

---

### 3. **Start the System**
```bash
cd ..
docker-compose up -d
```

**Expected:** All 8 containers start successfully

---

### 4. **Check Health**
```bash
# Wait 10 seconds for startup
sleep 10

# Check gateway health
curl http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "service": "Recurte NeuroLens Gateway",
  "version": "1.0.0",
  "uptime_seconds": 10.5,
  "demo_mode": true,
  "metrics": {
    "active_sessions": 0,
    "hud_subscribers": 0,
    "audio_queue_size": 0,
    "hud_queue_size": 0
  },
  "storage": {
    "enabled": false,
    "type": "disabled"
  }
}
```

---

### 5. **Check Readiness**
```bash
curl http://localhost:8000/health/ready
```

**Expected Response:**
```json
{
  "status": "ready",
  "checks": {
    "gateway": true,
    "storage": true,
    "queues": true
  }
}
```

---

## 🔍 Detailed Testing

### **Test 1: Security - CORS Validation**

**Test wildcard CORS is removed:**
```bash
# Check that ALLOWED_ORIGINS is required
grep "ALLOWED_ORIGINS not set" backend/gateway.py
```

**Expected:** Should find the warning message

**Test actual CORS behavior:**
```bash
# Start gateway (if not running)
python backend/gateway.py &

# Try request from unauthorized origin
curl -H "Origin: http://malicious-site.com" \
     -H "Access-Control-Request-Method: POST" \
     -X OPTIONS http://localhost:8000/start_session

# Should NOT return Access-Control-Allow-Origin: *
```

---

### **Test 2: Queue Size Limits**

**Check queue configuration:**
```bash
grep "maxsize" backend/gateway.py
```

**Expected Output:**
```python
audio_queue = asyncio.Queue(maxsize=100)
hud_data_queue = asyncio.Queue(maxsize=50)
```

---

### **Test 3: Logging Framework**

**Check logs are structured:**
```bash
docker-compose logs gateway | head -20
```

**Expected Format:**
```
2024-10-25 04:30:15 - gateway - INFO - ✓ CORS enabled for origins: ['http://localhost:5500']
2024-10-25 04:30:15 - gateway - INFO - ✓ Gateway started with DEMO MODE
```

---

### **Test 4: Health Checks**

**Test gateway health:**
```bash
curl http://localhost:8000/health | jq
```

**Test readiness probe:**
```bash
curl http://localhost:8000/health/ready | jq
```

**Test root endpoint:**
```bash
curl http://localhost:8000/ | jq
```

---

### **Test 5: Docker Resource Limits**

**Check resource configuration:**
```bash
docker-compose config | grep -A 3 "resources:"
```

**Expected:**
```yaml
resources:
  limits:
    cpus: '1.0'
    memory: 536870912  # 512M in bytes
```

**Check actual resource usage:**
```bash
docker stats --no-stream
```

---

### **Test 6: Unit Test Coverage**

**Run with coverage report:**
```bash
cd backend
pytest tests/ --cov=agents --cov-report=term-missing
```

**Expected:**
```
tests/test_coach_agent.py ................ PASSED
tests/test_tension_agent.py ............. PASSED

---------- coverage: platform darwin, python 3.11 -----------
Name                           Stmts   Miss  Cover   Missing
------------------------------------------------------------
agents/coach_agent.py            120     30    75%   45-55, 89-95
agents/tension_agent.py           85     15    82%   23-28, 145-150
------------------------------------------------------------
TOTAL                            205     45    78%
```

---

### **Test 7: Frontend Organization**

**Check production files:**
```bash
ls frontend/
```

**Expected:**
```
index.html
app.js
style.css
three.min.js
server.py
archive/  ← Test files moved here
```

**Check archive:**
```bash
ls frontend/archive/
```

**Expected:**
```
README.md
app-debug.js
app-fixed.js
debug.html
... (other test files)
```

---

### **Test 8: ASI:One Integration**

**Check implementation is complete:**
```bash
grep -A 20 "def delegate_to_asi_one" backend/gateway.py
```

**Expected:** Full implementation, no TODO comments

---

### **Test 9: Session Lifecycle**

**Create a session:**
```bash
SESSION_ID=$(curl -s -X POST http://localhost:8000/start_session \
  -H "Content-Type: application/json" \
  -d '{"use_asi_one": false}' | jq -r '.session_id')

echo "Session ID: $SESSION_ID"
```

**Check session exists:**
```bash
curl http://localhost:8000/health | jq '.metrics.active_sessions'
```

**Expected:** `1`

**End session:**
```bash
curl -X POST http://localhost:8000/end_session/$SESSION_ID | jq
```

**Expected Response:**
```json
{
  "status": "completed",
  "aggregates": {
    "session_id": "abc12345",
    "avg_pace": 0,
    "peak_pace": 0,
    "avg_tension": 0,
    "peak_tension": 0,
    ...
  }
}
```

---

### **Test 10: WebSocket Connections**

**Test HUD WebSocket:**
```bash
# Install websocat if needed: brew install websocat
websocat ws://localhost:8000/ws/hud
```

**Expected:** Receives JSON updates every 1-2 seconds:
```json
{"pace_wpm": 128.5, "tension": 0.45, "cue": "Great composure—keep this rhythm.", ...}
```

Press Ctrl+C to exit

---

## 📊 Integration Test Suite

**Run the existing integration tests:**
```bash
python test_system.py
```

**Expected:**
```
============================================================
RECURTE NEUROLENS SYSTEM TEST
============================================================

TEST: Gateway Health Check
✅ PASSED: Gateway Health Check

TEST: Session Creation
✅ PASSED: Session Creation

TEST: WebSocket HUD Connection
✅ PASSED: WebSocket HUD Connection

... (more tests)

============================================================
TEST SUMMARY
============================================================
Total:  8
Passed: 8 ✅
Failed: 0 ❌
============================================================

🎉 All tests passed! System is ready.
```

---

## 🐛 Common Issues & Solutions

### Issue: ChromaDB Import Error

**Problem:**
```
ImportError: cannot import name 'chromadb'
```

**Solution:**
```bash
pip install chromadb>=0.4.0
```

---

### Issue: Port Already in Use

**Problem:**
```
Error: port 8000 already allocated
```

**Solution:**
```bash
# Stop existing containers
docker-compose down

# Or kill process on port 8000
lsof -ti:8000 | xargs kill -9

# Restart
docker-compose up -d
```

---

### Issue: Health Check Fails

**Problem:**
```
curl: (7) Failed to connect to localhost port 8000
```

**Solution:**
```bash
# Check if gateway is running
docker-compose ps

# Check logs
docker-compose logs gateway

# Restart if needed
docker-compose restart gateway
```

---

### Issue: Tests Fail with Import Errors

**Problem:**
```
ModuleNotFoundError: No module named 'agents'
```

**Solution:**
```bash
# Install dependencies
cd backend
pip install -r requirements-test.txt

# Run from backend directory
pytest tests/ -v
```

---

## ✅ Verification Checklist

Use this checklist to ensure all fixes are working:

- [ ] Dependencies install without errors
- [ ] Unit tests pass (40+ tests)
- [ ] Docker containers start successfully
- [ ] Health check returns 200 OK
- [ ] Readiness probe returns ready status
- [ ] Logs show structured format
- [ ] CORS validation is active
- [ ] Queue size limits are configured
- [ ] Frontend files are organized
- [ ] ASI:One integration is complete
- [ ] Session lifecycle works
- [ ] WebSocket connections work
- [ ] Integration tests pass

---

## 🎯 Performance Benchmarks

### Expected Performance:

**Response Times:**
- `/health`: < 10ms
- `/start_session`: < 50ms
- `/end_session`: < 100ms
- WebSocket latency: < 500ms

**Resource Usage:**
- Gateway: ~200MB RAM, < 20% CPU
- Agents: ~100MB RAM each, < 10% CPU each
- Total: ~1GB RAM, < 50% CPU

**Test:**
```bash
# Response time test
time curl http://localhost:8000/health

# Load test (requires apache bench)
ab -n 100 -c 10 http://localhost:8000/health
```

---

## 📝 Next Steps

After verifying all fixes:

1. **Commit changes:**
```bash
git add .
git commit -m "fix: resolve all critical and important issues

- Add chromadb dependency
- Remove wildcard CORS
- Add queue size limits
- Complete ASI:One integration
- Add health check endpoints
- Add comprehensive unit tests
- Configure Docker resource limits
- Organize frontend files
- Implement structured logging
"
```

2. **Tag release:**
```bash
git tag -a v1.1.0 -m "Production-ready release with all fixes"
git push origin v1.1.0
```

3. **Deploy to production:**
```bash
docker-compose -f docker-compose.prod.yml up -d
```

---

## 🏆 Success Criteria

Your system is ready when:

✅ All 40+ unit tests pass  
✅ All 8 integration tests pass  
✅ Health check returns healthy status  
✅ No security warnings in logs  
✅ Resource limits are enforced  
✅ Proper logging is active  

**Status: READY FOR PRODUCTION** ✅

---

**Last Updated:** October 25, 2024  
**Test Duration:** ~5 minutes for quick start, ~15 minutes for full suite
