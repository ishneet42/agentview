#!/usr/bin/env python3
"""
HTTPS server for Quest 3 WebXR
Required because WebXR and microphone APIs need HTTPS
"""
import http.server
import ssl
import os
import socket

# Get project directory
project_dir = os.path.dirname(os.path.abspath(__file__))
frontend_dir = os.path.join(project_dir, 'frontend')
cert_path = os.path.join(project_dir, 'backend', 'cert.pem')
key_path = os.path.join(project_dir, 'backend', 'key.pem')

os.chdir(frontend_dir)

# Get local IP
hostname = socket.gethostname()
local_ip = socket.gethostbyname(hostname)

server_address = ('0.0.0.0', 8443)
httpd = http.server.HTTPServer(server_address, http.server.SimpleHTTPRequestHandler)

# Load SSL certificate
ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ssl_context.load_cert_chain(cert_path, key_path)

httpd.socket = ssl_context.wrap_socket(httpd.socket, server_side=True)

print("=" * 60)
print("✅ HTTPS Frontend Server Started!")
print("=" * 60)
print()
print("🌐 Access from Desktop:")
print(f"   https://localhost:8443/")
print()
print("🌐 Access from Quest 3:")
print(f"   https://{local_ip}:8443/")
print()
print("⚠️  You'll see a security warning in the browser.")
print("   Click 'Advanced' → 'Proceed to ... (unsafe)'")
print()
print("   This is normal for self-signed certificates.")
print()
print("=" * 60)
print("Press Ctrl+C to stop")
print("=" * 60)

httpd.serve_forever()
