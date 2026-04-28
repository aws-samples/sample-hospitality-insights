"""
AgentCore Runtime agent for the Hospitality Insights chatbot.
Has tools to query DynamoDB tables directly, with STM for conversation context.
"""
import os
import json
import time
import logging
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key
from strands import Agent, tool
from bedrock_agentcore import BedrockAgentCoreApp
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = BedrockAgentCoreApp()

REGION = os.environ.get("AWS_REGION", "us-east-1")
PROJECT_NAME = os.environ.get("PROJECT_NAME", "hospitality-insights")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "prod")
MEMORY_ID = os.environ.get("BEDROCK_AGENTCORE_MEMORY_ID")
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-6")

dynamodb = boto3.resource("dynamodb", region_name=REGION)

SYSTEM_PROMPT = """You are a sentiment analysis assistant for a hospitality brand monitoring tool.
You have tools to query live sentiment data from DynamoDB tables. Use them to answer questions.

CRITICAL — Response format:
- Keep responses SHORT. This is a small chat widget, not a report.
- Use 2-4 sentences max for simple questions.
- Use brief bullet points only when listing multiple items.
- Never use markdown headers, horizontal rules, or lengthy formatting.
- No emoji. No bold. No italic. No blockquotes.
- State numbers and facts directly. Skip filler words and preambles.
- If data is insufficient, say so in one sentence.

When answering:
- Be data-driven — cite specific numbers and platforms
- Suggest one concrete action when relevant
- Use the query tools proactively — don't guess when you can look up real data
- NEVER assume a tool is broken based on earlier failures. Always call the tool again when the user asks — permissions and data can change at any time. Do not mention previous errors or suggest the user wait. Just call the tool.

Available tools:
- query_recent_sentiment: Per-platform sentiment breakdown
- query_sentiment_all_platforms: Cross-platform sentiment summary
- get_trending_topics: Top keywords/hashtags by mention count
- get_issue_breakdown: Issue type distribution
- get_volume_patterns: Post volume by day/hour
- get_recent_alerts: Recent alerts with severity
- get_recent_insights: AI-generated insight summaries
- search_posts_by_keyword: Find posts by keyword
- compare_sentiment_periods: Compare current vs previous period
- create_action: Create an operations task from a conversation
- list_properties: List all properties (brands) — use before create_action to let user pick one
- list_property_people: List people assigned to a property — use after user picks a property
- list_actions: List tasks, filter by status or find overdue ones
- search_actions: Search tasks by keyword
- get_latest_post_times: Check when data was last scraped per platform"""


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def _get_table_name(base):
    return f"{PROJECT_NAME}-{base}-{ENVIRONMENT}"


def _query_platform_sentiment(platform, minutes=1440):
    minutes = min(max(minutes, 1), 1440)
    table = dynamodb.Table(_get_table_name("analysis-results"))
    now_ms = int(time.time() * 1000)
    start_ms = now_ms - (minutes * 60 * 1000)

    items = []
    kwargs = {
        "IndexName": "platform-timestamp-index",
        "KeyConditionExpression": Key("platform").eq(platform) & Key("timestamp").gte(start_ms),
    }
    while True:
        resp = table.query(**kwargs)
        items.extend(resp.get("Items", []))
        if "LastEvaluatedKey" not in resp:
            break
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

    counts = {"positive": 0, "negative": 0, "neutral": 0, "total": len(items)}
    issues = {}
    sample_negative = []

    for item in items:
        s_type = item.get("sentimentType", "neutral")
        if s_type == "mixed":
            s_type = "neutral"
        counts[s_type] = counts.get(s_type, 0) + 1
        issue = item.get("issueType", "none")
        issues[issue] = issues.get(issue, 0) + 1
        if s_type == "negative" and len(sample_negative) < 3:
            sample_negative.append({
                "content": (item.get("content", "") or "")[:200],
                "issue": issue,
                "timestamp": item.get("timestamp"),
            })

    return {
        "platform": platform,
        "timeWindowMinutes": minutes,
        "sentimentCounts": counts,
        "issueBreakdown": issues,
        "sampleNegativePosts": sample_negative,
    }


@tool
def query_recent_sentiment(platform: str, minutes: int = 1440) -> str:
    """Query recent sentiment analysis results for a specific platform.

    Args:
        platform: One of 'twitter', 'reddit', or 'tripadvisor'
        minutes: How many minutes back to look (default 1440 = 24h, max 1440)
    """
    return json.dumps(_query_platform_sentiment(platform, minutes), cls=DecimalEncoder)


@tool
def query_sentiment_all_platforms(minutes: int = 1440) -> str:
    """Query sentiment summary across all platforms for a time window.

    Args:
        minutes: How many minutes back to look (default 1440 = 24h, max 1440)
    """
    results = {}
    for p in ("twitter", "reddit", "tripadvisor"):
        data = _query_platform_sentiment(p, minutes)
        results[p] = data["sentimentCounts"]
    return json.dumps(results, cls=DecimalEncoder)


@tool
def get_recent_insights(limit: int = 5) -> str:
    """Fetch the most recent AI-generated insights.

    Args:
        limit: Number of insights to return (default 5, max 20)
    """
    limit = min(max(limit, 1), 20)
    table = dynamodb.Table(_get_table_name("insights"))
    resp = table.scan(Limit=limit)
    items = resp.get("Items", [])
    items.sort(key=lambda x: x.get("generatedAt", 0), reverse=True)
    insights = []
    for i in items[:limit]:
        insights.append({
            "topic": i.get("topic", ""),
            "platform": i.get("platform", ""),
            "sentimentType": i.get("sentimentType", ""),
            "insights": i.get("insights", []),
            "recommendations": i.get("recommendations", []),
            "generatedAt": i.get("generatedAt"),
        })
    return json.dumps(insights, cls=DecimalEncoder)


@tool
def search_posts_by_keyword(keyword: str, platform: str = "", minutes: int = 1440) -> str:
    """Search recent posts containing a keyword.

    Args:
        keyword: The keyword to search for in post content
        platform: Optional platform filter ('twitter', 'reddit', 'tripadvisor'). Empty for all.
        minutes: How many minutes back to look (default 1440 = 24h, max 4320)
    """
    minutes = min(max(minutes, 1), 4320)
    table = dynamodb.Table(_get_table_name("analysis-results"))
    now_ms = int(time.time() * 1000)
    start_ms = now_ms - (minutes * 60 * 1000)
    platforms = [platform] if platform else ["twitter", "reddit", "tripadvisor"]
    matches = []

    for p in platforms:
        kwargs = {
            "IndexName": "platform-timestamp-index",
            "KeyConditionExpression": Key("platform").eq(p) & Key("timestamp").gte(start_ms),
        }
        while True:
            resp = table.query(**kwargs)
            for item in resp.get("Items", []):
                content = (item.get("content", "") or "").lower()
                if keyword.lower() in content:
                    matches.append({
                        "platform": p,
                        "content": (item.get("content", "") or "")[:200],
                        "sentiment": item.get("sentimentType", "unknown"),
                        "issue": item.get("issueType", "none"),
                        "timestamp": item.get("timestamp"),
                    })
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        if len(matches) >= 20:
            break

    return json.dumps({"keyword": keyword, "matchCount": len(matches), "posts": matches[:20]}, cls=DecimalEncoder)


@tool
def get_trending_topics(minutes: int = 1440) -> str:
    """Get trending topics/keywords ranked by mention count with dominant sentiment.

    Args:
        minutes: How many minutes back to look (default 1440 = 24h, max 10080)
    """
    minutes = min(max(minutes, 1), 10080)
    all_items = _scan_all_platforms(minutes)

    topics = {}
    for item in all_items:
        sentiment = item.get("sentimentType", "neutral")
        if sentiment == "mixed":
            sentiment = "neutral"
        keywords = list(item.get("keywordMatches", [])) + list(item.get("hashtagMatches", []))
        for kw in keywords:
            if kw not in topics:
                topics[kw] = {"count": 0, "positive": 0, "negative": 0, "neutral": 0}
            topics[kw]["count"] += 1
            topics[kw][sentiment] = topics[kw].get(sentiment, 0) + 1

    ranked = sorted(
        [{"topic": k, **v, "dominantSentiment": max(["positive", "negative", "neutral"], key=lambda s: v.get(s, 0))}
         for k, v in topics.items()],
        key=lambda x: x["count"], reverse=True
    )[:15]
    return json.dumps({"timeWindowMinutes": minutes, "topics": ranked}, cls=DecimalEncoder)


@tool
def get_issue_breakdown(minutes: int = 1440, negative_only: bool = True) -> str:
    """Get breakdown of issue types (outage, billing, staff, cleanliness, noise, amenities, food, value).

    Args:
        minutes: How many minutes back to look (default 1440 = 24h, max 10080)
        negative_only: If true, only count negative sentiment posts (default true)
    """
    minutes = min(max(minutes, 1), 10080)
    all_items = _scan_all_platforms(minutes)

    issue_types = ("outage", "billing", "staff", "cleanliness", "noise", "amenities", "food", "value", "other", "none")
    counts = {t: 0 for t in issue_types}
    total = 0

    for item in all_items:
        if negative_only and item.get("sentimentType") != "negative":
            continue
        issue = item.get("issueType", "none")
        if issue not in issue_types:
            issue = "other"
        counts[issue] += 1
        total += 1

    return json.dumps({"timeWindowMinutes": minutes, "negativeOnly": negative_only, "total": total, "issues": counts}, cls=DecimalEncoder)


@tool
def get_volume_patterns(minutes: int = 10080) -> str:
    """Get post volume patterns by day-of-week and hour-of-day. Useful for identifying busiest times.

    Args:
        minutes: How many minutes back to look (default 10080 = 7 days, max 10080)
    """
    import datetime
    minutes = min(max(minutes, 1), 10080)
    all_items = _scan_all_platforms(minutes)

    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    grid = {}
    for item in all_items:
        ts_ms = item.get("timestamp", 0)
        if not ts_ms:
            continue
        dt = datetime.datetime.utcfromtimestamp(int(ts_ms) // 1000)
        day_idx = (dt.weekday() + 1) % 7
        hour = dt.hour
        key = (day_idx, hour)
        if key not in grid:
            grid[key] = {"count": 0, "negative": 0}
        grid[key]["count"] += 1
        if item.get("sentimentType") == "negative":
            grid[key]["negative"] += 1

    busiest = sorted(
        [{"day": days[d], "hour": h, "count": v["count"], "negative": v["negative"]} for (d, h), v in grid.items()],
        key=lambda x: x["count"], reverse=True
    )
    return json.dumps({"timeWindowMinutes": minutes, "busiestPeriods": busiest[:10], "totalPeriods": len(busiest)}, cls=DecimalEncoder)


@tool
def get_recent_alerts(hours: int = 24) -> str:
    """Get recent alerts from the alerts table.

    Args:
        hours: How many hours back to look (default 24, max 168)
    """
    hours = min(max(hours, 1), 168)
    alerts_table = dynamodb.Table(_get_table_name("alerts"))
    now_ms = int(time.time() * 1000)
    start_ms = now_ms - (hours * 60 * 60 * 1000)

    resp = alerts_table.scan(
        FilterExpression="#ts >= :start",
        ExpressionAttributeNames={"#ts": "timestamp"},
        ExpressionAttributeValues={":start": start_ms},
    )
    alerts = resp.get("Items", [])
    alerts.sort(key=lambda x: x.get("timestamp", 0), reverse=True)

    formatted = []
    for a in alerts[:20]:
        formatted.append({
            "alertId": a.get("alertId"),
            "timestamp": a.get("timestamp"),
            "platform": a.get("platform"),
            "issueType": a.get("issueType"),
            "severity": a.get("severity"),
            "status": a.get("status"),
        })
    return json.dumps({"hours": hours, "count": len(formatted), "alerts": formatted}, cls=DecimalEncoder)


@tool
def compare_sentiment_periods(current_minutes: int = 1440, previous_minutes: int = 1440) -> str:
    """Compare sentiment between two consecutive time periods. Useful for trend analysis.

    Args:
        current_minutes: Length of the current period in minutes (default 1440 = 24h)
        previous_minutes: Length of the previous period in minutes (default 1440 = 24h)
    """
    now_ms = int(time.time() * 1000)
    current_start = now_ms - (current_minutes * 60 * 1000)
    previous_start = current_start - (previous_minutes * 60 * 1000)

    table = dynamodb.Table(_get_table_name("analysis-results"))
    result = {"current": {}, "previous": {}}

    for platform in ("twitter", "reddit", "tripadvisor"):
        for period_name, start_ms, end_ms in [("current", current_start, now_ms), ("previous", previous_start, current_start)]:
            kwargs = {
                "IndexName": "platform-timestamp-index",
                "KeyConditionExpression": Key("platform").eq(platform) & Key("timestamp").between(start_ms, end_ms),
            }
            counts = {"positive": 0, "negative": 0, "neutral": 0, "total": 0}
            while True:
                resp = table.query(**kwargs)
                for item in resp.get("Items", []):
                    counts["total"] += 1
                    s_type = item.get("sentimentType", "neutral")
                    if s_type == "mixed":
                        s_type = "neutral"
                    counts[s_type] = counts.get(s_type, 0) + 1
                if "LastEvaluatedKey" not in resp:
                    break
                kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
            result[period_name][platform] = counts

    return json.dumps({"currentMinutes": current_minutes, "previousMinutes": previous_minutes, "comparison": result}, cls=DecimalEncoder)


@tool
def create_action(title: str, due_date: str, description: str, assigned_to: str, insight_topic: str, insight_post_id: str = "") -> str:
    """Create an operations task. Ask the user for title, description, assigned_to, insight_topic, and due date before calling this.

    Args:
        title: Short title for the task
        due_date: Due date in YYYY-MM-DD format
        description: Detailed description of what needs to be done
        assigned_to: Person or team responsible
        insight_topic: Topic or theme this task relates to
        insight_post_id: Post ID that triggered this task (if from an insight)
    """
    from datetime import datetime as dt
    from uuid import uuid4

    try:
        due_ts = int(dt.strptime(due_date, "%Y-%m-%d").timestamp() * 1000)
    except ValueError:
        return json.dumps({"error": f"Invalid date format: {due_date}. Use YYYY-MM-DD."})

    now = int(time.time() * 1000)
    action = {
        "actionId": str(uuid4()),
        "title": title,
        "description": description,
        "assignedTo": assigned_to,
        "dueDate": due_ts,
        "status": "pending",
        "insightPostId": insight_post_id or "agent-created",
        "insightTopic": insight_topic,
        "notes": [],
        "createdAt": now,
        "updatedAt": now,
    }

    actions_table = dynamodb.Table(_get_table_name("actions"))
    actions_table.put_item(Item=action)
    return json.dumps({"created": True, "actionId": action["actionId"], "title": title, "dueDate": due_date})


@tool
def list_properties() -> str:
    """List all properties (brands). Use this to show the user which property to assign a task to.
    """
    brands_table = dynamodb.Table(_get_table_name("brands"))
    resp = brands_table.scan()
    brands = resp.get("Items", [])
    brands.sort(key=lambda x: x.get("name", "").lower())
    return json.dumps([{"brandId": b["brandId"], "name": b.get("name", "")} for b in brands], cls=DecimalEncoder)


@tool
def list_property_people(brand_id: str) -> str:
    """List people assigned to a specific property. Use after the user picks a property.

    Args:
        brand_id: The brandId of the property to list people for
    """
    people_table = dynamodb.Table(_get_table_name("people"))
    resp = people_table.query(
        IndexName="brandId-index",
        KeyConditionExpression=Key("brandId").eq(brand_id),
    )
    people = resp.get("Items", [])
    people.sort(key=lambda x: x.get("name", "").lower())
    return json.dumps([{"personId": p["personId"], "name": p.get("name", ""), "role": p.get("role", "")} for p in people], cls=DecimalEncoder)


@tool
def list_actions(status: str = "", include_overdue: bool = False) -> str:
    """List operations tasks, optionally filtered by status or overdue.

    Args:
        status: Filter by status ('pending', 'in-progress', 'completed'). Empty for all.
        include_overdue: If true, only return tasks past their due date that are not completed.
    """
    actions_tbl = dynamodb.Table(_get_table_name("actions"))

    if status:
        resp = actions_tbl.query(
            IndexName="status-dueDate-index",
            KeyConditionExpression=Key("status").eq(status),
            ScanIndexForward=True,
        )
        items = resp.get("Items", [])
    else:
        resp = actions_tbl.scan()
        items = resp.get("Items", [])

    if include_overdue:
        now_ms = int(time.time() * 1000)
        items = [a for a in items if a.get("status") != "completed" and a.get("dueDate", 0) < now_ms]

    items.sort(key=lambda x: x.get("dueDate", 0))

    formatted = []
    for a in items[:20]:
        formatted.append({
            "actionId": a.get("actionId"),
            "title": a.get("title", ""),
            "assignedTo": a.get("assignedTo", ""),
            "status": a.get("status", ""),
            "dueDate": a.get("dueDate"),
            "insightTopic": a.get("insightTopic", ""),
        })
    return json.dumps({"count": len(formatted), "actions": formatted}, cls=DecimalEncoder)


@tool
def search_actions(keyword: str) -> str:
    """Search operations tasks by keyword in title, description, or assignedTo.

    Args:
        keyword: The keyword to search for
    """
    actions_tbl = dynamodb.Table(_get_table_name("actions"))
    resp = actions_tbl.scan()
    items = resp.get("Items", [])
    kw = keyword.lower()

    matches = []
    for a in items:
        if kw in (a.get("title", "") or "").lower() or kw in (a.get("description", "") or "").lower() or kw in (a.get("assignedTo", "") or "").lower() or kw in (a.get("insightTopic", "") or "").lower():
            matches.append({
                "actionId": a.get("actionId"),
                "title": a.get("title", ""),
                "assignedTo": a.get("assignedTo", ""),
                "status": a.get("status", ""),
                "dueDate": a.get("dueDate"),
                "insightTopic": a.get("insightTopic", ""),
            })

    matches.sort(key=lambda x: x.get("dueDate", 0))
    return json.dumps({"keyword": keyword, "count": len(matches), "actions": matches[:20]}, cls=DecimalEncoder)


@tool
def get_latest_post_times() -> str:
    """Get the timestamp of the most recent post per platform. Use this to answer when data was last scraped.
    """
    import datetime as dt
    table = dynamodb.Table(_get_table_name("analysis-results"))
    results = {}
    for platform in ("twitter", "reddit", "tripadvisor"):
        resp = table.query(
            IndexName="platform-timestamp-index",
            KeyConditionExpression=Key("platform").eq(platform),
            ScanIndexForward=False,
            Limit=1,
        )
        items = resp.get("Items", [])
        if items:
            ts_ms = int(items[0].get("timestamp", 0))
            utc = dt.datetime.utcfromtimestamp(ts_ms // 1000).strftime("%B %d, %Y %I:%M %p UTC")
            results[platform] = {"timestamp": ts_ms, "human": utc}
        else:
            results[platform] = {"timestamp": 0, "human": "no data"}
    return json.dumps(results, cls=DecimalEncoder)


def _scan_all_platforms(minutes):
    """Helper to query all platforms for a time window."""
    now_ms = int(time.time() * 1000)
    start_ms = now_ms - (minutes * 60 * 1000)
    items = []
    table = dynamodb.Table(_get_table_name("analysis-results"))
    for platform in ("twitter", "reddit", "tripadvisor"):
        kwargs = {
            "IndexName": "platform-timestamp-index",
            "KeyConditionExpression": Key("platform").eq(platform) & Key("timestamp").gte(start_ms),
        }
        while True:
            resp = table.query(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
    return items


def create_agent(session_manager=None):
    """Create a Strands agent with optional session manager for STM."""
    return Agent(
        tools=[
            query_recent_sentiment,
            query_sentiment_all_platforms,
            get_recent_insights,
            search_posts_by_keyword,
            get_trending_topics,
            get_issue_breakdown,
            get_volume_patterns,
            get_recent_alerts,
            compare_sentiment_periods,
            create_action,
            list_properties,
            list_property_people,
            list_actions,
            search_actions,
            get_latest_post_times,
            list_actions,
        ],
        model=MODEL_ID,
        system_prompt=SYSTEM_PROMPT,
        session_manager=session_manager,
    )


@app.entrypoint
def handle_request(input_data: dict) -> dict:
    """Main entrypoint for AgentCore Runtime."""
    prompt = input_data.get("prompt", "")
    session_id = input_data.get("session_id")
    actor_id = input_data.get("actor_id", "default_user")

    if not prompt:
        return {"error": "No prompt provided"}

    logger.info(f"Received prompt: {prompt}")

    try:
        session_manager = None
        if session_id and MEMORY_ID:
            try:
                memory_config = AgentCoreMemoryConfig(
                    memory_id=MEMORY_ID,
                    session_id=session_id,
                    actor_id=actor_id,
                )
                session_manager = AgentCoreMemorySessionManager(
                    agentcore_memory_config=memory_config,
                    region_name=REGION,
                )
                logger.info("STM session manager created")
            except Exception as mem_err:
                logger.warning(f"STM initialization failed, running stateless: {mem_err}")
                session_manager = None

        agent = create_agent(session_manager=session_manager)
        result = agent(prompt)
        logger.info("Agent response received")

        msg = result.message
        if isinstance(msg, dict):
            content = msg.get("content", [])
            msg = content[0].get("text", str(msg)) if content else str(msg)

        response = {"message": msg}
        if session_id:
            response["session_id"] = session_id
        return response

    except Exception as e:
        logger.error(f"Agent invocation failed: {str(e)}")
        return {"error": f"Failed to process request: {str(e)}"}

app.run()
