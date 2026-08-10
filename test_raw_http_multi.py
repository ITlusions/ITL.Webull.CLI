"""
Raw HTTP test for Webull API - Production environment
Tests basic connectivity and authentication without SDK
"""

import http.client
import json
import hashlib
import hmac
import uuid
from datetime import datetime, timezone

# Your credentials
APP_KEY = "411d58311160ac679d5c4710688e21d8"
APP_SECRET = "b3990006f7ebb95a8159534b93ffcc1c"


def test_endpoint(host, path, method="POST"):
    """Test an API endpoint with proper authentication"""
    
    # Generate timestamp (ISO 8601 UTC)
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    
    # Generate nonce (unique request ID)
    nonce = str(uuid.uuid4())
    
    # String to sign (according to Webull API docs)
    string_to_sign = f"{timestamp}{nonce}{method}{path}"
    
    # Generate signature (HMAC-SHA256)
    signature = hmac.new(
        APP_SECRET.encode('utf-8'),
        string_to_sign.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    print(f"\n📡 Testing: {host}{path}")
    print(f"   Timestamp: {timestamp}")
    print(f"   Nonce: {nonce[:24]}...")
    print(f"   Signature: {signature[:16]}...")
    
    # Connect
    conn = http.client.HTTPSConnection(host)
    
    payload = ''  # Empty body
    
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
        conn.request(method, path, payload, headers)
        res = conn.getresponse()
        data = res.read()
        
        print(f"   Status: {res.status} {res.reason}")
        
        # Try to parse as JSON
        try:
            json_data = json.loads(data.decode("utf-8"))
            
            # Check result
            if res.status == 200:
                if 'access_token' in json_data:
                    print(f"   ✅ SUCCESS! Token: {json_data['access_token'][:16]}...")
                    return True, json_data
                else:
                    print(f"   ✅ SUCCESS!")
                    return True, json_data
            else:
                print(f"   ❌ FAILED: {json_data.get('error_code', 'UNKNOWN')}")
                print(f"   Message: {json_data.get('message', 'N/A')}")
                return False, json_data
                
        except json.JSONDecodeError:
            print(f"   ❌ Non-JSON response: {data.decode('utf-8')[:100]}")
            return False, None
            
    except Exception as e:
        print(f"   ❌ Exception: {e}")
        return False, None
    finally:
        conn.close()


def main():
    print("="*60)
    print("🔐 Webull Raw HTTP Test - Multiple Environments")
    print("="*60)
    print(f"\nApp Key: {APP_KEY[:16]}...")
    
    # Test 1: Production token endpoint
    print("\n" + "─"*60)
    print("Test 1: Production Environment - Token Creation")
    print("─"*60)
    success1, data1 = test_endpoint(
        "api.webull.eu",
        "/openapi/auth/token/create",
        "POST"
    )
    
    # Test 2: UAT token endpoint
    print("\n" + "─"*60)
    print("Test 2: UAT Environment - Token Creation")
    print("─"*60)
    success2, data2 = test_endpoint(
        "eu-api.uat.webullbroker.com",
        "/openapi/auth/token/create",
        "POST"
    )
    
    # If we got a token from production, test market data
    if success1 and data1 and 'access_token' in data1:
        token = data1['access_token']
        
        print("\n" + "─"*60)
        print("Test 3: Market Data with Token")
        print("─"*60)
        
        # Test market data endpoint
        timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        nonce = str(uuid.uuid4())
        method = "GET"
        path = "/openapi/market-data/stock/snapshot?symbols=AAPL&category=US_STOCK"
        
        string_to_sign = f"{timestamp}{nonce}{method}{path}"
        signature = hmac.new(
            APP_SECRET.encode('utf-8'),
            string_to_sign.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        conn = http.client.HTTPSConnection("api.webull.eu")
        headers = {
            'Accept': 'application/json',
            'x-app-key': APP_KEY,
            'x-access-token': token,
            'x-timestamp': timestamp,
            'x-signature-version': '1.0',
            'x-signature-algorithm': 'HMAC-SHA256',
            'x-signature-nonce': nonce,
            'x-version': 'v2',
            'x-signature': signature
        }
        
        try:
            print(f"\n📡 Testing: api.webull.eu{path}")
            conn.request(method, path, '', headers)
            res = conn.getresponse()
            data = res.read()
            
            print(f"   Status: {res.status} {res.reason}")
            
            json_data = json.loads(data.decode("utf-8"))
            if res.status == 200:
                print(f"   ✅ Market data accessible!")
                print(f"   AAPL data: {json.dumps(json_data, indent=2)[:200]}...")
            else:
                print(f"   ❌ FAILED: {json_data.get('error_code', 'UNKNOWN')}")
                print(f"   Message: {json_data.get('message', 'N/A')}")
                
        except Exception as e:
            print(f"   ❌ Exception: {e}")
        finally:
            conn.close()
    
    print("\n" + "="*60)
    print("📊 Summary")
    print("="*60)
    print(f"   Production Token: {'✅ SUCCESS' if success1 else '❌ FAILED'}")
    print(f"   UAT Token: {'✅ SUCCESS' if success2 else '❌ FAILED'}")
    print()


if __name__ == "__main__":
    main()
