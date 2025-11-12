#!/bin/bash

# Script to create Salesforce credentials in AWS Secrets Manager
# This makes it easier to set up the integration

echo "=========================================="
echo "AWS Connect - Salesforce Integration Setup"
echo "=========================================="
echo ""

# Check if AWS CLI is configured
echo "Checking AWS credentials..."
if ! aws sts get-caller-identity &> /dev/null; then
    echo "❌ AWS credentials are not configured or invalid"
    echo ""
    echo "Please run: aws configure"
    echo "You'll need:"
    echo "  - AWS Access Key ID"
    echo "  - AWS Secret Access Key"
    echo "  - Default region (e.g., us-east-1)"
    exit 1
fi

echo "✅ AWS credentials are valid"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=$(aws configure get region)
echo "   Account: $ACCOUNT_ID"
echo "   Region: $REGION"
echo ""

# Prompt for Salesforce credentials
echo "Please enter your Salesforce credentials:"
echo ""

read -p "Salesforce Login URL [https://login.salesforce.com]: " LOGIN_URL
LOGIN_URL=${LOGIN_URL:-https://login.salesforce.com}

read -p "Consumer Key (Client ID): " CLIENT_ID
if [ -z "$CLIENT_ID" ]; then
    echo "❌ Consumer Key is required"
    exit 1
fi

read -sp "Consumer Secret (Client Secret): " CLIENT_SECRET
echo ""
if [ -z "$CLIENT_SECRET" ]; then
    echo "❌ Consumer Secret is required"
    exit 1
fi

read -p "Salesforce Username: " USERNAME
if [ -z "$USERNAME" ]; then
    echo "❌ Username is required"
    exit 1
fi

read -sp "Salesforce Password: " PASSWORD
echo ""
if [ -z "$PASSWORD" ]; then
    echo "❌ Password is required"
    exit 1
fi

read -sp "Security Token: " SECURITY_TOKEN
echo ""
if [ -z "$SECURITY_TOKEN" ]; then
    echo "❌ Security Token is required"
    exit 1
fi

echo ""
echo "Creating secret in AWS Secrets Manager..."

# Create the secret
SECRET_STRING=$(cat <<EOF
{
    "login_url": "$LOGIN_URL",
    "client_id": "$CLIENT_ID",
    "client_secret": "$CLIENT_SECRET",
    "username": "$USERNAME",
    "password": "$PASSWORD",
    "security_token": "$SECURITY_TOKEN"
}
EOF
)

if aws secretsmanager create-secret \
    --name salesforce/credentials \
    --description "Salesforce credentials for AWS Connect integration" \
    --secret-string "$SECRET_STRING" \
    --region "$REGION" &> /dev/null; then
    echo "✅ Secret created successfully: salesforce/credentials"
else
    echo "⚠️  Secret might already exist. Updating..."
    if aws secretsmanager update-secret \
        --secret-id salesforce/credentials \
        --secret-string "$SECRET_STRING" \
        --region "$REGION" &> /dev/null; then
        echo "✅ Secret updated successfully: salesforce/credentials"
    else
        echo "❌ Failed to create or update secret"
        exit 1
    fi
fi

echo ""
echo "=========================================="
echo "✅ Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Run: sam build"
echo "2. Run: sam deploy --guided"
echo "3. Follow the instructions in SETUP.md to configure AWS Connect"
echo ""

