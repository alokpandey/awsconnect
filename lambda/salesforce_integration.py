"""
AWS Lambda function for AWS Connect - Salesforce Integration POC
This function:
1. Looks up a customer in Salesforce by phone number
2. Creates a Case in Salesforce for the call
"""

import json
import os
import boto3
from datetime import datetime
import urllib.request
import urllib.parse
import urllib.error

# Salesforce credentials - stored in AWS Secrets Manager
secrets_client = boto3.client('secretsmanager')

def get_salesforce_credentials():
    """Retrieve Salesforce credentials from AWS Secrets Manager"""
    try:
        secret_name = os.environ.get('SALESFORCE_SECRET_NAME', 'salesforce/credentials')
        response = secrets_client.get_secret_value(SecretId=secret_name)
        return json.loads(response['SecretString'])
    except Exception as e:
        print(f"Error retrieving Salesforce credentials: {str(e)}")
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

def lookup_contact_by_phone(access_token, instance_url, phone_number):
    """Look up a Contact in Salesforce by phone number"""
    # Clean phone number (remove special characters)
    clean_phone = ''.join(filter(str.isdigit, phone_number))
    
    # SOQL query to find contact by phone
    query = f"SELECT Id, Name, Email, Phone, AccountId, Account.Name FROM Contact WHERE Phone LIKE '%{clean_phone[-10:]}%' LIMIT 1"
    
    query_url = f"{instance_url}/services/data/v58.0/query?q={urllib.parse.quote(query)}"
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    req = urllib.request.Request(query_url, headers=headers)
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            if result['totalSize'] > 0:
                return result['records'][0]
            return None
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"Error looking up contact: {error_body}")
        return None

def create_case(access_token, instance_url, contact_info, phone_number):
    """Create a Case in Salesforce for the call"""
    case_url = f"{instance_url}/services/data/v58.0/sobjects/Case"
    
    case_data = {
        'Subject': f'Inbound Call from {contact_info.get("Name", "Unknown") if contact_info else phone_number}',
        'Description': f'Call received at {datetime.utcnow().isoformat()}',
        'Origin': 'Phone',
        'Status': 'New',
        'Priority': 'Medium'
    }
    
    # Add contact and account if found
    if contact_info:
        case_data['ContactId'] = contact_info['Id']
        if contact_info.get('AccountId'):
            case_data['AccountId'] = contact_info['AccountId']
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    data = json.dumps(case_data).encode('utf-8')
    req = urllib.request.Request(case_url, data=data, headers=headers, method='POST')
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['id']
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"Error creating case: {error_body}")
        return None

def lambda_handler(event, context):
    """
    Main Lambda handler for AWS Connect integration
    
    Expected input from AWS Connect:
    {
        "Details": {
            "ContactData": {
                "CustomerEndpoint": {
                    "Address": "+1234567890"
                }
            }
        }
    }
    """
    print(f"Received event: {json.dumps(event)}")
    
    try:
        # Extract phone number from AWS Connect event
        phone_number = event['Details']['ContactData']['CustomerEndpoint']['Address']
        print(f"Looking up customer with phone: {phone_number}")
        
        # Get Salesforce credentials and access token
        credentials = get_salesforce_credentials()
        access_token, instance_url = get_salesforce_access_token(credentials)
        
        # Look up contact in Salesforce
        contact_info = lookup_contact_by_phone(access_token, instance_url, phone_number)
        
        # Create a case for this call
        case_id = create_case(access_token, instance_url, contact_info, phone_number)
        
        # Prepare response for AWS Connect
        response = {
            'CustomerFound': contact_info is not None,
            'CaseId': case_id or 'Not Created'
        }
        
        if contact_info:
            response.update({
                'CustomerName': contact_info.get('Name', 'Unknown'),
                'CustomerEmail': contact_info.get('Email', 'N/A'),
                'CustomerPhone': contact_info.get('Phone', phone_number),
                'AccountName': contact_info.get('Account', {}).get('Name', 'N/A') if contact_info.get('Account') else 'N/A',
                'ContactId': contact_info.get('Id', ''),
                'AccountId': contact_info.get('AccountId', '')
            })
        else:
            response.update({
                'CustomerName': 'Unknown Customer',
                'CustomerEmail': 'N/A',
                'CustomerPhone': phone_number,
                'AccountName': 'N/A',
                'ContactId': '',
                'AccountId': ''
            })
        
        print(f"Response: {json.dumps(response)}")
        return response
        
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        # Return error response that AWS Connect can handle
        return {
            'CustomerFound': False,
            'CustomerName': 'Error',
            'CustomerEmail': 'N/A',
            'CustomerPhone': 'N/A',
            'AccountName': 'N/A',
            'ContactId': '',
            'AccountId': '',
            'CaseId': 'Error',
            'ErrorMessage': str(e)
        }

