# AWS Connect + Salesforce Integration POC

Complete proof-of-concept demonstrating AWS Connect integration with Salesforce for voice calls, SMS, and agent workspace.

## Features

### Voice Integration
- **Inbound calls** to AWS Connect number: `+1 (833) 901-3382`
- **Automatic customer lookup** in Salesforce by phone number
- **Automatic case creation** for every call
- **Customer information** passed to agents

### SMS Integration (Bidirectional)
- **Inbound SMS** to End User Messaging number: `+1 (844) 566-3339`
- **Outbound SMS** via Lambda function
- **Automatic case creation** from SMS
- **Customer lookup** and personalized responses

### Agent Workspace
- **Custom web application** for agents
- **Embedded AWS Connect CCP** (Contact Control Panel)
- **Real-time customer information** display
- **Case creation form** with rich fields
- **Activity logging** and tracking

### Voicemail System
- **Automatic voicemail recording** when agents unavailable
- **Voicemail manager UI** for reviewing messages
- **S3 storage** for audio recordings
- **DynamoDB metadata** storage
- **Playback controls** with status tracking

---

## Quick Start

### Start Agent Workspace

```bash
./start-agent-workspace.sh
```

Then open: http://localhost:8080

For HTTPS (required for AWS Connect CCP):
```bash
# In another terminal
ngrok http 8080
```

### Configure AWS Connect Approved Origins

Add your agent workspace URL:
1. Go to AWS Connect Console
2. Select instance: `salesforce-poc-1762819560`
3. Application integration → Approved origins
4. Add your URL (ngrok HTTPS URL)

### Test the Integration

**Voice Test:**
1. Login to agent workspace
2. Set status to "Available"
3. Call: `+1 (833) 901-3382`
4. Fill out case form
5. Create case in Salesforce

---

## Project Structure

```
awsconnect/
├── lambda/
│   ├── salesforce_integration.py      # Voice call integration
│   ├── sms_integration.py              # SMS integration
│   ├── agent_case_creation.py          # Agent workspace API
│   ├── voicemail_handler.py            # Voicemail handler
│   └── requirements.txt                # Python dependencies
├── agent-workspace/
│   ├── index.html                      # Agent workspace UI
│   ├── app.js                          # AWS Connect Streams integration
│   ├── voicemail.html                  # Voicemail manager UI
│   ├── voicemail.js                    # Voicemail manager logic
│   ├── styles.css                      # Styling
│   └── amazon-connect-streams.js       # AWS Connect Streams SDK
├── contact-flows/
│   ├── customer-lookup-flow.json       # Main contact flow
│   └── voicemail-flow.json             # Voicemail flow
├── scripts/
│   ├── install-prerequisites.sh        # Install dependencies
│   ├── setup-salesforce-secret.sh      # Setup Salesforce credentials
│   └── test-lambda.sh                  # Test Lambda functions
├── template.yaml                       # SAM template (main)
├── voicemail-template.yaml             # SAM template (voicemail)
├── beep.wav                            # Voicemail beep sound
├── start-agent-workspace.sh            # Quick start script
└── README.md                           # This file
```

---

## Architecture

```
Customer → AWS Connect → Lambda → Salesforce
              ↓
         Agent Workspace
         (Web Application)
              ↓
         API Gateway → Lambda → Salesforce

Voicemail Flow:
Customer → AWS Connect → S3 (Recording) + DynamoDB (Metadata)
                            ↓
                    Voicemail Manager UI
```

---

## Resources

### AWS Connect
- **Instance**: salesforce-poc-1762819560
- **Phone**: +1 (833) 901-3382
- **URL**: https://salesforce-poc-1762819560.my.connect.aws

### Lambda Functions
- **Voice**: AWSConnect-Salesforce-Integration
- **SMS**: AWSConnect-SMS-Integration
- **Agent API**: AWSConnect-Agent-Case-Creation
- **Voicemail**: AWSConnect-Voicemail-Handler

### API Gateway
- **Agent API**: https://216010bix3.execute-api.us-east-1.amazonaws.com/prod/create-case
- **Voicemail API**: https://c1rahhk284.execute-api.us-east-1.amazonaws.com/Prod/voicemail/

### S3 Bucket
- **Voicemail Recordings**: awsconnect-voicemail-recordings-628952551539

### DynamoDB Table
- **Voicemail Metadata**: VoicemailMetadata

---

## Testing

### Test Voice Integration

1. Create contact in Salesforce with phone `+14257530426`
2. Call `+1 (833) 901-3382`
3. Agent sees customer info
4. Fill case form and submit
5. Verify case in Salesforce

### Test SMS Integration

1. Send SMS to `+1 (844) 566-3339`
2. Check logs: `aws logs tail /aws/lambda/AWSConnect-SMS-Integration --follow`
3. Verify case created

### Test Voicemail System

1. Call `+1 (833) 901-3382` when no agents available
2. Leave a voicemail after the beep
3. Open voicemail manager: http://localhost:8080/voicemail.html
4. Review and play voicemail recordings

---

## Deployment

### Prerequisites

```bash
# Install AWS SAM CLI
brew install aws-sam-cli

# Install Python dependencies
pip install -r lambda/requirements.txt
```

### Deploy Main Stack

```bash
sam build --template template.yaml
sam deploy --guided
```

### Deploy Voicemail Stack

```bash
sam build --template voicemail-template.yaml
sam deploy --guided
```

### Setup Salesforce Credentials

```bash
./scripts/setup-salesforce-secret.sh
```

---

## Troubleshooting

### Agent Workspace Not Loading
- Check approved origins in AWS Connect
- Use HTTPS (ngrok)
- Check browser console

### Case Creation Fails
- Verify API Gateway URL in app.js
- Check Lambda logs
- Verify Salesforce credentials

### Voicemail Not Recording
- Verify recording behavior is enabled in contact flow
- Check S3 bucket permissions
- Review Lambda CloudWatch logs
- Ensure contact flow has disconnect handler

---

## License

MIT License - See LICENSE file for details

