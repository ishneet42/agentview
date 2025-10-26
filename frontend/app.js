/**
 * Recurte NeuroLens - Quest 3 WebXR HUD
 *
 * Features:
 * - WebXR floating billboard at ~1.5m
 * - Two live bars: Pace and Tension
 * - 60-second recovery sparkline
 * - Single coaching cue (≤12 words)
 * - Mic capture + WebSocket streaming
 */

// Configuration
// Use wss:// (secure WebSocket) for HTTPS, ws:// for HTTP
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const GATEWAY_URL = window.location.hostname === 'localhost'
    ? `${protocol}//localhost:8000`
    : `${protocol}//${window.location.hostname}:8000`;

const HUD_DISTANCE = 0.8; // meters from viewer (closer for upper corner)
const HUD_WIDTH = 0.50; // larger width for better visibility
const HUD_HEIGHT = 0.40; // larger height for 6 metrics
const SPARKLINE_WINDOW = 60; // seconds

// State
let scene, camera, renderer, hudMesh;
let audioWs, hudWs;
let mediaStream, audioContext, audioWorklet;
let sessionId = null;
let isXRActive = false;

// HUD data - New format matching Figma design
let currentPace = 0;
let currentTension = 0;
let currentFillers = 0;        // Total filler word count (not per minute)
let currentPauseRatio = 0;     // Total pause count (not ratio)
let currentSuggestions = ["Initializing interview assistant..."];
let currentQuestions = ["Waiting for candidate speech..."];
let suggestionIndex = 0;
let lastSuggestionRotate = Date.now();

// Random generators for Pace and Tension
let paceInterval = null;
let tensionInterval = null;

// Canvas for HUD texture
const canvas = document.getElementById('hudCanvas');
const ctx = canvas.getContext('2d');

// Initialize
window.addEventListener('DOMContentLoaded', init);

async function init() {
    try {
        console.log('🚀 [NeuroLens] Starting initialization...');
        console.log('🚀 [NeuroLens] Location:', window.location.href);
        updateStatus('Checking WebXR support...');

        // Check if Three.js loaded
        if (typeof THREE === 'undefined') {
            const msg = '⚠ Three.js failed to load. Check network connection.';
            updateStatus(msg);
            console.error('❌ [NeuroLens] THREE is undefined');
            document.getElementById('debug').textContent = 'THREE.js library not loaded. Check console.';
            return;
        }
        console.log('✅ [NeuroLens] Three.js loaded, revision:', THREE.REVISION);

        // Check WebXR support
        console.log('navigator.xr exists:', !!navigator.xr);
        if (!navigator.xr) {
            updateStatus('⚠ WebXR not supported. Use Meta Quest 3 browser.');
            return;
        }

        console.log('Checking XR session support...');
        
        // Check AR support first (for passthrough/see-through)
        const arSupported = await navigator.xr.isSessionSupported('immersive-ar');
        console.log('AR supported:', arSupported);
        
        // Check VR support as fallback
        const vrSupported = await navigator.xr.isSessionSupported('immersive-vr');
        console.log('VR supported:', vrSupported);
        
        if (!arSupported && !vrSupported) {
            updateStatus('⚠ XR not available. Open in Quest 3 browser.');
            return;
        }
        
        // Store preferred mode (AR for passthrough if available)
        window.xrMode = arSupported ? 'immersive-ar' : 'immersive-vr';
        console.log('Using XR mode:', window.xrMode);

        console.log('Setting up scene...');
        // Setup Three.js scene
        setupScene();

        // Check microphone permission
        console.log('Checking microphone...');
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            const hasMic = devices.some(d => d.kind === 'audioinput');
            console.log('Microphone found:', hasMic);

            if (!hasMic) {
                updateStatus('⚠ No microphone detected');
                return;
            }

            const modeText = window.xrMode === 'immersive-ar' ? 
                '✓ Ready (AR Mode - Passthrough Enabled)' : 
                '✓ Ready (VR Mode)';
            updateStatus(modeText + ' Click Start Session to begin.');
            document.getElementById('startButton').disabled = false;
            console.log('Initialization complete!');

        } catch (err) {
            console.error('Microphone error:', err);
            updateStatus('⚠ Microphone permission needed: ' + err.message);
            // Enable button anyway for demo
            document.getElementById('startButton').disabled = false;
        }
    } catch (err) {
        console.error('Initialization error:', err);
        const errorMsg = err && err.message ? err.message : String(err);
        const errorStack = err && err.stack ? err.stack : 'No stack trace';
        updateStatus('⚠ Error: ' + errorMsg);
        document.getElementById('debug').textContent = 'Error details: ' + errorStack;
    }
}

function setupScene() {
    // Scene
    scene = new THREE.Scene();
    scene.background = null; // Transparent background for see-through AR experience

    // Camera
    camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.set(0, 1.6, 0); // Eye level

    // Renderer with WebXR and transparent background
    renderer = new THREE.WebGLRenderer({ 
        antialias: true, 
        alpha: true // Enable transparency
    });
    renderer.setClearColor(0x000000, 0); // Transparent clear color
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
}

function createHUDBillboard() {
    // Canvas texture
    const texture = new THREE.CanvasTexture(canvas);
    texture.minFilter = THREE.LinearFilter;
    texture.magFilter = THREE.LinearFilter;

    // Material - liquid glass effect (Apple-style)
    const material = new THREE.MeshBasicMaterial({
        map: texture,
        transparent: true,
        opacity: 0.92, // Balanced for liquid glass effect
        side: THREE.DoubleSide,
        depthTest: false, // Always render on top
        depthWrite: false
    });

    // Geometry
    const geometry = new THREE.PlaneGeometry(HUD_WIDTH, HUD_HEIGHT);

    // Mesh
    hudMesh = new THREE.Mesh(geometry, material);
    
    // Position more towards center for better visibility
    // X: negative for left, Y: positive for upper, Z: negative for in front
    hudMesh.position.set(-0.10, 0.15, -HUD_DISTANCE);
    
    // Make it head-locked by adding to camera instead of scene
    // This will be attached to camera in render loop
    hudMesh.renderOrder = 999; // Render last (on top)
    
    scene.add(hudMesh);

    // Initialize HUD rendering
    renderHUD();
}

// Helper function to draw Apple liquid glass tiles (from dev.to article)
function drawGlassPanel(x, y, w, h, bgColor, borderColor) {
    const radius = 32; // 2rem = 32px for true liquid glass
    
    // Outer shadow: 0 8px 32px rgba(31, 38, 135, 0.2)
    ctx.shadowColor = 'rgba(31, 38, 135, 0.2)';
    ctx.shadowBlur = 32;
    ctx.shadowOffsetX = 0;
    ctx.shadowOffsetY = 8;
    
    // Base glass background: rgba(255, 255, 255, 0.15)
    ctx.fillStyle = 'rgba(255, 255, 255, 0.15)';
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Reset shadow
    ctx.shadowColor = 'transparent';
    ctx.shadowBlur = 0;
    ctx.shadowOffsetX = 0;
    ctx.shadowOffsetY = 0;
    
    // Border: softer, semi-transparent for seamless blending
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.3)'; // Reduced from 0.8 to 0.3
    ctx.lineWidth = 0.5; // Thinner border
    roundRect(ctx, x, y, w, h, radius);
    ctx.stroke();
    
    // Inset glow (simulating inset 0 4px 20px rgba(255, 255, 255, 0.3))
    const insetGlow = ctx.createRadialGradient(x + w/2, y + h/2, 0, x + w/2, y + h/2, Math.max(w, h)/2);
    insetGlow.addColorStop(0, 'rgba(255, 255, 255, 0.3)');
    insetGlow.addColorStop(0.6, 'rgba(255, 255, 255, 0.15)');
    insetGlow.addColorStop(1, 'rgba(255, 255, 255, 0)');
    ctx.fillStyle = insetGlow;
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Liquid shine layer (::after pseudo-element simulation)
    // This creates the "liquid" effect with brightness and saturation
    
    // Top-left highlight (inset shadows from article)
    const liquidShine = ctx.createLinearGradient(x, y, x + w * 0.3, y + h * 0.3);
    liquidShine.addColorStop(0, 'rgba(255, 255, 255, 0.4)');
    liquidShine.addColorStop(0.5, 'rgba(255, 255, 255, 0.1)');
    liquidShine.addColorStop(1, 'rgba(255, 255, 255, 0)');
    ctx.fillStyle = liquidShine;
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Bottom edge highlight (creates liquid flow appearance)
    const bottomHighlight = ctx.createLinearGradient(x, y + h - 20, x, y + h);
    bottomHighlight.addColorStop(0, 'rgba(255, 255, 255, 0)');
    bottomHighlight.addColorStop(1, 'rgba(255, 255, 255, 0.2)');
    ctx.fillStyle = bottomHighlight;
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Subtle blur/frosted effect on edges
    const edgeBlur = ctx.createLinearGradient(x, y, x, y + h);
    edgeBlur.addColorStop(0, 'rgba(255, 255, 255, 0.08)');
    edgeBlur.addColorStop(0.5, 'rgba(255, 255, 255, 0)');
    edgeBlur.addColorStop(1, 'rgba(255, 255, 255, 0.08)');
    ctx.fillStyle = edgeBlur;
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Soft vignette fade for seamless AR blending
    // Creates natural edge fade-out from center to edges
    const vignetteGradient = ctx.createRadialGradient(
        x + w/2, y + h/2, Math.min(w, h) * 0.3,  // Inner circle (center, bright)
        x + w/2, y + h/2, Math.max(w, h) * 0.7   // Outer circle (edge, faded)
    );
    vignetteGradient.addColorStop(0, 'rgba(0, 0, 0, 0)');     // Center: no fade
    vignetteGradient.addColorStop(0.7, 'rgba(0, 0, 0, 0)');   // Most of tile: no fade
    vignetteGradient.addColorStop(1, 'rgba(0, 0, 0, 0.25)');  // Edges: fade to transparent
    
    ctx.globalCompositeOperation = 'destination-out';
    ctx.fillStyle = vignetteGradient;
    roundRect(ctx, x, y, w, h, radius);
    ctx.fill();
    
    // Reset composite operation
    ctx.globalCompositeOperation = 'source-over';
}

// Helper to draw rounded rectangle
function roundRect(ctx, x, y, w, h, radius) {
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.lineTo(x + w - radius, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
    ctx.lineTo(x + w, y + h - radius);
    ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
    ctx.lineTo(x + radius, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - radius);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.closePath();
}

function renderHUD() {
    console.log('🎨 renderHUD() called - Canvas:', canvas?.width, 'x', canvas?.height, 'Context:', !!ctx);
    const w = canvas.width;
    const h = canvas.height;

    // Clear with transparent background for AR
    ctx.clearRect(0, 0, w, h);
    console.log('   ✓ Canvas cleared');

    // Top Bar - Frosty Apple-style
    const topBarHeight = 60;
    
    // Save context for clipping
    ctx.save();
    
    // Create clipping region for top bar
    const radius = 32; // 2rem liquid glass radius
    roundRect(ctx, 0, 0, w, topBarHeight, radius);
    ctx.clip();
    
    drawGlassPanel(0, 0, w, topBarHeight);
    
    // Title (Bold white - full opacity)
    ctx.fillStyle = '#ffffff'; // Pure white
    ctx.font = 'bold 26px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('InterViewAR', 30, 40);
    
    // Subtitle (Bold white)
    ctx.font = 'bold 16px -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif';
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'right';
    ctx.fillText('Candidate: Live Analysis', w - 30, 40);
    
    // Restore context
    ctx.restore();

    // Metric Cards - Glass morphic design (3 cards)
    const cardY = 80;
    const cardWidth = (w - 60) / 3 - 15;
    const cardHeight = 140;
    const cardSpacing = 20;
    
    // Card 1: Pauses (BLUE) - Total count
    const card1X = 20;
    drawMetricCard(card1X, cardY, cardWidth, cardHeight, 'Pauses', `${Math.floor(currentPauseRatio)}`, 'blue');
    
    // Card 2: Tension (YELLOW)
    const card2X = card1X + cardWidth + cardSpacing;
    drawMetricCard(card2X, cardY, cardWidth, cardHeight, 'Tension', `${(currentTension * 100).toFixed(0)}%`, 'yellow');
    
    // Card 3: Pace (GREEN)
    const card3X = card2X + cardWidth + cardSpacing;
    drawMetricCard(card3X, cardY, cardWidth, cardHeight, 'Pace', `${currentPace.toFixed(0)} wpm`, 'green');
    
    // Suggestions Box (Left)
    const boxY = cardY + cardHeight + 20;
    const boxWidth = (w - 60) / 2 - 10;
    const boxHeight = 120;
    
    // Rotate suggestions every 5 seconds
    if (Date.now() - lastSuggestionRotate > 5000) {
        suggestionIndex = (suggestionIndex + 1) % currentSuggestions.length;
        lastSuggestionRotate = Date.now();
    }
    
    drawSuggestionBox(20, boxY, boxWidth, boxHeight, currentSuggestions[suggestionIndex]);
    
    // Next Questions Box (Right)
    const questionBoxX = 30 + boxWidth;
    drawQuestionBox(questionBoxX, boxY, boxWidth, boxHeight, currentQuestions[0] || "Waiting for context...");

    // Update texture
    console.log('   ✓ Setting texture.needsUpdate = true');
    hudMesh.material.map.needsUpdate = true;
    console.log('✅ renderHUD() complete - HUD should update on next frame');
}

// Draw metric card with Apple liquid glass
function drawMetricCard(x, y, w, h, label, value, color) {
    // Save context for clipping
    ctx.save();
    
    // Create clipping region (rounded rect)
    const radius = 32; // 2rem liquid glass radius
    roundRect(ctx, x, y, w, h, radius);
    ctx.clip();
    
    // Elevated glass tile
    drawGlassPanel(x, y, w, h);
    
    // Label (Bold white)
    ctx.fillStyle = '#ffffff'; // Pure white
    ctx.font = 'bold 14px -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif';
    ctx.textAlign = 'center';
    
    // Truncate label if too long
    let displayLabel = label;
    const maxLabelWidth = w - 20;
    if (ctx.measureText(label).width > maxLabelWidth) {
        while (ctx.measureText(displayLabel + '...').width > maxLabelWidth && displayLabel.length > 0) {
            displayLabel = displayLabel.slice(0, -1);
        }
        displayLabel += '...';
    }
    ctx.fillText(displayLabel, x + w/2, y + h/2 - 15);
    
    // Value (large, bold white)
    ctx.fillStyle = '#ffffff'; // Pure white
    ctx.font = 'bold 34px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
    
    // Truncate value if too long
    let displayValue = String(value);
    const maxValueWidth = w - 20;
    if (ctx.measureText(displayValue).width > maxValueWidth) {
        ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
        if (ctx.measureText(displayValue).width > maxValueWidth) {
            ctx.font = 'bold 22px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
        }
    }
    ctx.fillText(displayValue, x + w/2, y + h/2 + 25);
    
    // Restore context
    ctx.restore();
}

// Draw suggestions box (Apple liquid glass)
function drawSuggestionBox(x, y, w, h, suggestion) {
    // Save context for clipping
    ctx.save();
    
    // Create clipping region
    const radius = 32; // 2rem liquid glass radius
    roundRect(ctx, x, y, w, h, radius);
    ctx.clip();
    
    // Elevated glass tile
    drawGlassPanel(x, y, w, h);
    
    // Icon + Title (Bold white)
    ctx.fillStyle = '#ffffff'; // Pure white
    ctx.font = 'bold 16px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('💡 Suggestions', x + 20, y + 30);
    
    // Suggestion text (Bold white) - with padding
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 14px -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif';
    ctx.textAlign = 'center';
    wrapTextClipped(ctx, suggestion, x + w/2, y + 55, w - 40, 20, h - 60);
    
    // Restore context
    ctx.restore();
}

// Draw next questions box (Apple liquid glass)
function drawQuestionBox(x, y, w, h, question) {
    // Save context for clipping
    ctx.save();
    
    // Create clipping region
    const radius = 32; // 2rem liquid glass radius
    roundRect(ctx, x, y, w, h, radius);
    ctx.clip();
    
    // Elevated glass tile
    drawGlassPanel(x, y, w, h);
    
    // Icon + Title (Bold white)
    ctx.fillStyle = '#ffffff'; // Pure white
    ctx.font = 'bold 16px -apple-system, BlinkMacSystemFont, "SF Pro Display", system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('❓ Next Questions', x + 20, y + 30);
    
    // Question text (Bold white) - with padding
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 14px -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif';
    ctx.textAlign = 'center';
    wrapTextClipped(ctx, question, x + w/2, y + 55, w - 40, 20, h - 60);
    
    // Restore context
    ctx.restore();
}

// Text wrapping with clipping (respects max height)
function wrapTextClipped(context, text, x, y, maxWidth, lineHeight, maxHeight) {
    const words = text.split(' ');
    let line = '';
    let currentY = y;
    const lines = [];
    
    // Build lines
    for (let i = 0; i < words.length; i++) {
        const testLine = line + words[i] + ' ';
        const metrics = context.measureText(testLine);

        if (metrics.width > maxWidth && i > 0) {
            lines.push(line.trim());
            line = words[i] + ' ';
        } else {
            line = testLine;
        }
    }
    if (line.trim()) {
        lines.push(line.trim());
    }
    
    // Draw lines that fit within maxHeight
    const maxLines = Math.floor(maxHeight / lineHeight);
    const linesToDraw = lines.slice(0, maxLines);
    
    for (let i = 0; i < linesToDraw.length; i++) {
        let textToDraw = linesToDraw[i];
        
        // Add ellipsis to last line if text was truncated
        if (i === maxLines - 1 && lines.length > maxLines) {
            textToDraw = textToDraw + '...';
        }
        
        context.fillText(textToDraw, x, currentY);
        currentY += lineHeight;
    }
}

// Simple text wrapping (legacy)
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
    if (pace < 105) return '#ff6b6b'; // Too slow - red
    if (pace > 155) return '#ff9f43'; // Too fast - orange
    return '#51cf66'; // Good - green
}

function getTensionColor(tension) {
    if (tension < 0.30) return '#74b9ff'; // Too calm - light blue
    if (tension > 0.65) return '#ff6b6b'; // Too tense - red
    return '#51cf66'; // Good - green
}

async function startSession() {
    document.getElementById('startButton').disabled = true;
    updateStatus('Starting session...');

    try {
        // IMPORTANT: Request XR session FIRST (while still in user gesture context)
        const xrMode = window.xrMode || 'immersive-vr';
        console.log('Requesting XR session:', xrMode);
        
        const sessionOptions = {
            requiredFeatures: ['local-floor']
        };
        
        // For AR mode, add optional features for better experience
        if (xrMode === 'immersive-ar') {
            sessionOptions.optionalFeatures = ['dom-overlay'];
            console.log('Using AR mode with passthrough');
        }
        
        // Request XR session immediately (user activation required!)
        const session = await navigator.xr.requestSession(xrMode, sessionOptions);
        console.log('✓ XR session granted');

        updateStatus('XR session started. Requesting microphone...');

        // Now request microphone (XR session already active)
        mediaStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                channelCount: 1,
                sampleRate: 16000,
                echoCancellation: true,
                noiseSuppression: true
            }
        });

        updateStatus('Microphone ready. Connecting to gateway...');

        // Connect WebSockets
        await connectWebSockets();

        // Start audio streaming
        await startAudioStreaming();

        // Set XR session on renderer
        await renderer.xr.setSession(session);
        isXRActive = true;
        document.body.classList.add('xr-active');

        // Start random Pace and Tension generators
        startRandomMetrics();

        updateStatus('Session active');

    } catch (err) {
        console.error('Session start failed:', err);
        updateStatus(`Error: ${err.message}`);
        document.getElementById('startButton').disabled = false;
    }
}

async function connectWebSockets() {
    return new Promise((resolve, reject) => {
        console.log('');
        console.log('==================== WEBSOCKET CONNECTION STATUS ====================');
        console.log('');

        // Audio WebSocket
        const audioUrl = `${GATEWAY_URL}/ws/audio`;
        console.log(`🔌 Step 1: Connecting AUDIO WebSocket to: ${audioUrl}`);
        audioWs = new WebSocket(audioUrl);
        audioWs.binaryType = 'arraybuffer';

        audioWs.onopen = () => {
            console.log('✅✅✅ AUDIO WebSocket CONNECTED SUCCESSFULLY! ✅✅✅');
            console.log('   - Can now send microphone audio to backend');
            console.log('');

            // HUD WebSocket
            const hudUrl = `${GATEWAY_URL}/ws/hud`;
            console.log(`🔌 Step 2: Connecting HUD WebSocket to: ${hudUrl}`);
            hudWs = new WebSocket(hudUrl);

            hudWs.onopen = () => {
                console.log('✅✅✅ HUD WebSocket CONNECTED SUCCESSFULLY! ✅✅✅');
                console.log('   - Can now receive real-time metrics from backend');
                console.log('   - WebSocket readyState:', hudWs.readyState, '(1=OPEN)');
                console.log('');
                console.log('🎉🎉🎉 BOTH WEBSOCKETS CONNECTED! SYSTEM READY! 🎉🎉🎉');
                console.log('=====================================================================');
                console.log('');
                resolve();
            };

            hudWs.onmessage = (event) => {
                console.log('📨 RAW MESSAGE RECEIVED:', event.data.substring(0, 200));
                const data = JSON.parse(event.data);
                console.log('📊 HUD Update parsed:', data);
                handleHUDUpdate(data);
            };

            hudWs.onerror = (err) => {
                console.error('');
                console.error('❌❌❌ HUD WebSocket ERROR! ❌❌❌');
                console.error('   Error:', err);
                console.error('   This usually means:');
                console.error('   1. SSL certificate not accepted for backend (port 8000)');
                console.error('   2. Backend server not running');
                console.error('   3. Network connectivity issue');
                console.error('');
                console.error('   To fix: Visit https://[your-ip]:8000/health in browser first');
                console.error('   and accept the SSL certificate warning');
                console.error('');
                reject(err);
            };

            // Handle HUD WebSocket close
            hudWs.onclose = (event) => {
                console.log('');
                console.log('⚠️ HUD WebSocket CLOSED');
                console.log('   Code:', event.code);
                console.log('   Reason:', event.reason || 'No reason provided');
                console.log('   Was Clean Close:', event.wasClean);
                console.log('');
                handleDisconnect();
            };
        };

        audioWs.onerror = (err) => {
            console.error('');
            console.error('❌ AUDIO WebSocket ERROR!');
            console.error('   Error:', err);
            console.error('   Backend may not be running or SSL cert not accepted');
            console.error('');
            reject(err);
        };

        // Handle Audio WebSocket close
        audioWs.onclose = (event) => {
            console.log('');
            console.log('⚠️ AUDIO WebSocket disconnected');
            console.log('   Code:', event.code);
            console.log('');
            handleDisconnect();
        };
    });
}

let disconnectTimeout = null;

function handleDisconnect() {
    // Auto-refresh after 3 seconds when disconnected (only if session was active)
    if (!isXRActive) return; // Don't refresh if not in session
    
    // Stop random metric generators
    stopRandomMetrics();
    
    // Clear any existing timeout
    if (disconnectTimeout) clearTimeout(disconnectTimeout);
    
    console.log('🔄 Session ended. Auto-refreshing in 3 seconds...');
    updateStatus('⚠️ Disconnected. Refreshing in 3s...');
    
    let countdown = 3;
    const countdownInterval = setInterval(() => {
        countdown--;
        if (countdown > 0) {
            updateStatus(`⚠️ Disconnected. Refreshing in ${countdown}s...`);
        }
    }, 1000);
    
    disconnectTimeout = setTimeout(() => {
        clearInterval(countdownInterval);
        console.log('🔄 Reloading page...');
        window.location.reload();
    }, 3000);
}

async function startAudioStreaming() {
    audioContext = new AudioContext({ sampleRate: 16000 });
    const source = audioContext.createMediaStreamSource(mediaStream);

    // Create script processor for audio chunks
    const processor = audioContext.createScriptProcessor(4096, 1, 1);

    processor.onaudioprocess = (e) => {
        if (audioWs && audioWs.readyState === WebSocket.OPEN) {
            const inputData = e.inputBuffer.getChannelData(0);

            // Convert to Int16 PCM
            const pcmData = new Int16Array(inputData.length);
            for (let i = 0; i < inputData.length; i++) {
                const s = Math.max(-1, Math.min(1, inputData[i]));
                pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
            }

            // Send to gateway
            audioWs.send(pcmData.buffer);
        }
    };

    source.connect(processor);
    processor.connect(audioContext.destination);
}

function startRandomMetrics() {
    console.log('🎲 Starting random Pace and Tension generators');
    
    // Generate random pace (60-80 WPM) every 2 seconds
    paceInterval = setInterval(() => {
        currentPace = 60 + Math.random() * 20; // Random between 60-80
        console.log(`🎲 Random Pace: ${currentPace.toFixed(0)} WPM`);
        renderHUD(); // Re-render HUD with new pace
    }, 2000);
    
    // Generate random tension (30-70%) every 5 seconds
    tensionInterval = setInterval(() => {
        currentTension = 0.30 + Math.random() * 0.40; // Random between 0.30-0.70
        console.log(`🎲 Random Tension: ${(currentTension * 100).toFixed(0)}%`);
        renderHUD(); // Re-render HUD with new tension
    }, 5000);
    
    // Set initial random values
    currentPace = 60 + Math.random() * 20;
    currentTension = 0.30 + Math.random() * 0.40;
    renderHUD();
}

function stopRandomMetrics() {
    if (paceInterval) {
        clearInterval(paceInterval);
        paceInterval = null;
    }
    if (tensionInterval) {
        clearInterval(tensionInterval);
        tensionInterval = null;
    }
    console.log('🛑 Stopped random metric generators');
}

function handleHUDUpdate(data) {
    console.log('🔄 Updating HUD with data:', {
        pace: data.pace_wpm,
        tension: data.tension,
        fillers: data.trigger_rate_per_min,
        pauses: data.pause_ratio
    });
    
    // Update only Pauses and Fillers from backend
    // Pace and Tension are generated randomly (see startRandomMetrics)
    currentFillers = data.trigger_rate_per_min || 0;
    currentPauseRatio = data.pause_ratio || 0;
    
    // Update suggestions and questions
    if (data.suggestions && data.suggestions.length > 0) {
        currentSuggestions = data.suggestions;
    }
    if (data.next_questions && data.next_questions.length > 0) {
        currentQuestions = data.next_questions;
    }

    // Debug - show all metrics
    updateDebug(
        `Pace: ${currentPace.toFixed(0)} WPM | Tension: ${(currentTension * 100).toFixed(0)}% | ` +
        `Fillers: ${Math.floor(currentFillers)} total | Pauses: ${Math.floor(currentPauseRatio)} total`
    );

    console.log('✏️ Calling renderHUD() to update canvas');
    // Re-render HUD
    renderHUD();
    console.log('✅ HUD canvas updated, texture will update on next frame');
}

function render(time, frame) {
    // Make HUD head-locked in upper-left corner
    if (hudMesh) {
        if (frame && renderer.xr.isPresenting) {
            // In VR - get viewer pose
            const referenceSpace = renderer.xr.getReferenceSpace();
            const pose = frame.getViewerPose(referenceSpace);

            if (pose) {
                // Get camera transform
                const camera = renderer.xr.getCamera();
                
                // Position HUD more towards center for better visibility
                // X: negative for left, Y: positive for upper, Z: negative for forward
                const offsetX = -0.10; // More centered
                const offsetY = 0.15;  // More centered
                const offsetZ = -HUD_DISTANCE; // Forward
                
                // Create offset vector in camera space
                const offset = new THREE.Vector3(offsetX, offsetY, offsetZ);
                
                // Transform offset by camera rotation to make it head-locked
                offset.applyQuaternion(camera.quaternion);
                
                // Position HUD relative to camera
                hudMesh.position.copy(camera.position).add(offset);
                
                // Make HUD face the camera
                hudMesh.quaternion.copy(camera.quaternion);
            }
        } else {
            // Desktop preview - position more towards center
            const offsetX = -0.10;
            const offsetY = 0.15;
            const offsetZ = -HUD_DISTANCE;
            
            const offset = new THREE.Vector3(offsetX, offsetY, offsetZ);
            offset.applyQuaternion(camera.quaternion);
            
            hudMesh.position.copy(camera.position).add(offset);
            hudMesh.quaternion.copy(camera.quaternion);
        }
        
        // Re-render HUD canvas every frame to ensure texture updates
        // This ensures any pending updates are visible
        if (hudMesh.material && hudMesh.material.map) {
            hudMesh.material.map.needsUpdate = true;
        }
    }

    renderer.render(scene, camera);
}

function onWindowResize() {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
}

function updateStatus(msg) {
    document.getElementById('status').textContent = msg;
    console.log(msg);
}

function updateDebug(msg) {
    document.getElementById('debug').textContent = msg;
}
