"""
AWS Lambda function for bidirectional SMS integration with Salesforce
Handles incoming SMS messages and sends responses
"""

import json
import urllib.request
import urllib.parse
import urllib.error
import os
import boto3

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')
sns_client = boto3.client('sns')
pinpoint_client = boto3.client('pinpoint')
# End User Messaging (new SMS service)
eum_client = boto3.client('pinpoint-sms-voice-v2')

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

def lookup_contact_by_phone(access_token, instance_url, phone_number):
    """Look up a Salesforce contact by phone number"""
    # Clean phone number for SOQL query
    clean_phone = phone_number.replace('+', '').replace('-', '').replace(' ', '')
    
    # SOQL query to find contact
    query = f"SELECT Id, Name, Email, Phone, AccountId, Account.Name FROM Contact WHERE Phone LIKE '%{clean_phone[-10:]}%' LIMIT 1"
    
    query_url = f"{instance_url}/services/data/v57.0/query?q={urllib.parse.quote(query)}"
    
    req = urllib.request.Request(query_url)
    req.add_header('Authorization', f'Bearer {access_token}')
    req.add_header('Content-Type', 'application/json')
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            
            if result['totalSize'] > 0:
                contact = result['records'][0]
                return {
                    'found': True,
                    'contact_id': contact['Id'],
                    'name': contact['Name'],
                    'email': contact.get('Email', 'N/A'),
                    'phone': contact.get('Phone', phone_number),
                    'account_id': contact.get('AccountId', ''),
                    'account_name': contact.get('Account', {}).get('Name', 'N/A') if contact.get('Account') else 'N/A'
                }
            else:
                return {'found': False}
    except Exception as e:
        print(f"Error looking up contact: {str(e)}")
        return {'found': False}

def create_case(access_token, instance_url, phone_number, message, contact_info=None):
    """Create a case in Salesforce for the SMS"""
    case_url = f"{instance_url}/services/data/v57.0/sobjects/Case"
    
    case_data = {
        'Subject': f'SMS from {contact_info.get("name", "Unknown")} - {phone_number}',
        'Description': f'SMS Message: {message}\n\nFrom: {phone_number}',
        'Origin': 'Phone',
        'Status': 'New',
        'Priority': 'Medium'
    }
    
    if contact_info and contact_info.get('found'):
        case_data['ContactId'] = contact_info['contact_id']
        if contact_info.get('account_id'):
            case_data['AccountId'] = contact_info['account_id']
    
    data = json.dumps(case_data).encode('utf-8')
    req = urllib.request.Request(case_url, data=data, method='POST')
    req.add_header('Authorization', f'Bearer {access_token}')
    req.add_header('Content-Type', 'application/json')
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['id']
    except Exception as e:
        print(f"Error creating case: {str(e)}")
        return None

def send_sms(phone_number, message, pinpoint_app_id=None, eum_pool_id=None):
    """Send SMS using Amazon End User Messaging, Pinpoint, or SNS"""
    try:
        # Try End User Messaging first if pool_id is provided (recommended)
        if eum_pool_id:
            try:
                response = eum_client.send_text_message(
                    DestinationPhoneNumber=phone_number,
                    MessageBody=message,
                    MessageType='TRANSACTIONAL',
                    PoolId=eum_pool_id
                )
                message_id = response['MessageId']
                print(f"SMS sent via End User Messaging. MessageId: {message_id}")
                return message_id
            except Exception as eum_error:
                print(f"End User Messaging error, trying Pinpoint: {str(eum_error)}")

        # Try Pinpoint if app_id is provided
        if pinpoint_app_id:
            try:
                response = pinpoint_client.send_messages(
                    ApplicationId=pinpoint_app_id,
                    MessageRequest={
                        'Addresses': {
                            phone_number: {
                                'ChannelType': 'SMS'
                            }
                        },
                        'MessageConfiguration': {
                            'SMSMessage': {
                                'Body': message,
                                'MessageType': 'TRANSACTIONAL'
                            }
                        }
                    }
                )
                message_id = response['MessageResponse']['Result'][phone_number]['MessageId']
                print(f"SMS sent via Pinpoint. MessageId: {message_id}")
                return message_id
            except Exception as pinpoint_error:
                print(f"Pinpoint error, falling back to SNS: {str(pinpoint_error)}")

        # Fallback to SNS
        response = sns_client.publish(
            PhoneNumber=phone_number,
            Message=message,
            MessageAttributes={
                'AWS.SNS.SMS.SMSType': {
                    'DataType': 'String',
                    'StringValue': 'Transactional'
                }
            }
        )
        print(f"SMS sent via SNS. MessageId: {response['MessageId']}")
        return response['MessageId']
    except Exception as e:
        print(f"Error sending SMS: {str(e)}")
        return None

def lambda_handler(event, context):
    """
    Main Lambda handler for SMS integration
    Handles both incoming SMS (from SNS/Pinpoint/EUM) and outbound SMS requests
    """
    print(f"Received event: {json.dumps(event)}")

    # Get configuration from environment variables
    pinpoint_app_id = os.environ.get('PINPOINT_APP_ID', None)
    eum_pool_id = os.environ.get('EUM_POOL_ID', None)

    try:
        # Get Salesforce credentials
        credentials = get_salesforce_credentials()
        access_token, instance_url = get_salesforce_access_token(credentials)
        
        # Determine if this is an incoming SMS or outbound request
        if 'Records' in event and len(event['Records']) > 0:
            # Incoming SMS from SNS
            record = event['Records'][0]
            
            if 'Sns' in record:
                # Parse SNS message
                sns_message = json.loads(record['Sns']['Message']) if isinstance(record['Sns']['Message'], str) else record['Sns']['Message']
                
                from_number = sns_message.get('originationNumber', 'Unknown')
                message_body = sns_message.get('messageBody', '')
                
                print(f"Incoming SMS from {from_number}: {message_body}")
                
                # Look up contact
                contact_info = lookup_contact_by_phone(access_token, instance_url, from_number)
                
                # Create case
                case_id = create_case(access_token, instance_url, from_number, message_body, contact_info)
                
                # Prepare response message
                if contact_info.get('found'):
                    response_message = f"Hi {contact_info['name']}! We received your message and created case {case_id}. Our team will respond shortly."
                else:
                    response_message = f"Thank you for contacting us! We created case {case_id} and will respond shortly."
                
                # Send response SMS
                send_sms(from_number, response_message, pinpoint_app_id, eum_pool_id)

                return {
                    'statusCode': 200,
                    'body': json.dumps({
                        'message': 'SMS processed successfully',
                        'case_id': case_id,
                        'customer_found': contact_info.get('found', False)
                    })
                }

        # Manual SMS send request (for testing or outbound)
        elif 'phone_number' in event and 'message' in event:
            phone_number = event['phone_number']
            message = event['message']

            message_id = send_sms(phone_number, message, pinpoint_app_id, eum_pool_id)
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'SMS sent successfully',
                    'message_id': message_id
                })
            }
        
        else:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Invalid event format'})
            }
            
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

