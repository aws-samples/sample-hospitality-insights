"""Transform Insight Lambda
Fetches a full insight from the source Insights table, sends text fields
to Bedrock to replace company references, then writes to the destination table.
Brand names and keyword replacements are loaded from the Brand Configuration
table so the pipeline works for any company."""
import json
import boto3
import os
import re
import time
from decimal import Decimal

bedrock_runtime = boto3.client('bedrock-runtime', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
dynamodb = boto3.resource('dynamodb')


class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super().default(o)


# Brand config cache (read from DynamoDB at runtime)
_brand_config_cache = None
_brand_config_timestamp = 0
_BRAND_CONFIG_TTL = 300  # 5 minutes


def _load_brand_config() -> dict:
    """Load brand configuration from DynamoDB with caching."""
    global _brand_config_cache, _brand_config_timestamp
    now = time.time()
    if _brand_config_cache and (now - _brand_config_timestamp) < _BRAND_CONFIG_TTL:
        return _brand_config_cache

    table_name = os.environ.get('BRAND_CONFIG_TABLE')
    if not table_name:
        print('BRAND_CONFIG_TABLE not set, falling back to env var defaults')
        _brand_config_cache = {
            'companyName': os.environ.get('SOURCE_COMPANY', 'AnyCompany'),
            'aliases': json.loads(os.environ.get('SUB_BRANDS_JSON', '[]')),
            'brandName': os.environ.get('TARGET_BRAND_NAME', 'AnyHotel'),
        }
        _brand_config_timestamp = now
        return _brand_config_cache

    try:
        table = dynamodb.Table(table_name)
        resp = table.get_item(Key={'configId': 'default'})
        if 'Item' in resp:
            _brand_config_cache = resp['Item']
        else:
            _brand_config_cache = {'companyName': '', 'aliases': [], 'brandName': ''}
        _brand_config_timestamp = now
        print(f"Loaded brand config: companyName={_brand_config_cache.get('companyName')}, "
              f"brandName={_brand_config_cache.get('brandName')}, "
              f"aliases={len(_brand_config_cache.get('aliases', []))} entries")
        return _brand_config_cache
    except Exception as e:
        print(f'Error loading brand config: {e}')
        _brand_config_cache = {'companyName': '', 'aliases': [], 'brandName': ''}
        _brand_config_timestamp = now
        return _brand_config_cache


# Keyword replacements still come from env var (not part of brand config schema)
_KEYWORD_REPLACEMENTS = json.loads(os.environ.get('KEYWORD_REPLACEMENTS_JSON', '{}'))


def _build_scrub_replacements(source_company: str, target_company: str) -> list:
    """Build ordered regex replacement list from configured brands."""
    brand_config = _load_brand_config()
    sub_brands = brand_config.get('aliases', [])
    target_brand_name = brand_config.get('brandName', '') or target_company

    replacements = []
    for brand in sub_brands:
        replacements.append((re.compile(re.escape(brand) + r' by ' + re.escape(source_company), re.IGNORECASE), target_brand_name))
        replacements.append((re.compile(re.escape(brand), re.IGNORECASE), target_brand_name))
    replacements.append((re.compile(re.escape(target_brand_name) + r' by ' + re.escape(source_company), re.IGNORECASE), target_brand_name))
    replacements.append((re.compile(re.escape(target_company) + r' by ' + re.escape(source_company), re.IGNORECASE), target_company))
    for src, dest in _KEYWORD_REPLACEMENTS.items():
        replacements.append((re.compile(r'\b' + re.escape(src) + r'\b', re.IGNORECASE), dest))
    replacements.append((re.compile(re.escape(source_company) + r"(?:'s|s\b)?", re.IGNORECASE), target_company))
    return replacements


def post_process_replace(text: str, source_company: str, target_company: str) -> str:
    """Final regex pass to catch anything Bedrock missed."""
    if not text:
        return text
    compiled = _build_scrub_replacements(source_company, target_company)
    for pattern, replacement in compiled:
        text = pattern.sub(replacement, text)
    return text


def replace_company_via_bedrock(fields: dict, source_company: str, target_company: str) -> dict:
    """
    Send all text fields to Bedrock in a single call.
    fields: {field_name: text_value}
    Returns: {field_name: transformed_text}
    """
    if not fields:
        return fields

    # Build a JSON payload so Bedrock returns structured output
    fields_json = json.dumps(fields, ensure_ascii=False)

    # Build sub-brands list for the prompt from brand config
    brand_config = _load_brand_config()
    sub_brands = brand_config.get('aliases', [])
    target_brand_name = brand_config.get('brandName', '') or target_company

    sub_brands_str = ', '.join(sub_brands) if sub_brands else '(none configured)'
    keyword_lines = '\n'.join(f'- {src} → {dest}' for src, dest in _KEYWORD_REPLACEMENTS.items())
    if not keyword_lines:
        keyword_lines = '(none configured)'

    prompt = (
        f"You are a text replacement tool. In the JSON object below, replace ONLY these terms in every string value:\n"
        f"- \"{source_company}\" → \"{target_company}\"\n"
        f"- {sub_brands_str} → \"{target_brand_name}\"\n\n"
        f"Keep all keys and everything else EXACTLY as is. Return ONLY valid JSON with the same structure.\n\n"
        f"{fields_json}"
    )

    request_body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 8192,
        "messages": [{"role": "user", "content": prompt}],
    }

    response = bedrock_runtime.invoke_model(
        modelId=os.environ.get('BEDROCK_MODEL_ID', 'us.anthropic.claude-sonnet-4-6'),
        body=json.dumps(request_body),
    )
    response_body = json.loads(response['body'].read())
    result_text = response_body['content'][0]['text'].strip()

    # If Bedrock returned an explanation instead of JSON, fall back to regex on originals
    _NON_RESPONSE_PREFIXES = (
        "i don't see", "there are no", "there is no",
        "please provide", "i need the text", "i don't have",
        "no text was", "it looks like", "i need you to",
        "could you please", "can you please", "i'd be happy",
        "i notice that", "it seems like",
    )
    if result_text.lower().startswith(_NON_RESPONSE_PREFIXES):
        print(f"Bedrock returned non-response, applying regex fallback. Response: {result_text[:200]}")
        return {k: post_process_replace(v, source_company, target_company) if isinstance(v, str) else v
                for k, v in fields.items()}

    # Strip markdown code fences if present
    if result_text.startswith("```"):
        result_text = result_text.split("```")[1]
        if result_text.startswith("json"):
            result_text = result_text[4:]
        result_text = result_text.strip()

    try:
        result = json.loads(result_text)
        # Safety net: catch anything Bedrock missed in each string value
        return {k: post_process_replace(v, source_company, target_company) if isinstance(v, str) else v
                for k, v in result.items()}
    except json.JSONDecodeError:
        # If parsing fails, apply regex scrub directly to originals
        print(f"Bedrock returned non-JSON, applying regex fallback. Response: {result_text[:200]}")
        return {k: post_process_replace(v, source_company, target_company) if isinstance(v, str) else v
                for k, v in fields.items()}


def lambda_handler(event, context):
    source_table = dynamodb.Table(os.environ['SOURCE_INSIGHTS_TABLE'])
    dest_table = dynamodb.Table(os.environ['DEST_INSIGHTS_TABLE'])
    brand_config = _load_brand_config()
    source_company = brand_config.get('companyName', '') or 'AnyCompany'
    target_company = os.environ.get('TARGET_COMPANY', 'AnyCompany')

    # Log event for debugging
    print(f"Received event: {json.dumps(event, cls=DecimalEncoder)}")

    post_id = event.get('postId')
    if not post_id:
        print(f"Missing required field postId in event: {event}")
        return {'statusCode': 400, 'error': 'Missing postId'}

    # Check if item already exists in destination table
    dest_check = dest_table.get_item(Key={'postId': post_id})
    if 'Item' in dest_check:
        return {
            'statusCode': 200,
            'postId': post_id,
            'transformed': False,
            'skipped': 'Already exists in destination table',
        }

    # Fetch full item from source
    response = source_table.get_item(Key={'postId': post_id})
    if 'Item' not in response:
        return {'statusCode': 404, 'error': 'Item not found'}

    item = response['Item']

    # Collect all text fields into one batch for a single Bedrock call
    batch: dict = {}

    # Scalar text fields
    for field in ['content', 'author', 'url', 'topic']:
        if field in item and item[field]:
            batch[field] = str(item[field])

    # Array fields — flatten with indexed keys
    for arr_field in ['insights', 'recommendations']:
        if arr_field in item and isinstance(item[arr_field], list):
            for i, val in enumerate(item[arr_field]):
                if val:
                    batch[f'{arr_field}_{i}'] = str(val)

    if batch:
        transformed = replace_company_via_bedrock(batch, source_company, target_company)

        # Write scalar fields back
        for field in ['content', 'author', 'url', 'topic']:
            if field in transformed:
                item[field] = transformed[field]

        # Rebuild arrays
        for arr_field in ['insights', 'recommendations']:
            if arr_field in item and isinstance(item[arr_field], list):
                item[arr_field] = [
                    transformed.get(f'{arr_field}_{i}', item[arr_field][i])
                    for i in range(len(item[arr_field]))
                ]

    # Write to destination table
    dest_table.put_item(Item=item)

    return {
        'statusCode': 200,
        'postId': post_id,
        'transformed': True,
    }
