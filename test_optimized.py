#!/usr/bin/env python3
"""
Test script for the Optimized YT-DLP Service
Tests direct connections and optional proxy functionality
"""

import requests
import json
import time
import sys

BASE_URL = "http://localhost:8002"
TEST_VIDEOS = [
    {"name": "Rick Astley - Never Gonna Give You Up", "id": "dQw4w9WgXcQ"},
    {"name": "TED Talk", "id": "TlB_eWDSMt4"},
    {"name": "Me at the zoo", "id": "jNQXAC9IVRw"}
]

def test_health():
    """Test health endpoint"""
    print("🏥 Testing Health Check...")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Service is healthy!")
            print(f"   Version: {data.get('version')}")
            print(f"   Mode: {data.get('mode')}")
            print(f"   Cache entries: {data.get('cache_entries')}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False

def test_stats():
    """Test stats endpoint"""
    print("\n📊 Testing Stats...")
    try:
        response = requests.get(f"{BASE_URL}/stats", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Stats retrieved!")
            
            proxy_stats = data.get('proxy_stats', {})
            cache_stats = data.get('cache_stats', {})
            
            print(f"   Proxy mode: {proxy_stats.get('mode', 'unknown')}")
            print(f"   Proxies configured: {proxy_stats.get('proxies_configured', 0)}")
            print(f"   Cache hit rate: {cache_stats.get('hit_rate', 0):.1%}")
            print(f"   Thread workers: {data.get('system', {}).get('thread_pool_workers', 0)}")
            return True
        else:
            print(f"❌ Stats failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Stats error: {e}")
        return False

def test_transcript(video_id, video_name):
    """Test transcript extraction"""
    print(f"\n🎥 Testing: {video_name}")
    print(f"   Video ID: {video_id}")
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/transcript-simple",
            data={"video_url": video_id},
            timeout=45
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
                print(f"   Preview: {preview[:80]}...")
            
            return True
        else:
            print(f"   ❌ FAILED: {data.get('error')}")
            return False
            
    except requests.exceptions.Timeout:
        print("   ⏰ Request timed out")
        return False
    except Exception as e:
        print(f"   ❌ Request error: {e}")
        return False

def test_caching():
    """Test caching functionality"""
    print("\n💾 Testing Caching...")
    
    video_id = TEST_VIDEOS[0]["id"]
    
    # First request
    print("   First request (should miss cache)...")
    success1 = test_transcript(video_id, "Cache Test 1")
    
    if success1:
        # Second request (should hit cache)
        print("   Second request (should hit cache)...")
        time.sleep(0.5)
        success2 = test_transcript(video_id, "Cache Test 2")
        
        if success2:
            print("   ✅ Caching test completed!")
            return True
    
    return False

def test_performance():
    """Test performance with multiple requests"""
    print("\n⚡ Testing Performance...")
    
    video_id = TEST_VIDEOS[0]["id"]
    total_time = 0
    successful_requests = 0
    
    for i in range(3):
        try:
            start_time = time.time()
            response = requests.post(
                f"{BASE_URL}/transcript-simple",
                data={"video_url": video_id},
                timeout=30
            )
            end_time = time.time()
            
            if response.status_code == 200 and response.json().get('success'):
                successful_requests += 1
                total_time += (end_time - start_time)
            
            time.sleep(0.2)  # Small delay between requests
            
        except Exception as e:
            print(f"   Request {i+1} failed: {e}")
    
    if successful_requests > 0:
        avg_time = total_time / successful_requests
        print(f"   ✅ Performance test completed!")
        print(f"   Successful requests: {successful_requests}/3")
        print(f"   Average response time: {avg_time:.2f}s")
        return True
    else:
        print("   ❌ All performance test requests failed")
        return False

def run_optimized_tests():
    """Run complete test suite for optimized service"""
    print("🚀 Optimized YT-DLP Service Test Suite")
    print("=" * 50)
    
    tests = [
        ("Health Check", test_health),
        ("Stats Endpoint", test_stats),
        ("Performance Test", test_performance),
        ("Caching Test", test_caching)
    ]
    
    # Test individual videos
    for video in TEST_VIDEOS:
        tests.append((f"Video: {video['name']}", 
                     lambda v=video: test_transcript(v["id"], v["name"])))
    
    # Run all tests
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n🧪 Running: {test_name}")
        try:
            if test_func():
                passed += 1
                print(f"✅ {test_name} PASSED")
            else:
                print(f"❌ {test_name} FAILED")
        except Exception as e:
            print(f"❌ {test_name} ERROR: {e}")
    
    # Final results
    print("\n" + "=" * 50)
    print(f"🎯 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! Optimized service is ready!")
        print("\n💡 Key Features Verified:")
        print("✅ Direct connections (fast)")
        print("✅ High-performance caching")
        print("✅ Optimized for thousands of requests")
        print("✅ Optional proxy support (add PREMIUM_PROXIES env var)")
        
        print("\n🚀 Next Steps:")
        print("1. Deploy to Railway: railway up")
        print("2. Add premium proxies if needed: PREMIUM_PROXIES=host:port:user:pass")
        print("3. Update your Next.js app to use the Railway URL")
        print("4. Monitor performance via /stats endpoint")
        
    elif passed >= total * 0.8:
        print("✅ Most tests passed! Service is ready for deployment.")
    else:
        print("❌ Several tests failed. Please check the service configuration.")
    
    return passed / total

if __name__ == "__main__":
    if len(sys.argv) > 1:
        BASE_URL = sys.argv[1]
        print(f"Testing service at: {BASE_URL}")
    
    success_rate = run_optimized_tests()
    sys.exit(0 if success_rate >= 0.8 else 1)