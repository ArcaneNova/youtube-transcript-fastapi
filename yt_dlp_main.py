from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import re
import os
import tempfile
import yt_dlp
import webvtt
from pathlib import Path
import uuid

app = FastAPI(
    title="YouTube Transcript API - YT-DLP Version",
    description="A FastAPI service using yt-dlp to extract transcripts from YouTube videos",
    version="3.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TranscriptRequest(BaseModel):
    video_id: str
    languages: Optional[List[str]] = ["en"]

class TranscriptSegment(BaseModel):
    text: str
    start: float
    duration: float

class TranscriptResponse(BaseModel):
    success: bool
    video_id: str
    language: str
    transcript: List[TranscriptSegment]
    total_segments: int
    method_used: str

class ErrorResponse(BaseModel):
    success: bool
    error: str
    error_type: str
    suggestions: List[str]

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

def download_captions_with_ytdlp(video_url: str, languages: List[str] = None) -> tuple:
    """Download captions using yt-dlp"""
    if languages is None:
        languages = ['en']
    
    # Create temporary directory
    temp_dir = tempfile.mkdtemp()
    session_id = str(uuid.uuid4())[:8]
    
    try:
        # Configure yt-dlp options
        ydl_opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': languages + ['en', 'en-US', 'en-GB'],  # Fallback languages
            'subtitlesformat': 'vtt',
            'outtmpl': os.path.join(temp_dir, f'{session_id}_%(id)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Extract video info and download captions
            info = ydl.extract_info(video_url, download=True)
            video_id = info.get('id')
            
            # Look for downloaded caption files
            caption_files = []
            for file in os.listdir(temp_dir):
                if file.startswith(session_id) and file.endswith('.vtt'):
                    caption_files.append(os.path.join(temp_dir, file))
            
            if not caption_files:
                raise Exception("No caption files were downloaded")
            
            # Use the first available caption file
            vtt_path = caption_files[0]
            
            # Determine language from filename
            detected_lang = "en"
            for lang in languages:
                if f".{lang}." in os.path.basename(vtt_path):
                    detected_lang = lang
                    break
            
            return vtt_path, video_id, detected_lang, temp_dir
            
    except Exception as e:
        # Clean up temp directory on error
        import shutil
        try:
            shutil.rmtree(temp_dir)
        except:
            pass
        raise e

def vtt_to_segments(vtt_path: str) -> List[dict]:
    """Convert VTT file to transcript segments"""
    try:
        captions = webvtt.read(vtt_path)
        segments = []
        
        for caption in captions:
            # Parse start time
            start_time = caption.start_in_seconds
            end_time = caption.end_in_seconds
            duration = end_time - start_time
            
            # Clean text
            text = caption.text.strip()
            text = re.sub(r'<[^>]+>', '', text)  # Remove HTML tags
            text = re.sub(r'\n+', ' ', text)     # Replace newlines with spaces
            text = re.sub(r'\s+', ' ', text)     # Normalize whitespace
            
            if text:  # Only add non-empty segments
                segments.append({
                    'text': text,
                    'start': start_time,
                    'duration': duration
                })
        
        return segments
        
    except Exception as e:
        raise Exception(f"Error parsing VTT file: {str(e)}")

def cleanup_temp_files(temp_dir: str):
    """Clean up temporary files"""
    try:
        import shutil
        shutil.rmtree(temp_dir)
    except:
        pass

@app.get("/")
async def root():
    return {
        "message": "YouTube Transcript API - YT-DLP Version",
        "version": "3.0.0",
        "method": "Using yt-dlp for reliable caption extraction",
        "status": "Should work better than transcript-specific libraries",
        "endpoints": {
            "transcript": "/transcript",
            "transcript-simple": "/transcript-simple",
            "health": "/health"
        }
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "service": "youtube-transcript-ytdlp", 
        "version": "3.0.0",
        "method": "yt-dlp"
    }

@app.post("/transcript", response_model=TranscriptResponse)
async def get_transcript(request: TranscriptRequest):
    temp_dir = None
    try:
        # Extract video ID and create full URL
        video_id = extract_video_id(request.video_id)
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        
        # Download captions using yt-dlp
        vtt_path, actual_video_id, detected_lang, temp_dir = download_captions_with_ytdlp(
            video_url, request.languages
        )
        
        # Convert VTT to segments
        segments_data = vtt_to_segments(vtt_path)
        
        # Convert to response format
        transcript_segments = [
            TranscriptSegment(
                text=segment['text'],
                start=segment['start'],
                duration=segment['duration']
            )
            for segment in segments_data
        ]
        
        return TranscriptResponse(
            success=True,
            video_id=actual_video_id,
            language=detected_lang,
            transcript=transcript_segments,
            total_segments=len(transcript_segments),
            method_used="yt-dlp"
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                success=False,
                error=str(e),
                error_type="InvalidInput",
                suggestions=[
                    "Provide a valid YouTube URL",
                    "Or provide the video ID directly (11 characters)",
                    "Make sure the URL is accessible and public"
                ]
            ).model_dump()
        )
        
    except Exception as e:
        error_msg = str(e).lower()
        
        if "no caption" in error_msg or "subtitle" in error_msg:
            raise HTTPException(
                status_code=404,
                detail=ErrorResponse(
                    success=False,
                    error="No captions available for this video",
                    error_type="NoCaptionsAvailable",
                    suggestions=[
                        "Try a different video that has captions enabled",
                        "Look for videos with the CC (closed captions) icon",
                        "Educational content often has better caption support"
                    ]
                ).model_dump()
            )
        else:
            raise HTTPException(
                status_code=500,
                detail=ErrorResponse(
                    success=False,
                    error=f"Error: {str(e)}",
                    error_type=type(e).__name__,
                    suggestions=[
                        "Try again in a few moments",
                        "Check if the video ID is correct",
                        "Make sure the video is public and accessible"
                    ]
                ).model_dump()
            )
    
    finally:
        # Always clean up temporary files
        if temp_dir:
            cleanup_temp_files(temp_dir)

@app.post("/transcript-simple")
async def get_transcript_simple(video_url: str):
    """Simplified endpoint for quick testing"""
    temp_dir = None
    try:
        video_id = extract_video_id(video_url)
        full_url = f"https://www.youtube.com/watch?v={video_id}"
        
        # Download captions
        vtt_path, actual_video_id, detected_lang, temp_dir = download_captions_with_ytdlp(
            full_url, ['en', 'es', 'fr', 'de']
        )
        
        # Convert to segments
        segments_data = vtt_to_segments(vtt_path)
        
        return {
            "success": True,
            "video_id": actual_video_id,
            "language": detected_lang,
            "method_used": "yt-dlp",
            "transcript_count": len(segments_data),
            "first_few_segments": segments_data[:3],
            "full_text_preview": " ".join([segment['text'] for segment in segments_data[:10]])
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "method_used": "yt-dlp"
        }
    
    finally:
        if temp_dir:
            cleanup_temp_files(temp_dir)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)  # Different port