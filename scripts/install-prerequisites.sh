#!/bin/bash

# Script to install prerequisites for AWS Connect - Salesforce POC

echo "=========================================="
echo "Installing Prerequisites"
echo "=========================================="
echo ""

# Detect OS
OS="$(uname -s)"
case "${OS}" in
    Darwin*)    PLATFORM=macOS;;
    Linux*)     PLATFORM=Linux;;
    *)          PLATFORM="UNKNOWN:${OS}"
esac

echo "Detected platform: $PLATFORM"
echo ""

# Check AWS CLI
echo "Checking AWS CLI..."
if command -v aws &> /dev/null; then
    AWS_VERSION=$(aws --version)
    echo "✅ AWS CLI is installed: $AWS_VERSION"
else
    echo "❌ AWS CLI is not installed"
    echo ""
    if [ "$PLATFORM" = "macOS" ]; then
        echo "Install with: brew install awscli"
        echo "Or download from: https://aws.amazon.com/cli/"
    else
        echo "Install from: https://aws.amazon.com/cli/"
    fi
    exit 1
fi

# Check Python
echo ""
echo "Checking Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version)
    echo "✅ Python is installed: $PYTHON_VERSION"
else
    echo "❌ Python 3 is not installed"
    echo "Install from: https://www.python.org/downloads/"
    exit 1
fi

# Check SAM CLI
echo ""
echo "Checking AWS SAM CLI..."
if command -v sam &> /dev/null; then
    SAM_VERSION=$(sam --version)
    echo "✅ AWS SAM CLI is installed: $SAM_VERSION"
else
    echo "❌ AWS SAM CLI is not installed"
    echo ""
    if [ "$PLATFORM" = "macOS" ]; then
        echo "Installing AWS SAM CLI via Homebrew..."
        if command -v brew &> /dev/null; then
            brew tap aws/tap
            brew install aws-sam-cli
            echo "✅ AWS SAM CLI installed"
        else
            echo "Homebrew not found. Install Homebrew first:"
            echo "/bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
            exit 1
        fi
    else
        echo "Install from: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
        exit 1
    fi
fi

# Check AWS credentials
echo ""
echo "Checking AWS credentials..."
if aws sts get-caller-identity &> /dev/null; then
    ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    REGION=$(aws configure get region)
    echo "✅ AWS credentials are configured"
    echo "   Account: $ACCOUNT_ID"
    echo "   Region: $REGION"
else
    echo "❌ AWS credentials are not configured"
    echo ""
    echo "Run: aws configure"
    echo ""
    echo "You'll need:"
    echo "  - AWS Access Key ID"
    echo "  - AWS Secret Access Key"
    echo "  - Default region (e.g., us-east-1)"
    exit 1
fi

echo ""
echo "=========================================="
echo "✅ All prerequisites are installed!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Set up Salesforce Connected App (see QUICKSTART.md)"
echo "2. Run: ./scripts/setup-salesforce-secret.sh"
echo "3. Run: sam build && sam deploy --guided"
echo ""

