# 🚀 Railway Deployment Guide for Production YT-DLP Service

## Overview
This guide will help you deploy the production-ready YouTube Transcript service to Railway, capable of handling millions of users with intelligent proxy rotation.

## 🎯 Features
- **Smart Proxy Rotation**: Premium proxies + free proxy fallback
- **Auto-scaling**: Handles rate limits and failures gracefully
- **Memory Caching**: 30-minute cache with LRU eviction
- **Rate Limiting**: 50 requests/hour per IP
- **Railway Optimized**: Single worker, health checks, auto-restart

## 📋 Prerequisites
1. Railway account (free tier works for testing)
2. GitHub repository with your code
3. Optional: Premium proxy credentials

## 🚀 Deployment Steps

### 1. Prepare Your Repository
```bash
# Make sure these files are in your repo:
youtube-transcript-service/
├── scaled_yt_dlp.py          # Main application
├── requirements.txt          # Python dependencies
├── Dockerfile               # Railway container config
├── railway.json            # Railway deployment config
└── RAILWAY_DEPLOYMENT.md   # This guide
```

### 2. Deploy to Railway

#### Option A: GitHub Integration (Recommended)
1. Go to [Railway.app](https://railway.app)
2. Click "Start a New Project"
3. Select "Deploy from GitHub repo"
4. Choose your repository
5. Railway will auto-detect the Dockerfile

#### Option B: Railway CLI
```bash
# Install Railway CLI
npm install -g @railway/cli

# Login to Railway
railway login

# Initialize project
railway init

# Deploy
railway up
```

### 3. Configure Environment Variables

In Railway dashboard, add these environment variables:

#### Required Variables:
```bash
PORT=8002                    # Railway will override this
MAX_WORKERS=3               # Optimize for Railway resources
PYTHONUNBUFFERED=1          # Better logging
```

#### Optional Premium Proxy Configuration:
```bash
# Format: host1:port1:user1:pass1,host2:port2:user2:pass2
PREMIUM_PROXIES=proxy1.example.com:8080:username1:password1,proxy2.example.com:8080:username2:password2
```

### 4. Verify Deployment

Once deployed, test your endpoints:

```bash
# Replace YOUR_RAILWAY_URL with your actual Railway URL
curl https://your-app.railway.app/health

# Test transcript extraction
curl -X POST "https://your-app.railway.app/transcript-simple" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "video_url=dQw4w9WgXcQ"
```

## 🔧 Configuration Options

### Proxy Configuration

#### Premium Proxies (Recommended for Production)
```bash
# Environment variable format:
PREMIUM_PROXIES=host1:port1:user1:pass1,host2:port2:user2:pass2

# Example with real proxy services:
PREMIUM_PROXIES=rotating-residential.brightdata.com:22225:username:password,premium.oxylabs.io:8001:customer-username:password
```

#### Free Proxy Sources (Automatic Fallback)
The service automatically fetches free proxies from:
- ProxyScrape API
- GitHub proxy lists
- Multiple community sources

### Scaling Configuration

#### For High Traffic (Millions of Users):
```bash
MAX_WORKERS=5               # More concurrent requests
```

#### For Railway Free Tier:
```bash
MAX_WORKERS=2               # Conservative resource usage
```

## 📊 Monitoring & Health Checks

### Health Check Endpoints:
- `GET /health` - Basic health status
- `GET /stats` - Detailed statistics
- `GET /proxy-status` - Proxy health monitoring

### Key Metrics to Monitor:
- Proxy success rates
- Cache hit rates
- Rate limiting triggers
- Error rates by proxy type

## 🛠 Troubleshooting

### Common Issues:

#### 1. Service Not Starting
```bash
# Check Railway logs
railway logs

# Common fixes:
# - Ensure Dockerfile is in root directory
# - Check Python dependencies in requirements.txt
# - Verify PORT environment variable
```

#### 2. Proxy Issues
```bash
# Check proxy status
curl https://your-app.railway.app/proxy-status

# Refresh free proxies manually
curl -X POST https://your-app.railway.app/refresh-proxies
```

#### 3. Rate Limiting
```bash
# The service automatically handles YouTube rate limits
# Monitor via /stats endpoint
curl https://your-app.railway.app/stats
```

## 💰 Cost Optimization

### Railway Free Tier:
- 500 hours/month execution time
- Good for development and testing
- Automatic sleep after inactivity

### Railway Pro ($5/month):
- Unlimited execution time
- Better for production
- No sleep mode

### Proxy Costs:
- **Free proxies**: $0 (included)
- **Premium proxies**: $50-200/month for high volume
- **Recommended**: Start with free, upgrade to premium as needed

## 🔒 Security Best Practices

1. **Environment Variables**: Store sensitive data in Railway environment variables
2. **Rate Limiting**: Built-in protection against abuse
3. **Proxy Rotation**: Reduces detection risk
4. **Error Handling**: No sensitive information in error messages

## 📈 Scaling for Millions of Users

### Phase 1: Single Railway Instance (0-10K users)
- Use current configuration
- Monitor proxy success rates
- Add premium proxies as needed

### Phase 2: Multiple Instances (10K-100K users)
- Deploy multiple Railway services
- Use load balancer (Cloudflare, AWS ALB)
- Add Redis for shared caching

### Phase 3: Enterprise Scale (100K+ users)
- Kubernetes deployment
- Dedicated proxy infrastructure
- Database for transcript storage
- CDN for caching

## 🚀 Next Steps After Deployment

1. **Test thoroughly** with various YouTube videos
2. **Monitor proxy performance** via `/proxy-status`
3. **Set up alerts** for service health
4. **Configure premium proxies** for better reliability
5. **Update your Next.js app** to use the Railway URL

## 📞 Support

If you encounter issues:
1. Check Railway logs: `railway logs`
2. Test health endpoint: `/health`
3. Monitor proxy status: `/proxy-status`
4. Review error messages in application logs

## 🎉 Success Indicators

Your deployment is successful when:
- ✅ Health check returns "healthy"
- ✅ Transcript extraction works for test videos
- ✅ Proxy rotation is functioning
- ✅ Cache is working (check `/stats`)
- ✅ Rate limiting is active

---

**Ready to handle millions of users with intelligent proxy rotation! 🚀**