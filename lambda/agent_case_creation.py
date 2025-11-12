"""
AWS Lambda function for Agent-submitted Case Creation
Handles case creation from the agent workspace web application
"""

import json
import os
import boto3
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')

def get_salesforce_credentials():
    """Retrieve Salesforce credentials from AWS Secrets Manager"""
    secret_name = os.environ.get('SALESFORCE_SECRET_NAME', 'salesforce/credentials')
    
    try:
        response = secrets_client.get_secret_value(SecretId=secret_name)
        return json.loads(response['SecretString'])
    except Exception as e:
        print(f"Error retrieving secret: {str(e)}")
        raise

def get_salesforce_access_token(credentials):
    """Get Salesforce OAuth access token"""
    token_url = f"{credentials['login_url']}/services/oauth2/token"
    
    params = {
        'grant_type': 'password',
        'client_id': credentials['client_id'],
        'client_secret': credentials['client_secret'],
        'username': credentials['username'],
        'password': credentials['password'] + credentials.get('security_token', '')
    }
    
    data = urllib.parse.urlencode(params).encode('utf-8')
    req = urllib.request.Request(token_url, data=data)
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['access_token'], result['instance_url']
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"Error getting access token: {error_body}")
        raise

def create_case_in_salesforce(access_token, instance_url, case_data):
    """Create a Case in Salesforce with agent-provided data"""
    case_url = f"{instance_url}/services/data/v58.0/sobjects/Case"
    
    # Build case object
    salesforce_case = {
        'Subject': case_data['subject'],
        'Description': case_data['description'],
        'Priority': case_data['priority'],
        'Type': case_data['type'],
        'Status': case_data['status'],
        'Origin': case_data['origin']
    }
    
    # Add contact and account if provided
    if case_data.get('contactId'):
        salesforce_case['ContactId'] = case_data['contactId']
    
    if case_data.get('accountId'):
        salesforce_case['AccountId'] = case_data['accountId']
    
    # Add agent notes to description if provided
    if case_data.get('notes'):
        salesforce_case['Description'] += f"\n\n--- Agent Notes ---\n{case_data['notes']}"
    
    # Add phone number to description
    if case_data.get('phoneNumber'):
        salesforce_case['Description'] += f"\n\n--- Call Details ---\nPhone: {case_data['phoneNumber']}"
    
    # Add AWS Connect contact ID if provided
    if case_data.get('connectContactId'):
        salesforce_case['Description'] += f"\nConnect Contact ID: {case_data['connectContactId']}"
    
    # Add timestamp
    salesforce_case['Description'] += f"\nCreated: {datetime.utcnow().isoformat()}"
    
    data = json.dumps(salesforce_case).encode('utf-8')
    req = urllib.request.Request(case_url, data=data, method='POST')
    req.add_header('Authorization', f'Bearer {access_token}')
    req.add_header('Content-Type', 'application/json')
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['id']
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"Error creating case: {error_body}")
        raise

def lambda_handler(event, context):
    """
    Lambda handler for agent case creation
    Expects case data in the event body
    """
    print(f"Received event: {json.dumps(event)}")
    
    try:
        # Parse request body
        if isinstance(event.get('body'), str):
            body = json.loads(event['body'])
        else:
            body = event.get('body', event)
        
        # Validate required fields
        required_fields = ['subject', 'description', 'priority', 'type', 'status', 'origin']
        missing_fields = [field for field in required_fields if not body.get(field)]
        
        if missing_fields:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Headers': 'Content-Type',
                    'Access-Control-Allow-Methods': 'POST, OPTIONS'
                },
                'body': json.dumps({
                    'error': f'Missing required fields: {", ".join(missing_fields)}'
                })
            }
        
        # Get Salesforce credentials and access token
        credentials = get_salesforce_credentials()
        access_token, instance_url = get_salesforce_access_token(credentials)
        
        # Create case in Salesforce
        case_id = create_case_in_salesforce(access_token, instance_url, body)
        
        print(f"Case created successfully: {case_id}")
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            },
            'body': json.dumps({
                'success': True,
                'caseId': case_id,
                'message': 'Case created successfully'
            })
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            },
            'body': json.dumps({
                'error': str(e),
                'message': 'Failed to create case'
            })
        }

