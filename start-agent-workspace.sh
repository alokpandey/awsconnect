#!/bin/bash

echo "🚀 Starting Agent Workspace..."
echo ""
echo "📋 Prerequisites:"
echo "   ✅ Lambda functions deployed"
echo "   ✅ API Gateway configured"
echo "   ✅ AWS Connect instance running"
echo ""

# Check if in correct directory
if [ ! -d "agent-workspace" ]; then
    echo "❌ Error: agent-workspace directory not found"
    echo "   Please run this script from /Users/alokpandey/awsconnect"
    exit 1
fi

cd agent-workspace

echo "🌐 Starting local web server..."
echo ""
echo "📱 Agent Workspace will be available at:"
echo "   http://localhost:8080"
echo ""
echo "⚠️  IMPORTANT: For AWS Connect CCP to work properly, you need HTTPS."
echo ""
echo "🔧 Options:"
echo ""
echo "   Option 1: Use ngrok for HTTPS (Recommended for testing)"
echo "   ---------------------------------------------------------"
echo "   1. Install ngrok: https://ngrok.com/download"
echo "   2. In another terminal, run: ngrok http 8080"
echo "   3. Use the HTTPS URL provided by ngrok"
echo "   4. Add that URL to AWS Connect approved origins"
echo ""
echo "   Option 2: Deploy to AWS (Recommended for production)"
echo "   -----------------------------------------------------"
echo "   See AGENT_WORKSPACE_SETUP.md for deployment instructions"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🔴 Press Ctrl+C to stop the server"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Start Python HTTP server
python3 -m http.server 8080

