"""
Keyword/Hashtag Matching Lambda Function
Matches keywords, hashtags, and brand names from configuration
"""
import json
import boto3
import os
import re
from typing import Dict, Any, List, Set

dynamodb = boto3.resource('dynamodb')

# Cache for keywords and brand config
_keywords_cache = None
_brand_cache = None
_cache_timestamp = 0
CACHE_TTL = 300  # 5 minutes

def load_keywords() -> Dict[str, List[str]]:
    """
    Load keywords and hashtags from DynamoDB
    
    Returns:
        Dictionary with 'keywords' and 'hashtags' lists
    """
    global _keywords_cache, _cache_timestamp
    
    import time
    current_time = time.time()
    
    # Return cached data if still valid
    if _keywords_cache and (current_time - _cache_timestamp) < CACHE_TTL:
        return _keywords_cache
    
    try:
        keywords_table_name = os.environ.get('KEYWORDS_TABLE')
        if not keywords_table_name:
            return {'keywords': [], 'hashtags': []}
        
        table = dynamodb.Table(keywords_table_name)
        response = table.scan(
            FilterExpression='enabled = :enabled',
            ExpressionAttributeValues={':enabled': True}
        )
        
        keywords = []
        hashtags = []
        
        for item in response.get('Items', []):
            keyword_type = item.get('type', 'keyword')
            value = item.get('value', '')
            
            if keyword_type == 'keyword':
                keywords.append(value.lower())
            elif keyword_type == 'hashtag':
                # Ensure hashtag has # prefix
                if not value.startswith('#'):
                    value = f'#{value}'
                hashtags.append(value.lower())
        
        _keywords_cache = {
            'keywords': keywords,
            'hashtags': hashtags
        }
        _cache_timestamp = current_time
        
        return _keywords_cache
        
    except Exception as e:
        print(f"Error loading keywords: {str(e)}")
        return {'keywords': [], 'hashtags': []}


def load_brand_config() -> Dict[str, Any]:
    """
    Load brand configuration from DynamoDB
    
    Returns:
        Dictionary with brandName, companyName, and aliases
    """
    global _brand_cache, _cache_timestamp
    
    import time
    current_time = time.time()
    
    # Return cached data if still valid
    if _brand_cache and (current_time - _cache_timestamp) < CACHE_TTL:
        return _brand_cache
    
    try:
        brand_table_name = os.environ.get('BRAND_CONFIG_TABLE')
        if not brand_table_name:
            return {'brandName': '', 'companyName': '', 'aliases': []}
        
        table = dynamodb.Table(brand_table_name)
        response = table.get_item(Key={'configId': 'default'})
        
        if 'Item' in response:
            _brand_cache = {
                'brandName': response['Item'].get('brandName', ''),
                'companyName': response['Item'].get('companyName', ''),
                'aliases': response['Item'].get('aliases', [])
            }
        else:
            _brand_cache = {'brandName': '', 'companyName': '', 'aliases': []}
        
        _cache_timestamp = current_time
        return _brand_cache
        
    except Exception as e:
        print(f"Error loading brand config: {str(e)}")
        return {'brandName': '', 'companyName': '', 'aliases': []}


def match_keywords_and_hashtags(text: str) -> Dict[str, List[str]]:
    """
    Match keywords, hashtags, and brand names in text
    
    Args:
        text: Post content to analyze
        
    Returns:
        Dictionary with matched keywords, hashtags, and brand names
    """
    text_lower = text.lower()
    
    # Load configuration
    keywords_config = load_keywords()
    brand_config = load_brand_config()
    
    # Match keywords
    keyword_matches = set()
    for keyword in keywords_config.get('keywords', []):
        # Use word boundaries for better matching
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text_lower):
            keyword_matches.add(keyword)
    
    # Match hashtags
    hashtag_matches = set()
    for hashtag in keywords_config.get('hashtags', []):
        if hashtag.lower() in text_lower:
            hashtag_matches.add(hashtag)
    
    # Match brand names and aliases
    brand_matches = set()
    
    # Check brand name
    brand_name = brand_config.get('brandName', '')
    if brand_name:
        pattern = r'\b' + re.escape(brand_name.lower()) + r'\b'
        if re.search(pattern, text_lower):
            brand_matches.add(brand_name)
    
    # Check company name
    company_name = brand_config.get('companyName', '')
    if company_name and company_name != brand_name:
        pattern = r'\b' + re.escape(company_name.lower()) + r'\b'
        if re.search(pattern, text_lower):
            brand_matches.add(company_name)
    
    # Check aliases
    for alias in brand_config.get('aliases', []):
        if alias:
            pattern = r'\b' + re.escape(alias.lower()) + r'\b'
            if re.search(pattern, text_lower):
                brand_matches.add(alias)
    
    return {
        'keywordMatches': list(keyword_matches),
        'hashtagMatches': list(hashtag_matches),
        'brandMatches': list(brand_matches)
    }


def update_match_counts(keyword_matches: List[str], hashtag_matches: List[str]):
    """
    Update match counts in DynamoDB
    
    Args:
        keyword_matches: List of matched keywords
        hashtag_matches: List of matched hashtags
    """
    try:
        keywords_table_name = os.environ.get('KEYWORDS_TABLE')
        if not keywords_table_name:
            return
        
        table = dynamodb.Table(keywords_table_name)
        
        # Update counts for matched keywords
        for keyword in keyword_matches:
            try:
                table.update_item(
                    Key={'keywordId': keyword},
                    UpdateExpression='ADD matchCount :inc',
                    ExpressionAttributeValues={':inc': 1}
                )
            except Exception as e:
                print(f"Error updating count for keyword {keyword}: {str(e)}")
        
        # Update counts for matched hashtags
        for hashtag in hashtag_matches:
            try:
                table.update_item(
                    Key={'keywordId': hashtag},
                    UpdateExpression='ADD matchCount :inc',
                    ExpressionAttributeValues={':inc': 1}
                )
            except Exception as e:
                print(f"Error updating count for hashtag {hashtag}: {str(e)}")
                
    except Exception as e:
        print(f"Error updating match counts: {str(e)}")


def lambda_handler(event, context):
    """
    Lambda handler for keyword/hashtag matching
    """
    print(f"Received event: {json.dumps(event)}")
    
    results = []
    
    for item in event.get('items', []):
        try:
            text = item.get('content', '')
            
            matches = match_keywords_and_hashtags(text)
            
            # Update match counts
            update_match_counts(
                matches['keywordMatches'],
                matches['hashtagMatches']
            )
            
            results.append({
                'postId': item.get('postId'),
                'matches': matches
            })
            
        except Exception as e:
            print(f"Error processing item: {str(e)}")
            continue
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'processed': len(results),
            'results': results
        })
    }
