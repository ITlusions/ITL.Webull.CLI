"""
Raw HTTP test for Webull API - Minimal example
Tests basic connectivity and authentication without SDK
"""

import http.client
import json
import hashlib
import hmac
import uuid
from datetime import datetime, timezone

print("="*60)
print("🔐 Webull Raw HTTP Test")
print("="*60)
print("\nGet your credentials from: https://developer.webull.eu/")
print("(Sign in → Applications → Your App → View Credentials)\n")

# Prompt for credentials
APP_KEY = input("Enter your Webull App Key: ").strip()
APP_SECRET = input("Enter your Webull App Secret: ").strip()

# Generate timestamp (ISO 8601 UTC)
timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

# Generate nonce (unique request ID)
nonce = str(uuid.uuid4())

# String to sign (according to Webull API docs)
# Format: timestamp + nonce + method + path
method = "POST"
path = "/openapi/auth/token/create"
string_to_sign = f"{timestamp}{nonce}{method}{path}"

# Generate signature (HMAC-SHA256)
signature = hmac.new(
    APP_SECRET.encode('utf-8'),
    string_to_sign.encode('utf-8'),
    hashlib.sha256
).hexdigest()

print(f"\n📋 Request Details:")
print(f"   Timestamp: {timestamp}")
print(f"   Nonce: {nonce}")
print(f"   Signature: {signature[:16]}...")
print(f"\n📡 Connecting to: api.webull.eu")
print(f"   Endpoint: {path}")

# Connect to production environment
conn = http.client.HTTPSConnection("api.webull.eu")

payload = ''  # Empty body for token creation

headers = {
    'Accept': 'application/json',
    'x-app-key': APP_KEY,
    'x-timestamp': timestamp,
    'x-signature-version': '1.0',
    'x-signature-algorithm': 'HMAC-SHA256',
    'x-signature-nonce': nonce,
    'x-version': 'v2',
    'x-signature': signature
}

try:
    print("\n⏳ Sending request...")
    conn.request(method, path, payload, headers)
    res = conn.getresponse()
    data = res.read()
    
    print(f"\n📊 Response:")
    print(f"   Status: {res.status} {res.reason}")
    print(f"\n📄 Body:")
    
    # Try to parse as JSON for pretty printing
    try:
        json_data = json.loads(data.decode("utf-8"))
        print(json.dumps(json_data, indent=2))
        
        # Check if we got a token
        if 'access_token' in json_data:
            print(f"\n✅ SUCCESS! Token received:")
            print(f"   Token: {json_data['access_token'][:16]}...")
            print(f"   Expires: {json_data.get('expires', 'N/A')}")
        elif 'error_code' in json_data:
            print(f"\n❌ ERROR: {json_data.get('error_code')}")
            print(f"   Message: {json_data.get('message', 'N/A')}")
    except json.JSONDecodeError:
        # Not JSON, print raw
        print(data.decode("utf-8"))
        
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    conn.close()

print("\n" + "="*60)
