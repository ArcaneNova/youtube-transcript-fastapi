#!/bin/bash

# 🚀 Production Deployment Script for YT-DLP Service
# This script helps deploy the service to Railway

echo "🚀 YT-DLP Production Service Deployment"
echo "======================================"

# Check if Railway CLI is installed
if ! command -v railway &> /dev/null; then
    echo "❌ Railway CLI not found. Installing..."
    npm install -g @railway/cli
fi

# Check if we're in the right directory
if [ ! -f "scaled_yt_dlp.py" ]; then
    echo "❌ Please run this script from the youtube-transcript-service directory"
    exit 1
fi

echo "✅ Found production files"

# Test the service locally first
echo "🧪 Testing service locally..."
python test_production.py

if [ $? -eq 0 ]; then
    echo "✅ Local tests passed!"
else
    echo "⚠️ Some local tests failed, but continuing with deployment..."
fi

# Login to Railway
echo "🔐 Logging into Railway..."
railway login

# Initialize or link project
if [ ! -f "railway.toml" ]; then
    echo "🆕 Initializing new Railway project..."
    railway init
else
    echo "🔗 Using existing Railway project"
fi

# Set environment variables
echo "⚙️ Setting environment variables..."
railway variables set PORT=8002
railway variables set MAX_WORKERS=3
railway variables set PYTHONUNBUFFERED=1

# Ask for premium proxies
echo ""
read -p "Do you have premium proxies to configure? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Enter your premium proxies in format: host1:port1:user1:pass1,host2:port2:user2:pass2"
    read -p "Premium proxies: " premium_proxies
    if [ ! -z "$premium_proxies" ]; then
        railway variables set PREMIUM_PROXIES="$premium_proxies"
        echo "✅ Premium proxies configured"
    fi
fi

# Deploy to Railway
echo "🚀 Deploying to Railway..."
railway up

if [ $? -eq 0 ]; then
    echo "✅ Deployment successful!"
    
    # Get the service URL
    SERVICE_URL=$(railway domain)
    
    if [ ! -z "$SERVICE_URL" ]; then
        echo "🌐 Service URL: https://$SERVICE_URL"
        
        # Test the deployed service
        echo "🧪 Testing deployed service..."
        python test_production.py "https://$SERVICE_URL"
        
        echo ""
        echo "🎉 Deployment Complete!"
        echo "======================================"
        echo "Service URL: https://$SERVICE_URL"
        echo ""
        echo "📋 Next Steps:"
        echo "1. Update your Next.js app to use: https://$SERVICE_URL"
        echo "2. Monitor service health: https://$SERVICE_URL/health"
        echo "3. Check proxy status: https://$SERVICE_URL/proxy-status"
        echo "4. View detailed stats: https://$SERVICE_URL/stats"
        echo ""
        echo "🔧 Useful Commands:"
        echo "railway logs          # View service logs"
        echo "railway status        # Check deployment status"
        echo "railway variables     # Manage environment variables"
        
    else
        echo "⚠️ Could not get service URL. Check Railway dashboard."
    fi
    
else
    echo "❌ Deployment failed. Check the logs:"
    railway logs
fi