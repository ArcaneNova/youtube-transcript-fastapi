# Optimized Dockerfile for Railway deployment
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies with optimizations
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy optimized application
COPY optimized_yt_dlp.py .

# Create non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app && \
    mkdir -p /tmp/ytdlp && \
    chown -R appuser:appuser /tmp/ytdlp

USER appuser

# Set environment variables optimized for performance
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PORT=8002
ENV MAX_WORKERS=8
ENV TEMP_DIR=/tmp/ytdlp

# Expose port
EXPOSE $PORT

# Optimized health check
HEALTHCHECK --interval=30s --timeout=15s --start-period=5s --retries=2 \
    CMD curl -f http://localhost:$PORT/health || exit 1

# Run the optimized application
CMD ["python", "optimized_yt_dlp.py"]