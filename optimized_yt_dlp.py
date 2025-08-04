#!/usr/bin/env python3
"""
Optimized YT-DLP Service for Thousands of Requests
- Direct connections by default
- Optional premium proxy rotation via env
- Memory efficient caching
- Connection pooling and optimization
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import time
import re
from typing import List, Optional, Dict
import os
import tempfile
import yt_dlp
import webvtt
import uuid
import json
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import logging
from datetime import datetime, timedelta
import threading
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Optimized YouTube Transcript API",
    description="High-performance YT-DLP service optimized for thousands of requests",
    version="6.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@dataclass
class PremiumProxy:
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    protocol: str = "http"
    success_count: int = 0
    failure_count: int = 0
    last_used: Optional[datetime] = None
    
    def to_url(self) -> str:
        if self.username and self.password:
            return f"{self.protocol}://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"{self.protocol}://{self.host}:{self.port}"
    
    def success_rate(self) -> float:
        total = self.success_count + self.failure_count
        return self.success_count / total if total > 0 else 1.0
    
    def is_healthy(self) -> bool:
        return self.failure_count < 10 and self.success_rate() > 0.3

class OptimizedProxyManager:
    """Lightweight proxy manager for premium proxies only"""
    
    def __init__(self):
        self.premium_proxies = self._load_premium_proxies()
        self.current_index = 0
        self.use_proxies = len(self.premium_proxies) > 0
        self.lock = threading.Lock()
        
        if self.use_proxies:
            logger.info(f"Loaded {len(self.premium_proxies)} premium proxies")
        else:
            logger.info("No premium proxies configured - using direct connections")
    
    def _load_premium_proxies(self) -> List[PremiumProxy]:
        """Load premium proxies from environment"""
        proxies = []
        premium_proxy_str = os.getenv('PREMIUM_PROXIES', '').strip()
        
        if premium_proxy_str:
            for proxy_str in premium_proxy_str.split(','):
                parts = proxy_str.strip().split(':')
                if len(parts) >= 2:
                    try:
                        proxy = PremiumProxy(
                            host=parts[0],
                            port=int(parts[1]),
                            username=parts[2] if len(parts) > 2 else None,
                            password=parts[3] if len(parts) > 3 else None
                        )
                        proxies.append(proxy)
                    except (ValueError, IndexError) as e:
                        logger.warning(f"Invalid proxy config: {proxy_str} - {e}")
        
        return proxies
    
    def get_next_proxy(self) -> Optional[PremiumProxy]:
        """Get next healthy proxy or None for direct connection"""
        if not self.use_proxies:
            return None
        
        with self.lock:
            healthy_proxies = [p for p in self.premium_proxies if p.is_healthy()]
            
            if not healthy_proxies:
                # Reset failure counts if all proxies are unhealthy
                for proxy in self.premium_proxies:
                    proxy.failure_count = max(0, proxy.failure_count - 5)
                healthy_proxies = [p for p in self.premium_proxies if p.is_healthy()]
            
            if healthy_proxies:
                # Round-robin through healthy proxies
                proxy = healthy_proxies[self.current_index % len(healthy_proxies)]
                self.current_index += 1
                proxy.last_used = datetime.now()
                return proxy
        
        return None
    
    def mark_success(self, proxy: Optional[PremiumProxy]):
        """Mark proxy as successful"""
        if proxy:
            with self.lock:
                proxy.success_count += 1
                proxy.failure_count = max(0, proxy.failure_count - 1)
    
    def mark_failure(self, proxy: Optional[PremiumProxy], error_msg: str = ""):
        """Mark proxy as failed"""
        if proxy:
            with self.lock:
                proxy.failure_count += 1
                logger.warning(f"Proxy failed {proxy.host}:{proxy.port} - {error_msg}")
    
    def get_stats(self) -> Dict:
        """Get proxy statistics"""
        if not self.use_proxies:
            return {"mode": "direct", "proxies_configured": 0}
        
        healthy = [p for p in self.premium_proxies if p.is_healthy()]
        return {
            "mode": "proxy",
            "total_proxies": len(self.premium_proxies),
            "healthy_proxies": len(healthy),
            "proxy_details": [
                {
                    "host": p.host,
                    "success_rate": p.success_rate(),
                    "healthy": p.is_healthy(),
                    "last_used": p.last_used.isoformat() if p.last_used else None
                }
                for p in self.premium_proxies
            ]
        }

class HighPerformanceCache:
    """Optimized memory cache for high throughput"""
    
    def __init__(self, max_size: int = 2000, ttl: int = 1800):
        self.cache: Dict[str, Dict] = {}
        self.max_size = max_size
        self.ttl = ttl
        self.access_times: Dict[str, float] = {}
        self.lock = threading.RLock()
        self.hits = 0
        self.misses = 0
    
    def _cleanup_expired(self):
        """Remove expired entries (called with lock held)"""
        current_time = time.time()
        expired_keys = [
            key for key, data in self.cache.items()
            if current_time - data.get('timestamp', 0) > self.ttl
        ]
        for key in expired_keys:
            self.cache.pop(key, None)
            self.access_times.pop(key, None)
    
    def _cleanup_lru(self):
        """Remove LRU entries if cache is full (called with lock held)"""
        if len(self.cache) >= self.max_size:
            # Remove 25% of least recently used items
            items_to_remove = max(1, len(self.cache) // 4)
            sorted_keys = sorted(self.access_times.items(), key=lambda x: x[1])
            for key, _ in sorted_keys[:items_to_remove]:
                self.cache.pop(key, None)
                self.access_times.pop(key, None)
    
    async def get(self, video_id: str) -> Optional[dict]:
        """Get cached transcript"""
        with self.lock:
            self._cleanup_expired()
            
            if video_id in self.cache:
                self.access_times[video_id] = time.time()
                self.hits += 1
                return self.cache[video_id]['data']
            
            self.misses += 1
            return None
    
    async def set(self, video_id: str, data: dict):
        """Cache transcript"""
        with self.lock:
            self._cleanup_expired()
            self._cleanup_lru()
            
            self.cache[video_id] = {
                'data': data,
                'timestamp': time.time()
            }
            self.access_times[video_id] = time.time()
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        total_requests = self.hits + self.misses
        hit_rate = self.hits / total_requests if total_requests > 0 else 0
        
        return {
            "entries": len(self.cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(hit_rate, 3),
            "ttl_seconds": self.ttl
        }

class SimpleRateLimiter:
    """Lightweight rate limiter"""
    
    def __init__(self, max_requests: int = 100, window_seconds: int = 3600):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, List[float]] = {}
        self.lock = threading.Lock()
    
    def is_allowed(self, client_id: str) -> bool:
        """Check if request is allowed"""
        current_time = time.time()
        
        with self.lock:
            if client_id not in self.requests:
                self.requests[client_id] = []
            
            # Clean old requests
            self.requests[client_id] = [
                req_time for req_time in self.requests[client_id]
                if current_time - req_time < self.window_seconds
            ]
            
            # Check limit
            if len(self.requests[client_id]) < self.max_requests:
                self.requests[client_id].append(current_time)
                return True
        
        return False

# Global instances
proxy_manager = OptimizedProxyManager()
cache = HighPerformanceCache(max_size=2000, ttl=1800)  # 30 min cache, 2000 videos
rate_limiter = SimpleRateLimiter(max_requests=100, window_seconds=3600)  # 100/hour per IP
executor = ThreadPoolExecutor(max_workers=int(os.getenv('MAX_WORKERS', '8')))

def extract_video_id(url_or_id: str) -> str:
    """Extract video ID from YouTube URL or return the ID if already provided"""
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([^&\n?#]+)',
        r'^([a-zA-Z0-9_-]{11})$'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return match.group(1)
    
    raise ValueError("Invalid YouTube URL or video ID")

def download_transcript_optimized(video_url: str, proxy: Optional[PremiumProxy] = None) -> tuple:
    """Optimized transcript download with connection reuse"""
    temp_dir = tempfile.mkdtemp()
    session_id = str(uuid.uuid4())[:8]
    
    try:
        # Optimized yt-dlp configuration
        ydl_opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en', 'en-US', 'en-GB'],
            'subtitlesformat': 'vtt',
            'outtmpl': os.path.join(temp_dir, f'{session_id}_%(id)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            # Performance optimizations
            'socket_timeout': 30,
            'retries': 2,
            'fragment_retries': 2,
            'extractor_retries': 2,
            # Reduce unnecessary operations
            'writeinfojson': False,
            'writedescription': False,
            'writethumbnail': False,
        }
        
        # Add proxy if available
        if proxy:
            ydl_opts['proxy'] = proxy.to_url()
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            video_id = info.get('id')
            
            # Find caption files
            caption_files = []
            for file in os.listdir(temp_dir):
                if file.startswith(session_id) and file.endswith('.vtt'):
                    caption_files.append(os.path.join(temp_dir, file))
            
            if not caption_files:
                raise Exception("No captions available for this video")
            
            return caption_files[0], video_id, "en", temp_dir
            
    except Exception as e:
        # Clean up on error
        import shutil
        try:
            shutil.rmtree(temp_dir)
        except:
            pass
        raise e

def parse_vtt_optimized(vtt_path: str) -> List[dict]:
    """Optimized VTT parsing"""
    try:
        captions = webvtt.read(vtt_path)
        segments = []
        
        for caption in captions:
            start_time = caption.start_in_seconds
            end_time = caption.end_in_seconds
            
            # Clean text efficiently
            text = caption.text.strip()
            text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
            text = re.sub(r'\s+', ' ', text)     # Normalize whitespace
            
            if text:
                segments.append({
                    'text': text,
                    'start': start_time,
                    'duration': end_time - start_time
                })
        
        return segments
        
    except Exception as e:
        raise Exception(f"Error parsing VTT file: {str(e)}")

async def get_transcript_optimized(video_id: str, client_ip: str = "unknown") -> dict:
    """Optimized transcript extraction with caching"""
    
    # Rate limiting
    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    
    # Check cache first
    cached = await cache.get(video_id)
    if cached:
        logger.info(f"Cache hit for {video_id}")
        return cached
    
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    max_attempts = 3
    last_error = None
    
    for attempt in range(max_attempts):
        proxy = proxy_manager.get_next_proxy()
        
        try:
            # Run in thread pool
            loop = asyncio.get_event_loop()
            vtt_path, actual_video_id, lang, temp_dir = await loop.run_in_executor(
                executor, download_transcript_optimized, video_url, proxy
            )
            
            # Parse VTT
            segments = parse_vtt_optimized(vtt_path)
            
            result = {
                "success": True,
                "video_id": actual_video_id,
                "language": lang,
                "method_used": f"yt-dlp-{proxy.host if proxy else 'direct'}",
                "transcript_count": len(segments),
                "segments": segments,
                "cached_at": time.time(),
                "proxy_used": proxy.host if proxy else None
            }
            
            # Mark success and cache
            proxy_manager.mark_success(proxy)
            await cache.set(video_id, result)
            
            # Cleanup
            import shutil
            try:
                shutil.rmtree(temp_dir)
            except:
                pass
            
            logger.info(f"Success: {video_id} via {proxy.host if proxy else 'direct'}")
            return result
            
        except Exception as e:
            last_error = e
            error_msg = str(e)
            logger.error(f"Attempt {attempt + 1}/{max_attempts} failed: {error_msg}")
            
            proxy_manager.mark_failure(proxy, error_msg)
            
            if attempt < max_attempts - 1:
                await asyncio.sleep(min(2 ** attempt, 5))  # Exponential backoff
    
    raise Exception(f"All attempts failed. Last error: {last_error}")

@app.on_event("startup")
async def startup_event():
    """Initialize service"""
    logger.info("Optimized YT-DLP service starting...")
    logger.info(f"Proxy mode: {'enabled' if proxy_manager.use_proxies else 'direct connections'}")
    logger.info(f"Thread pool workers: {executor._max_workers}")
    logger.info(f"Cache size: {cache.max_size} entries")

@app.get("/")
async def root():
    return {
        "message": "Optimized YouTube Transcript API",
        "version": "6.0.0",
        "status": "ready",
        "features": [
            "Direct connections (fast)",
            "Optional premium proxy rotation",
            "High-performance caching",
            "Optimized for thousands of requests",
            "Connection pooling"
        ],
        "performance": {
            "max_workers": executor._max_workers,
            "cache_size": cache.max_size,
            "proxy_mode": "enabled" if proxy_manager.use_proxies else "direct"
        }
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "optimized-youtube-transcript",
        "version": "6.0.0",
        "mode": "proxy" if proxy_manager.use_proxies else "direct",
        "cache_entries": len(cache.cache),
        "system": "operational"
    }

@app.get("/stats")
async def get_stats():
    """Detailed performance statistics"""
    return {
        "proxy_stats": proxy_manager.get_stats(),
        "cache_stats": cache.get_stats(),
        "rate_limiter": {
            "max_requests_per_hour": rate_limiter.max_requests,
            "active_clients": len(rate_limiter.requests)
        },
        "system": {
            "thread_pool_workers": executor._max_workers,
            "temp_dir": tempfile.gettempdir()
        }
    }

@app.post("/transcript-simple")
async def get_transcript_simple(request: Request, video_url: str = None):
    """Optimized simple transcript endpoint"""
    try:
        client_ip = request.client.host if request.client else "unknown"
        
        # Handle both form data and query parameters
        if not video_url:
            # Try to get from form data
            form_data = await request.form()
            video_url = form_data.get("video_url")
        
        if not video_url:
            # Try to get from query parameters
            video_url = request.query_params.get("video_url")
        
        if not video_url:
            return {
                "success": False,
                "error": "video_url parameter is required",
                "error_type": "MissingParameter"
            }
        
        video_id = extract_video_id(video_url)
        result = await get_transcript_optimized(video_id, client_ip)
        
        return {
            "success": True,
            "video_id": result["video_id"],
            "language": result["language"],
            "method_used": result["method_used"],
            "transcript_count": result["transcript_count"],
            "first_few_segments": result["segments"][:3],
            "full_text_preview": " ".join([s['text'] for s in result["segments"][:10]]),
            "cached": "cached_at" in result,
            "proxy_used": result.get("proxy_used")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing {video_url}: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "method_used": "optimized-yt-dlp"
        }

@app.post("/transcript")
async def get_full_transcript(video_id: str, request: Request):
    """Full transcript endpoint"""
    try:
        client_ip = request.client.host if request.client else "unknown"
        clean_video_id = extract_video_id(video_id)
        
        result = await get_transcript_optimized(clean_video_id, client_ip)
        
        return {
            "success": True,
            "video_id": result["video_id"],
            "language": result["language"],
            "transcript": result["segments"],
            "total_segments": result["transcript_count"],
            "method_used": result["method_used"],
            "cached": "cached_at" in result,
            "proxy_used": result.get("proxy_used")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing {video_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__
            }
        )

if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", 8002))
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        workers=1,
        access_log=True,
        log_level="info"
    )