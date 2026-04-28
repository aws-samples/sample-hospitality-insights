"""
Insights Aggregator Lambda Function

Aggregates processed insights count and updates run status in DynamoDB.
Individual insights are already stored by the processor.
"""

import json
import os
import boto3
import time
from typing import Dict, List, Any

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')

INSIGHTS_TABLE = os.environ['INSIGHTS_TABLE']


def lambda_handler(event, context):
    """
    Aggregate processed insights and update run status in DynamoDB.
    
    Expected input:
    {
        "insightsId": "unique-id",
        "startTime": 1234567890000,
        "endTime": 1234567890000,
        "processedInsights": [
            {"result": {"postId": "...", "status": "success"}},
            ...
        ]
    }
    """
    try:
        insights_id = event.get('insightsId')
        start_time = event.get('startTime')
        end_time = event.get('endTime')
        processed_insights = event.get('processedInsights', [])
        
        if not insights_id:
            raise ValueError('Missing required parameter: insightsId')
        
        # Count successful insights
        total_posts = len(processed_insights)
        successful_posts = sum(1 for item in processed_insights if item.get('result', {}).get('status') == 'success')
        
        print(f"Aggregating {successful_posts}/{total_posts} successful insights")
        
        # Update run metadata
        table = dynamodb.Table(INSIGHTS_TABLE)
        table.update_item(
            Key={'insightsId': insights_id},
            UpdateExpression='SET #status = :status, totalPosts = :total, generatedAt = :generated',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':status': 'completed',
                ':total': successful_posts,
                ':generated': int(time.time() * 1000)
            }
        )
        
        print(f"Updated run metadata for {insights_id}")
        
        return {
            'insightsId': insights_id,
            'totalPosts': successful_posts,
            'status': 'completed',
            'message': f'Successfully generated insights for {successful_posts} posts'
        }
        
    except Exception as e:
        print(f"Error aggregating insights: {str(e)}")
        
        # Update status to failed
        if insights_id:
            try:
                table = dynamodb.Table(INSIGHTS_TABLE)
                table.update_item(
                    Key={'insightsId': insights_id},
                    UpdateExpression='SET #status = :status',
                    ExpressionAttributeNames={'#status': 'status'},
                    ExpressionAttributeValues={':status': 'failed'}
                )
            except:
                pass
        
        raise

