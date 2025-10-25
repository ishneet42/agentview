/**
 * Recurte NeuroLens - Quest 3 WebXR HUD (Fixed)
 * Handles HTTPS and permission issues
 */

// Configuration
const GATEWAY_URL = window.location.protocol === 'https:'
    ? `wss://${window.location.hostname}:8000`
    : `ws://${window.location.hostname}:8000`;

const HUD_DISTANCE = 1.5;
const HUD_WIDTH = 1.0;
const HUD_HEIGHT = 0.6;

// State
let scene, camera, renderer, hudMesh;
let audioWs, hudWs;
let mediaStream, audioContext;
let isXRActive = false;

// HUD data
let currentPace = 0;
let currentTension = 0;
let currentCue = "Ready to start...";
let lastCueUpdate = Date.now();
let tensionHistory = [];

// Canvas
const canvas = document.getElementById('hudCanvas');
const ctx = canvas.getContext('2d');

// Initialize
window.addEventListener('DOMContentLoaded', init);

async function init() {
    updateStatus('Checking WebXR support...');

    // Check WebXR
    if (!navigator.xr) {
        updateStatus('⚠ WebXR not supported. Use Meta Quest 3 browser with HTTPS.');
        return;
    }

    try {
        const supported = await navigator.xr.isSessionSupported('immersive-vr');
        if (!supported) {
            updateStatus('⚠ VR not available. Check Quest browser settings.');
            return;
        }

        updateStatus('✓ WebXR supported. Setting up scene...');

        // Setup scene
        setupScene();

        updateStatus('✓ Ready! Click Start Session.');
        document.getElementById('startButton').disabled = false;

    } catch (err) {
        updateStatus('⚠ Error: ' + err.message);
        console.error('Init error:', err);
    }
}

function setupScene() {
    // Scene
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x1a1a2e);

    // Camera
    camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.set(0, 1.6, 0);

    // Renderer
    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.xr.enabled = true;
    document.body.appendChild(renderer.domElement);

    // HUD Billboard
    createHUDBillboard();

    // Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.6);
    scene.add(ambientLight);

    const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
    directionalLight.position.set(1, 2, 1);
    scene.add(directionalLight);

    // Start render loop
    renderer.setAnimationLoop(render);

    // Handle resize
    window.addEventListener('resize', onWindowResize);

    // Start button
    document.getElementById('startButton').addEventListener('click', startSession);

    updateStatus('✓ Scene ready!');
}

function createHUDBillboard() {
    // Render initial HUD
    renderHUD();

    // Canvas texture
    const texture = new THREE.CanvasTexture(canvas);
    texture.minFilter = THREE.LinearFilter;
    texture.magFilter = THREE.LinearFilter;

    // Material
    const material = new THREE.MeshBasicMaterial({
        map: texture,
        transparent: true,
        opacity: 0.95
    });

    // Geometry
    const geometry = new THREE.PlaneGeometry(HUD_WIDTH, HUD_HEIGHT);

    // Mesh
    hudMesh = new THREE.Mesh(geometry, material);
    hudMesh.position.set(0, 1.6, -HUD_DISTANCE);
    scene.add(hudMesh);
}

function renderHUD() {
    const w = canvas.width;
    const h = canvas.height;

    // Clear
    ctx.fillStyle = '#0f1419';
    ctx.fillRect(0, 0, w, h);

    // Border
    ctx.strokeStyle = '#3a86ff';
    ctx.lineWidth = 4;
    ctx.strokeRect(2, 2, w - 4, h - 4);

    // Title
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 24px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('NeuroLens Coach', w / 2, 40);

    // Coaching Cue
    const cueAge = (Date.now() - lastCueUpdate) / 1000;
    const cueAlpha = cueAge > 5 ? Math.max(0.3, 1 - (cueAge - 5) / 5) : 1.0;

    ctx.fillStyle = `rgba(255, 200, 87, ${cueAlpha})`;
    ctx.font = 'bold 18px sans-serif';
    wrapText(ctx, currentCue, w / 2, 80, w - 80, 26);

    // Pace Bar
    const barY = 160;
    const barHeight = 30;
    const barWidth = w - 100;
    const barX = 50;

    ctx.fillStyle = '#2a2a3e';
    ctx.fillRect(barX, barY, barWidth, barHeight);

    const paceRatio = Math.min(currentPace / 200, 1.0);
    const paceColor = getPaceColor(currentPace);
    ctx.fillStyle = paceColor;
    ctx.fillRect(barX, barY, barWidth * paceRatio, barHeight);

    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 2;
    ctx.strokeRect(barX, barY, barWidth, barHeight);

    ctx.fillStyle = '#ffffff';
    ctx.font = '16px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('Pace', barX, barY - 8);
    ctx.textAlign = 'right';
    ctx.fillText(`${currentPace.toFixed(0)} WPM`, barX + barWidth, barY - 8);

    // Tension Bar
    const tensionY = barY + 60;

    ctx.fillStyle = '#2a2a3e';
    ctx.fillRect(barX, tensionY, barWidth, barHeight);

    const tensionRatio = currentTension;
    const tensionColor = getTensionColor(currentTension);
    ctx.fillStyle = tensionColor;
    ctx.fillRect(barX, tensionY, barWidth * tensionRatio, barHeight);

    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 2;
    ctx.strokeRect(barX, tensionY, barWidth, barHeight);

    ctx.fillStyle = '#ffffff';
    ctx.font = '16px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('Tension', barX, tensionY - 8);
    ctx.textAlign = 'right';
    ctx.fillText(`${(currentTension * 100).toFixed(0)}%`, barX + barWidth, tensionY - 8);

    // Sparkline
    const sparkY = tensionY + 80;
    const sparkHeight = 100;

    ctx.strokeStyle = '#444';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(barX, sparkY + sparkHeight / 2);
    ctx.lineTo(barX + barWidth, sparkY + sparkHeight / 2);
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.font = '14px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('60s Recovery', barX, sparkY - 8);

    if (tensionHistory.length > 1) {
        ctx.strokeStyle = '#3a86ff';
        ctx.lineWidth = 3;
        ctx.beginPath();

        const step = barWidth / Math.max(tensionHistory.length - 1, 1);

        tensionHistory.forEach((t, i) => {
            const x = barX + i * step;
            const y = sparkY + sparkHeight - (t * sparkHeight);

            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });

        ctx.stroke();
    }

    // Update texture
    if (hudMesh) {
        hudMesh.material.map.needsUpdate = true;
    }
}

function wrapText(context, text, x, y, maxWidth, lineHeight) {
    const words = text.split(' ');
    let line = '';
    let currentY = y;

    for (let i = 0; i < words.length; i++) {
        const testLine = line + words[i] + ' ';
        const metrics = context.measureText(testLine);

        if (metrics.width > maxWidth && i > 0) {
            context.fillText(line, x, currentY);
            line = words[i] + ' ';
            currentY += lineHeight;
        } else {
            line = testLine;
        }
    }
    context.fillText(line, x, currentY);
}

function getPaceColor(pace) {
    if (pace < 105) return '#ff6b6b';
    if (pace > 155) return '#ff9f43';
    return '#51cf66';
}

function getTensionColor(tension) {
    if (tension < 0.30) return '#74b9ff';
    if (tension > 0.65) return '#ff6b6b';
    return '#51cf66';
}

async function startSession() {
    document.getElementById('startButton').disabled = true;
    updateStatus('Requesting microphone permission...');

    try {
        // Request microphone
        mediaStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                channelCount: 1,
                sampleRate: 16000,
                echoCancellation: true,
                noiseSuppression: true
            }
        });

        updateStatus('Microphone ready. Entering VR...');

        // Simulate some data for demo
        startDemo();

        // Enter VR
        const session = await navigator.xr.requestSession('immersive-vr', {
            requiredFeatures: ['local-floor']
        });

        await renderer.xr.setSession(session);
        isXRActive = true;
        document.body.classList.add('xr-active');

        updateStatus('✓ Session active in VR!');

    } catch (err) {
        console.error('Session start failed:', err);
        updateStatus(`Error: ${err.message}`);
        document.getElementById('startButton').disabled = false;
    }
}

function startDemo() {
    // Demo mode - simulate metrics
    let pace = 100;
    let tension = 0.3;

    setInterval(() => {
        pace = Math.min(pace + Math.random() * 10, 160);
        tension = Math.min(tension + Math.random() * 0.1, 0.9);

        currentPace = pace;
        currentTension = tension;

        // Update cue based on metrics
        if (pace > 155 && tension > 0.65) {
            currentCue = "Pause two seconds; breathe.";
        } else if (pace > 155) {
            currentCue = "Slow down slightly.";
        } else if (tension > 0.65) {
            currentCue = "Breathe, slow cadence.";
        } else if (pace >= 105 && pace <= 155 && tension >= 0.35 && tension <= 0.60) {
            currentCue = "Great composure—keep this rhythm.";
        } else if (pace < 105) {
            currentCue = "Increase pace slightly.";
        }

        lastCueUpdate = Date.now();

        tensionHistory.push(tension);
        if (tensionHistory.length > 60) {
            tensionHistory.shift();
        }

        renderHUD();
    }, 2000);
}

function render(time, frame) {
    // Make HUD face camera
    if (hudMesh && camera) {
        hudMesh.lookAt(camera.position);
    }

    renderer.render(scene, camera);
}

function onWindowResize() {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
}

function updateStatus(msg) {
    const statusEl = document.getElementById('status');
    if (statusEl) {
        statusEl.textContent = msg;
    }
    console.log('STATUS:', msg);
}

function updateDebug(msg) {
    const debugEl = document.getElementById('debug');
    if (debugEl) {
        debugEl.textContent = msg;
    }
}
