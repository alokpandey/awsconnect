import json
import boto3
import os
from datetime import datetime
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')
table = dynamodb.Table(os.environ.get('DYNAMODB_TABLE', 'VoicemailMetadata'))

def lambda_handler(event, context):
    """
    Handle voicemail metadata storage and retrieval

    Event types:
    - STORE: Store voicemail metadata after recording
    - LIST: List all voicemails for an agent
    - GET: Get specific voicemail details
    - UPDATE: Mark voicemail as listened/called back
    """

    print(f"Received event: {json.dumps(event)}")

    try:
        # Check if this is an API Gateway request (has 'body' field)
        if 'body' in event and isinstance(event['body'], str):
            # Parse the body JSON string
            body = json.loads(event['body'])
            event_type = body.get('Details', {}).get('Parameters', {}).get('EventType', 'STORE')

            # Call the appropriate function
            if event_type == 'STORE':
                result = store_voicemail(body)
            elif event_type == 'LIST':
                result = list_voicemails(body)
            elif event_type == 'GET':
                result = get_voicemail(body)
            elif event_type == 'UPDATE':
                result = update_voicemail(body)
            else:
                result = {'error': f'Unknown event type: {event_type}'}

            # Return API Gateway response format
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Headers': 'Content-Type',
                    'Access-Control-Allow-Methods': 'POST, GET, OPTIONS'
                },
                'body': json.dumps(result)
            }
        else:
            # Direct Lambda invocation from AWS Connect
            event_type = event.get('Details', {}).get('Parameters', {}).get('EventType', 'STORE')

            if event_type == 'STORE':
                return store_voicemail(event)
            elif event_type == 'LIST':
                return list_voicemails(event)
            elif event_type == 'GET':
                return get_voicemail(event)
            elif event_type == 'UPDATE':
                return update_voicemail(event)
            else:
                return {
                    'statusCode': 400,
                    'body': json.dumps({'error': f'Unknown event type: {event_type}'})
                }

    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()

        # Return error in API Gateway format if applicable
        if 'body' in event:
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': str(e)})
            }
        else:
            return {
                'statusCode': 500,
                'body': json.dumps({'error': str(e)})
            }


def store_voicemail(event):
    """Store voicemail metadata in DynamoDB"""

    # Extract contact attributes
    contact_data = event.get('Details', {}).get('ContactData', {})
    attributes = contact_data.get('Attributes', {})

    # Get caller information
    customer_endpoint = contact_data.get('CustomerEndpoint', {})
    caller_phone = customer_endpoint.get('Address', 'Unknown')

    # Get contact ID (used as voicemail ID)
    contact_id = contact_data.get('ContactId', '')
    instance_arn = contact_data.get('InstanceARN', '')

    # Get recording location from attributes (set by contact flow)
    recording_location = attributes.get('RecordingLocation', '')

    # If recording location not provided, construct expected S3 path
    if not recording_location:
        # AWS Connect saves IVR recordings to S3 with this pattern:
        # s3://bucket/voicemails/ivr/YYYY/MM/DD/contact-id_timestamp_UTC.wav
        bucket_name = os.environ.get('S3_BUCKET', 'awsconnect-voicemail-recordings-628952551539')
        now = datetime.now()
        year = now.strftime('%Y')
        month = now.strftime('%m')
        day = now.strftime('%d')

        # Construct expected recording path (with /ivr/ prefix)
        recording_location = f"s3://{bucket_name}/voicemails/ivr/{year}/{month}/{day}/{contact_id}"
        print(f"Recording location not provided, using constructed path: {recording_location}")

    # Get customer info from Salesforce lookup (if available)
    customer_name = attributes.get('CustomerName', 'Unknown Customer')
    customer_email = attributes.get('CustomerEmail', 'N/A')
    account_name = attributes.get('AccountName', 'N/A')
    contact_sf_id = attributes.get('ContactId', '')

    # Create timestamp
    timestamp = int(datetime.now().timestamp())

    # Store in DynamoDB
    item = {
        'VoicemailId': contact_id,
        'Timestamp': timestamp,
        'CallerPhone': caller_phone,
        'CustomerName': customer_name,
        'CustomerEmail': customer_email,
        'AccountName': account_name,
        'SalesforceContactId': contact_sf_id,
        'RecordingLocation': recording_location,
        'InstanceARN': instance_arn,
        'Status': 'NEW',  # NEW, LISTENED, CALLED_BACK
        'ListenedAt': None,
        'CalledBackAt': None,
        'Notes': ''
    }

    table.put_item(Item=item)

    print(f"Stored voicemail: {contact_id}")

    return {
        'VoicemailStored': True,
        'VoicemailId': contact_id,
        'CallerPhone': caller_phone,
        'CustomerName': customer_name
    }


def list_voicemails(event):
    """List all voicemails, optionally filtered by status"""
    
    # Get filter parameters
    params = event.get('Details', {}).get('Parameters', {})
    status_filter = params.get('Status', 'ALL')  # ALL, NEW, LISTENED, CALLED_BACK
    
    # Scan table (for POC - in production, use GSI for better performance)
    if status_filter == 'ALL':
        response = table.scan()
    else:
        response = table.scan(
            FilterExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'Status'},
            ExpressionAttributeValues={':status': status_filter}
        )
    
    items = response.get('Items', [])
    
    # Sort by timestamp (newest first)
    items.sort(key=lambda x: x.get('Timestamp', 0), reverse=True)
    
    # Convert Decimal to int for JSON serialization
    for item in items:
        if 'Timestamp' in item:
            item['Timestamp'] = int(item['Timestamp'])
        if 'ListenedAt' in item and item['ListenedAt']:
            item['ListenedAt'] = int(item['ListenedAt'])
        if 'CalledBackAt' in item and item['CalledBackAt']:
            item['CalledBackAt'] = int(item['CalledBackAt'])
    
    print(f"Found {len(items)} voicemails")
    
    return {
        'Voicemails': items,
        'Count': len(items)
    }


def get_voicemail(event):
    """Get specific voicemail details"""
    
    params = event.get('Details', {}).get('Parameters', {})
    voicemail_id = params.get('VoicemailId', '')
    
    if not voicemail_id:
        return {
            'Error': 'VoicemailId required'
        }
    
    # Query by VoicemailId (need to get all items with this ID)
    response = table.query(
        KeyConditionExpression='VoicemailId = :vid',
        ExpressionAttributeValues={':vid': voicemail_id}
    )
    
    items = response.get('Items', [])
    
    if not items:
        return {
            'Found': False,
            'Error': 'Voicemail not found'
        }
    
    # Get the first (and should be only) item
    item = items[0]
    
    # Convert Decimal to int
    if 'Timestamp' in item:
        item['Timestamp'] = int(item['Timestamp'])
    if 'ListenedAt' in item and item['ListenedAt']:
        item['ListenedAt'] = int(item['ListenedAt'])
    if 'CalledBackAt' in item and item['CalledBackAt']:
        item['CalledBackAt'] = int(item['CalledBackAt'])
    
    # Generate presigned URL for recording
    if item.get('RecordingLocation'):
        try:
            # Parse S3 location (format: s3://bucket/key or s3://bucket/prefix)
            s3_location = item['RecordingLocation']
            if s3_location.startswith('s3://'):
                parts = s3_location[5:].split('/', 1)
                bucket = parts[0]
                prefix = parts[1] if len(parts) > 1 else ''

                # Try to find the actual recording file
                # AWS Connect appends timestamp and extension to the contact ID
                actual_key = None

                try:
                    # List objects with the prefix (contact ID)
                    response = s3.list_objects_v2(
                        Bucket=bucket,
                        Prefix=prefix,
                        MaxKeys=10
                    )

                    # Find the recording file (usually .wav)
                    for obj in response.get('Contents', []):
                        key = obj['Key']
                        if key.endswith('.wav') or key.endswith('.mp3'):
                            actual_key = key
                            print(f"Found recording file: {key}")
                            break

                    # If not found, try using the prefix as-is
                    if not actual_key:
                        actual_key = prefix
                        print(f"No recording file found with prefix, using: {prefix}")

                except Exception as list_error:
                    print(f"Error listing S3 objects: {str(list_error)}")
                    actual_key = prefix

                # Generate presigned URL (valid for 1 hour)
                presigned_url = s3.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': bucket, 'Key': actual_key},
                    ExpiresIn=3600
                )
                item['RecordingUrl'] = presigned_url
                item['ActualRecordingKey'] = actual_key
        except Exception as e:
            print(f"Error generating presigned URL: {str(e)}")
            item['RecordingUrl'] = None
    
    return {
        'Found': True,
        'Voicemail': item
    }


def update_voicemail(event):
    """Update voicemail status (mark as listened or called back)"""
    
    params = event.get('Details', {}).get('Parameters', {})
    voicemail_id = params.get('VoicemailId', '')
    action = params.get('Action', '')  # LISTENED, CALLED_BACK
    notes = params.get('Notes', '')
    
    if not voicemail_id or not action:
        return {
            'Updated': False,
            'Error': 'VoicemailId and Action required'
        }
    
    # Get the item first to get the timestamp
    response = table.query(
        KeyConditionExpression='VoicemailId = :vid',
        ExpressionAttributeValues={':vid': voicemail_id}
    )
    
    items = response.get('Items', [])
    if not items:
        return {
            'Updated': False,
            'Error': 'Voicemail not found'
        }
    
    item = items[0]
    timestamp = item['Timestamp']
    current_time = int(datetime.now().timestamp())
    
    # Update based on action
    update_expression = 'SET #status = :status'
    expression_values = {}
    expression_names = {'#status': 'Status'}
    
    if action == 'LISTENED':
        update_expression += ', ListenedAt = :listened_at'
        expression_values[':listened_at'] = current_time
        expression_values[':status'] = 'LISTENED'
    elif action == 'CALLED_BACK':
        update_expression += ', CalledBackAt = :called_back_at'
        expression_values[':called_back_at'] = current_time
        expression_values[':status'] = 'CALLED_BACK'
    
    if notes:
        update_expression += ', Notes = :notes'
        expression_values[':notes'] = notes
    
    # Update the item
    table.update_item(
        Key={
            'VoicemailId': voicemail_id,
            'Timestamp': timestamp
        },
        UpdateExpression=update_expression,
        ExpressionAttributeNames=expression_names,
        ExpressionAttributeValues=expression_values
    )
    
    print(f"Updated voicemail {voicemail_id}: {action}")
    
    return {
        'Updated': True,
        'VoicemailId': voicemail_id,
        'Action': action
    }

