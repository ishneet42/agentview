/**
 * Debug version with detailed logging
 */

console.log('=== WebXR Debug Info ===');
console.log('User Agent:', navigator.userAgent);
console.log('navigator.xr exists:', !!navigator.xr);
console.log('Window location:', window.location.href);

window.addEventListener('DOMContentLoaded', async () => {
    const statusEl = document.getElementById('status');
    const debugEl = document.getElementById('debug');

    function log(msg) {
        console.log(msg);
        if (debugEl) debugEl.textContent = msg;
    }

    function status(msg) {
        console.log('STATUS:', msg);
        if (statusEl) statusEl.textContent = msg;
    }

    status('Checking WebXR support...');
    log('Browser: ' + navigator.userAgent);

    // Detailed WebXR checks
    if (typeof navigator.xr === 'undefined') {
        status('❌ navigator.xr is undefined');
        log('WebXR API not found. Are you using Meta Quest Browser?');

        // Show helpful info
        if (statusEl) {
            statusEl.innerHTML = `
                <strong>⚠ WebXR not detected</strong><br><br>
                <strong>Current browser:</strong><br>
                <small>${navigator.userAgent}</small><br><br>
                <strong>Please ensure:</strong><br>
                • Using Meta Quest 3 Browser<br>
                • Quest firmware is updated<br>
                • Accessing via: http://10.0.0.195:5500<br><br>
                <strong>Try:</strong><br>
                <a href="test-webxr.html" style="color: #4CAF50;">Run WebXR Test Page</a>
            `;
        }
        return;
    }

    status('✓ navigator.xr found! Checking VR support...');
    log('navigator.xr exists: ' + !!navigator.xr);

    try {
        const supported = await navigator.xr.isSessionSupported('immersive-vr');
        log('immersive-vr supported: ' + supported);

        if (!supported) {
            status('⚠ VR sessions not supported in this browser');
            return;
        }

        status('✅ WebXR VR supported! Ready to start.');
        log('All checks passed - enabling Start button');

        // Enable start button
        const startBtn = document.getElementById('startButton');
        if (startBtn) {
            startBtn.disabled = false;
            startBtn.textContent = 'Start VR Session';
            startBtn.onclick = startVRDemo;
        }

    } catch (err) {
        status('❌ Error checking VR support: ' + err.message);
        log('Error: ' + err.message);
    }
});

async function startVRDemo() {
    console.log('Starting VR session...');
    document.getElementById('status').textContent = 'Starting VR...';

    try {
        // Request VR session
        const session = await navigator.xr.requestSession('immersive-vr', {
            requiredFeatures: ['local-floor']
        });

        console.log('✓ VR Session created!');
        document.getElementById('status').textContent = '✓ VR Session active!';

        // For now, just show it works
        alert('Success! VR session started.\n\nIn the full app, you would now see the HUD with Pace and Tension metrics.');

        // End after 5 seconds for demo
        setTimeout(() => {
            session.end();
            console.log('VR session ended');
            document.getElementById('status').textContent = 'VR session ended. Click Start again.';
        }, 5000);

    } catch (err) {
        console.error('VR session error:', err);
        document.getElementById('status').textContent = '❌ VR Error: ' + err.message;
    }
}
