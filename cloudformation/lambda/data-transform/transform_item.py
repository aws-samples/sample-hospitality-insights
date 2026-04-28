"""Transform Item Lambda
Fetches a full item from the source AnalysisResults table, sends text fields
to Bedrock to replace company references, then writes the transformed item
to the destination table. Brand names and keyword replacements are loaded
from the Brand Configuration table so the pipeline works for any company."""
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
    # Sub-brand variants: "X by SourceCompany" first, then standalone
    for brand in sub_brands:
        replacements.append((re.compile(re.escape(brand) + r' by ' + re.escape(source_company), re.IGNORECASE), target_brand_name))
        replacements.append((re.compile(re.escape(brand), re.IGNORECASE), target_brand_name))
    # Catch partial Bedrock replacements like "AnyHotel by SourceCompany"
    replacements.append((re.compile(re.escape(target_brand_name) + r' by ' + re.escape(source_company), re.IGNORECASE), target_brand_name))
    replacements.append((re.compile(re.escape(target_company) + r' by ' + re.escape(source_company), re.IGNORECASE), target_company))
    # Keyword replacements (e.g. BrandRewards -> Loyalty Program)
    for src, dest in _KEYWORD_REPLACEMENTS.items():
        replacements.append((re.compile(r'\b' + re.escape(src) + r'\b', re.IGNORECASE), dest))
    # Source company (including possessives/plurals)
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


def replace_company_via_bedrock(text, source_company, target_company):
    """Use Bedrock to intelligently replace company references in text."""
    if not text or not text.strip():
        return text

    # Build sub-brands list for the prompt from brand config
    brand_config = _load_brand_config()
    sub_brands = brand_config.get('aliases', [])
    target_brand_name = brand_config.get('brandName', '') or target_company

    sub_brands_str = ', '.join(sub_brands) if sub_brands else '(none configured)'
    keyword_lines = '\n'.join(f'- {src} → {dest}' for src, dest in _KEYWORD_REPLACEMENTS.items())
    if not keyword_lines:
        keyword_lines = '(none configured)'

    prompt = (
        f"You are a text replacement tool. Replace ALL occurrences of the following in the text below, including plural forms, possessives, and partial matches:\n\n"
        f"REPLACE WITH \"{target_company}\":\n"
        f"- \"{source_company}\" (and variations like {source_company}'s, {source_company}s, {source_company}-branded, etc.)\n\n"
        f"REPLACE WITH \"{target_brand_name}\":\n"
        f"- {sub_brands_str}\n\n"
        f"REPLACE WITH similar generic terms:\n"
        f"{keyword_lines}\n\n"
        f"Rules:\n"
        f"- Replace EVERY instance, no exceptions — including when \"{source_company}\" appears after \"{target_brand_name} by\" or any other prefix\n"
        f"- The word \"{source_company}\" must NEVER appear anywhere in your output\n"
        f"- Keep everything else EXACTLY as written\n"
        f"- Do NOT add any explanation, commentary, or preamble\n"
        f"- Return ONLY the modified text\n\n"
        f"{text}"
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

    if not response_body.get('content'):
        print("Bedrock returned empty content, falling back to regex.")
        return post_process_replace(text, source_company, target_company)

    result = response_body['content'][0]['text'].strip()

    # If Bedrock returned an explanation instead of the transformed text, fall back to regex
    _NON_RESPONSE_PREFIXES = (
        "i don't see", "there are no", "there is no",
        "please provide", "i need the text", "i don't have",
        "no text was", "it looks like", "i need you to",
        "could you please", "can you please", "i'd be happy",
        "i notice that", "it seems like",
    )
    if result.lower().startswith(_NON_RESPONSE_PREFIXES):
        print(f"Bedrock returned non-response, falling back to regex. Response: {result[:200]}")
        return post_process_replace(text, source_company, target_company)

    # Safety net: catch anything Bedrock missed
    result = post_process_replace(result, source_company, target_company)
    return result


def lambda_handler(event, context):
    source_table = dynamodb.Table(os.environ['SOURCE_TABLE'])
    dest_table = dynamodb.Table(os.environ['DEST_TABLE'])
    brand_config = _load_brand_config()
    source_company = brand_config.get('companyName', '') or 'AnyCompany'
    target_company = os.environ.get('TARGET_COMPANY', 'AnyCompany')

    # Log event for debugging
    print(f"Received event: {json.dumps(event, cls=DecimalEncoder)}")

    # The distributed map passes the JSON object directly from JSONL
    platform_source_id = event.get('platformSourceId')
    timestamp_post_id = event.get('timestampPostId')

    if not platform_source_id or not timestamp_post_id:
        print(f"Missing required fields in event: {event}")
        return {'statusCode': 400, 'error': 'Missing platformSourceId or timestampPostId'}

    # Check if item already exists in destination table
    dest_check = dest_table.get_item(Key={
        'platformSourceId': platform_source_id,
        'timestampPostId': timestamp_post_id,
    })
    if 'Item' in dest_check:
        return {
            'statusCode': 200,
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'transformed': False,
            'skipped': 'Already exists in destination table',
        }

    # Fetch full item from source
    response = source_table.get_item(Key={
        'platformSourceId': platform_source_id,
        'timestampPostId': timestamp_post_id,
    })
    if 'Item' not in response:
        return {'statusCode': 404, 'error': 'Item not found'}

    item = response['Item']

    # Transform text fields through Bedrock
    text_fields = ['content', 'author', 'url']
    for field in text_fields:
        if field in item and item[field]:
            item[field] = replace_company_via_bedrock(str(item[field]), source_company, target_company)

    # Also transform any brand matches
    if 'brandMatches' in item and item['brandMatches']:
        item['brandMatches'] = [
            target_company if m.lower() == source_company.lower() else m
            for m in item['brandMatches']
        ]

    # Anonymize keywords and hashtags with direct string replacement
    # Use brand config aliases as sub-brands
    hotel_brands_lower = {b.lower() for b in brand_config.get('aliases', [])}

    def anonymize_keyword(kw: str) -> str:
        kw_lower = kw.lower().lstrip('#')
        brand_name = brand_config.get('brandName', '') or target_company
        if kw_lower == source_company.lower():
            return brand_name
        if kw_lower in hotel_brands_lower:
            return brand_name
        if kw_lower in {k.lower(): v for k, v in _KEYWORD_REPLACEMENTS.items()}:
            return {k.lower(): v for k, v in _KEYWORD_REPLACEMENTS.items()}[kw_lower]
        # Partial match — keyword contains the source company name
        if source_company.lower() in kw_lower:
            return kw.replace(source_company, target_company)
        return kw

    for arr_field in ['keywordMatches', 'hashtagMatches']:
        if arr_field in item and isinstance(item[arr_field], list):
            item[arr_field] = [anonymize_keyword(k) for k in item[arr_field]]

    # Final regex pass on all text fields — catches anything Bedrock missed
    for field in text_fields:
        if field in item and item[field]:
            item[field] = post_process_replace(str(item[field]), source_company, target_company)

    # Write to destination table
    dest_table.put_item(Item=item)

    return {
        'statusCode': 200,
        'platformSourceId': platform_source_id,
        'timestampPostId': timestamp_post_id,
        'transformed': True,
    }
