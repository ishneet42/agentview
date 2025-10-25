#!/usr/bin/env python3
import http.server
import ssl

# Create HTTPS server
server_address = ('0.0.0.0', 8443)
httpd = http.server.HTTPServer(server_address, http.server.SimpleHTTPRequestHandler)

# Create self-signed certificate context
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.check_hostname = False
context.verify_mode = ssl.CERT_NONE

# Generate temporary cert
import subprocess
subprocess.run([
    'openssl', 'req', '-x509', '-newkey', 'rsa:4096',
    '-keyout', '/tmp/key.pem', '-out', '/tmp/cert.pem',
    '-days', '365', '-nodes', '-subj', '/CN=localhost'
], check=False, capture_output=True)

try:
    context.load_cert_chain('/tmp/cert.pem', '/tmp/key.pem')
    httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
    print("✅ HTTPS Server running on https://10.0.0.195:8443")
    print("   Try: https://10.0.0.195:8443/simple-test.html")
    httpd.serve_forever()
except Exception as e:
    print(f"❌ HTTPS failed: {e}")
    print("   Continuing with HTTP on port 5500")
