"""
Issue Classifier Lambda (Single Post)
1. Checks for sexual content via Amazon Comprehend (filters it out)
2. Classifies issue type via Amazon Bedrock: outage | other | none
"""
import json
import re
import boto3
import os

comprehend = boto3.client('comprehend', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
bedrock_runtime = boto3.client('bedrock-runtime', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """
    Classify issue type for a single post
    
    Input: { platformSourceId, timestampPostId, sentiment }
    Output: { platformSourceId, timestampPostId, sentiment, issueClassification }
    """
    try:
        platform_source_id = event['platformSourceId']
        timestamp_post_id = event['timestampPostId']
        sentiment = event.get('sentiment', {})
        
        # Get post from DynamoDB
        raw_posts_table = dynamodb.Table(os.environ['RAW_POSTS_TABLE'])
        response = raw_posts_table.get_item(
            Key={
                'platformSourceId': platform_source_id,
                'timestampPostId': timestamp_post_id
            }
        )
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'error': 'Post not found'
            }
        
        post = response['Item']
        content = post.get('content', '')
        
        # Step 1: Check for sexual content using Comprehend
        try:
            truncated = content.encode('utf-8')[:990].decode('utf-8', errors='ignore')
            toxicity_response = comprehend.detect_toxic_content(
                TextSegments=[{'Text': truncated}],
                LanguageCode='en'
            )
            if toxicity_response.get('ResultList'):
                labels = toxicity_response['ResultList'][0].get('Labels', [])
                for label in labels:
                    if label.get('Name') == 'SEXUAL' and label.get('Score', 0.0) > 0.5:
                        print(f"Sexual content detected (score: {label['Score']:.2f}), skipping classification")
                        return {
                            'statusCode': 200,
                            'platformSourceId': platform_source_id,
                            'timestampPostId': timestamp_post_id,
                            'sentiment': sentiment,
                            'issueClassification': {
                                'type': 'none',
                                'score': 0.0,
                                'contentQuality': 'EXPLICIT'
                            }
                        }
        except Exception as e:
            print(f"Comprehend toxicity check failed, continuing: {str(e)}")
        
        # Step 2: Classify issue type using Bedrock
        prompt = f"""Analyze this social media post or hotel/brand review and classify the primary issue type.

Categories:
- outage: Technical failures — website/app down, booking system errors, loyalty program access issues, payment processing failures
- billing: Pricing complaints, unexpected charges, refund issues, rate disputes, overcharging
- staff: Poor customer service, rude or unhelpful employees, attitude problems, slow response
- cleanliness: Dirty rooms, hygiene issues, unclean facilities, pest complaints
- noise: Loud guests, thin walls, construction noise, disruptive environment
- amenities: Broken or missing facilities — pool, gym, wifi, TV, elevator, parking
- food: Restaurant quality, room service issues, dietary needs unmet, food safety
- value: Overpriced for quality received, unmet expectations, not worth the cost
- other: Any negative experience that doesn't fit the above categories
- none: Genuinely positive reviews, neutral observations, or posts with no complaint

Important rules:
- Pick the single most prominent issue type
- If the post expresses ANY dissatisfaction, use a specific category or "other" — never "none" for complaints
- Only use "none" for clearly positive or neutral content with no complaint

Post Content: {content[:1000]}

Respond in JSON format:
{{
  "issueType": "outage|billing|staff|cleanliness|noise|amenities|food|value|other|none",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}"""

        model_id = os.environ.get('BEDROCK_MODEL_ID', 'us.anthropic.claude-sonnet-4-6')
        print(f"Invoking Bedrock with modelId: {model_id}")
        
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 150,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        }
        
        bedrock_response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=json.dumps(request_body)
        )
        
        response_body = json.loads(bedrock_response['body'].read())
        bedrock_content = response_body['content'][0]['text']
        
        # Parse response
        VALID_TYPES = {'outage', 'billing', 'staff', 'cleanliness', 'noise', 'amenities', 'food', 'value', 'other', 'none'}
        try:
            cleaned = bedrock_content.strip()
            # Strip markdown code fences if present
            match = re.search(r'```(?:json)?\s*([\s\S]*?)```', cleaned)
            if match:
                cleaned = match.group(1).strip()
            result = json.loads(cleaned)
            issue_type = result.get('issueType', 'none')
            if issue_type not in VALID_TYPES:
                issue_type = 'other'
            issue_confidence = float(result.get('confidence', 0.0))
            print(f"Classified as: {issue_type} (confidence: {issue_confidence})")
            issue_classification = {
                'type': issue_type,
                'score': issue_confidence
            }
        except json.JSONDecodeError:
            print(f"JSON parse failed, raw response: {bedrock_content[:200]}")
            issue_classification = {
                'type': 'none',
                'score': 0.0
            }
        
        return {
            'statusCode': 200,
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'sentiment': sentiment,
            'issueClassification': issue_classification
        }
        
    except Exception as e:
        print(f"Error classifying issue: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e),
            'platformSourceId': event.get('platformSourceId'),
            'timestampPostId': event.get('timestampPostId')
        }
