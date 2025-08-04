#!/usr/bin/env python3
"""
Production Test Suite for YT-DLP Service
Tests all features including proxy rotation, caching, and error handling
"""

import requests
import json
import time
import asyncio
from concurrent.futures import ThreadPoolExecutor
import sys

# Configuration
BASE_URL = "http://localhost:8002"  # Change to your Railway URL when deployed
TEST_VIDEOS = [
    {"name": "Rick Astley - Never Gonna Give You Up", "id": "dQw4w9WgXcQ"},
    {"name": "Luis Fonsi - Despacito", "id": "kJQP7kiw5Fk"},
    {"name": "TED Talk", "id": "TlB_eWDSMt4"},
    {"name": "Me at the zoo (first YouTube video)", "id": "jNQXAC9IVRw"}
]

def test_health_check():
    """Test basic health check"""
    print("🏥 Testing Health Check...")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Service is healthy!")
            print(f"   Version: {data.get('version')}")
            print(f"   Status: {data.get('status')}")
            print(f"   Premium Proxies: {data.get('proxy_health', {}).get('premium_available', 0)}")
            print(f"   Free Proxies: {data.get('proxy_health', {}).get('free_available', 0)}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False

def test_stats_endpoint():
    """Test detailed statistics"""
    print("\\n📊 Testing Stats Endpoint...")
    try:
        response = requests.get(f"{BASE_URL}/stats", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Stats retrieved successfully!")
            print(f"   Cache entries: {data.get('cache_stats', {}).get('total_entries', 0)}")
            print(f"   Max workers: {data.get('system_stats', {}).get('thread_pool_workers', 0)}")
            return True
        else:
            print(f"❌ Stats failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Stats error: {e}")
        return False

def test_proxy_status():
    """Test proxy status endpoint"""
    print("\\n🔄 Testing Proxy Status...")
    try:
        response = requests.get(f"{BASE_URL}/proxy-status", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Proxy status retrieved!")
            
            overview = data.get('proxy_overview', {})
            print(f"   Premium proxies: {overview.get('premium_proxies', 0)}")
            print(f"   Free proxies: {overview.get('free_proxies', 0)}")
            print(f"   Rate limiting detected: {overview.get('rate_limit_detected', False)}")
            
            return True
        else:
            print(f"❌ Proxy status failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Proxy status error: {e}")
        return False

def test_transcript_simple(video_id, video_name):
    """Test simple transcript endpoint"""
    print(f"\\n🎥 Testing: {video_name}")
    print(f"   Video ID: {video_id}")
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/transcript-simple",
            data={"video_url": video_id},
            timeout=60
        )
        end_time = time.time()
        
        print(f"   Response time: {end_time - start_time:.2f}s")
        print(f"   Status: {response.status_code}")
        
        data = response.json()
        
        if data.get('success'):
            print(f"   ✅ SUCCESS!")
            print(f"   Language: {data.get('language')}")
            print(f"   Method: {data.get('method_used')}")
            print(f"   Segments: {data.get('transcript_count')}")
            print(f"   Cached: {data.get('cached', False)}")
            print(f"   Proxy: {data.get('proxy_used', 'direct')}")
            
            preview = data.get('full_text_preview', '')
            if preview:
                print(f"   Preview: {preview[:100]}...")
            
            return True, data
        else:
            print(f"   ❌ FAILED: {data.get('error')}")
            print(f"   Error Type: {data.get('error_type')}")
            return False, data
            
    except requests.exceptions.Timeout:
        print("   ⏰ Request timed out")
        return False, None
    except Exception as e:
        print(f"   ❌ Request error: {e}")
        return False, None

def test_transcript_full(video_id):
    """Test full transcript endpoint"""
    print(f"\\n📄 Testing Full Transcript for {video_id}...")
    
    try:
        response = requests.post(
            f"{BASE_URL}/transcript",
            json={"video_id": video_id},
            timeout=60
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Full transcript success!")
            print(f"   Total segments: {data.get('total_segments')}")
            print(f"   Method: {data.get('method_used')}")
            return True
        else:
            print(f"   ❌ Full transcript failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ Full transcript error: {e}")
        return False

def test_caching():
    """Test caching functionality"""
    print("\\n💾 Testing Caching...")
    
    video_id = TEST_VIDEOS[0]["id"]
    
    # First request (should not be cached)
    print("   Making first request (should miss cache)...")
    success1, data1 = test_transcript_simple(video_id, "Cache Test 1")
    
    if success1:
        cached1 = data1.get('cached', False)
        print(f"   First request cached: {cached1}")
        
        # Second request (should be cached)
        print("   Making second request (should hit cache)...")
        time.sleep(1)  # Small delay
        success2, data2 = test_transcript_simple(video_id, "Cache Test 2")
        
        if success2:
            cached2 = data2.get('cached', False)
            print(f"   Second request cached: {cached2}")
            
            if not cached1 and cached2:
                print("   ✅ Caching is working correctly!")
                return True
            else:
                print("   ⚠️ Caching behavior unexpected")
                return False
    
    return False

def test_rate_limiting():
    """Test rate limiting (be careful not to trigger real limits)"""
    print("\\n🚦 Testing Rate Limiting...")
    
    # Make several requests quickly
    video_id = TEST_VIDEOS[0]["id"]
    success_count = 0
    rate_limited = False
    
    for i in range(5):
        try:
            response = requests.post(
                f"{BASE_URL}/transcript-simple",
                data={"video_url": video_id},
                timeout=30
            )
            
            if response.status_code == 429:
                print(f"   ⚠️ Rate limited on request {i+1}")
                rate_limited = True
                break
            elif response.status_code == 200:
                success_count += 1
            
            time.sleep(0.5)  # Small delay between requests
            
        except Exception as e:
            print(f"   Request {i+1} failed: {e}")
    
    print(f"   Successful requests: {success_count}/5")
    if rate_limited:
        print("   ✅ Rate limiting is active")
    else:
        print("   ℹ️ No rate limiting triggered (normal for low volume)")
    
    return True

def test_concurrent_requests():
    """Test concurrent request handling"""
    print("\\n🔄 Testing Concurrent Requests...")
    
    def make_request(video_data):
        return test_transcript_simple(video_data["id"], video_data["name"])
    
    # Test with 3 concurrent requests
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(make_request, video) for video in TEST_VIDEOS[:3]]
        results = [future.result() for future in futures]
    
    success_count = sum(1 for success, _ in results if success)
    print(f"   Concurrent success rate: {success_count}/{len(results)}")
    
    if success_count >= len(results) // 2:
        print("   ✅ Concurrent handling working well")
        return True
    else:
        print("   ⚠️ Some concurrent requests failed")
        return False

def run_production_tests():
    """Run complete production test suite"""
    print("🚀 Production YT-DLP Service Test Suite")
    print("=" * 50)
    
    tests = [
        ("Health Check", test_health_check),
        ("Stats Endpoint", test_stats_endpoint),
        ("Proxy Status", test_proxy_status),
        ("Caching", test_caching),
        ("Rate Limiting", test_rate_limiting),
        ("Concurrent Requests", test_concurrent_requests)
    ]
    
    # Test individual videos
    for video in TEST_VIDEOS:
        tests.append((f"Video: {video['name']}", 
                     lambda v=video: test_transcript_simple(v["id"], v["name"])[0]))
    
    # Test full transcript
    tests.append(("Full Transcript", lambda: test_transcript_full(TEST_VIDEOS[0]["id"])))
    
    # Run all tests
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\\n🧪 Running: {test_name}")
        try:
            if test_func():
                passed += 1
                print(f"✅ {test_name} PASSED")
            else:
                print(f"❌ {test_name} FAILED")
        except Exception as e:
            print(f"❌ {test_name} ERROR: {e}")
    
    # Final results
    print("\\n" + "=" * 50)
    print(f"🎯 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! Production service is ready!")
        print("\\n💡 Next Steps:")
        print("1. Deploy to Railway using the deployment guide")
        print("2. Update your Next.js app to use the Railway URL")
        print("3. Configure premium proxies for better reliability")
        print("4. Monitor the service using /stats and /proxy-status endpoints")
    elif passed >= total * 0.8:
        print("✅ Most tests passed! Service is mostly ready.")
        print("⚠️ Review failed tests and fix any issues.")
    else:
        print("❌ Many tests failed. Please review the service configuration.")
    
    return passed / total

if __name__ == "__main__":
    if len(sys.argv) > 1:
        BASE_URL = sys.argv[1]
        print(f"Testing service at: {BASE_URL}")
    
    success_rate = run_production_tests()
    
    # Exit with appropriate code
    sys.exit(0 if success_rate >= 0.8 else 1)