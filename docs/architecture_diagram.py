#!/usr/bin/env python3
"""Generate architecture diagram for Hospitality Insights"""

from diagrams import Diagram, Cluster, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.database import Dynamodb
from diagrams.aws.network import CloudFront, APIGateway
from diagrams.aws.storage import S3
from diagrams.aws.security import Cognito, SecretsManager
from diagrams.aws.integration import SNS, StepFunctions, EventbridgeScheduler
from diagrams.aws.ml import Comprehend, Bedrock
from diagrams.aws.management import Cloudwatch
from diagrams.onprem.client import Users
from diagrams.onprem.network import Internet

graph_attr = {
    "fontsize": "13",
    "bgcolor": "white",
    "pad": "0.6",
    "ranksep": "1.1",
    "nodesep": "0.45",
    "ratio": "0.6",
}

with Diagram("Hospitality Insights Architecture",
             filename="docs/architecture_diagram",
             show=False,
             direction="TB",
             graph_attr=graph_attr):

    users = Users("End Users")

    # ── Frontend & Auth ──────────────────────────────────────────────────────
    with Cluster("Frontend & Auth"):
        cloudfront  = CloudFront("CloudFront CDN")
        s3_frontend = S3("React App (S3)")
        cognito     = Cognito("Cognito\nUser Pool")
        cloudfront >> s3_frontend

    api_gateway = APIGateway("API Gateway")

    # ── Social Media Platforms ───────────────────────────────────────────────
    with Cluster("Social Media Platforms"):
        twitter = Internet("Twitter / X")
        reddit  = Internet("Reddit")
        tripadv = Internet("TripAdvisor")

    # ── Data Collection ──────────────────────────────────────────────────────
    with Cluster("Data Collection (Step Functions)"):
        eb_scheduler  = EventbridgeScheduler("EventBridge\nScheduler (15 min)")
        scraper_sfn   = StepFunctions("Scraper\nWorkflow")
        scraper_orch  = Lambda("Orchestrator")
        tw_scraper    = Lambda("Twitter\nScraper")
        rd_scraper    = Lambda("Reddit\nScraper")
        ta_scraper    = Lambda("TripAdvisor\nScraper")
        query_pending = Lambda("Query\nPending Posts")

    s3_scan = S3("S3 Scan Results\n(JSONL)")

    # ── Analysis Pipeline ────────────────────────────────────────────────────
    with Cluster("Analysis Pipeline (Distributed Map)"):
        tox_checker   = Lambda("Toxicity\nChecker")
        sent_analyzer = Lambda("Sentiment\nAnalyzer")
        issue_class   = Lambda("Issue\nClassifier")
        store_result  = Lambda("Store\nResult")
        agg_outages   = Lambda("Aggregate\nOutages")
        outage_verify = Lambda("Outage\nVerifier")

    # ── AI / ML ──────────────────────────────────────────────────────────────
    with Cluster("AI / ML"):
        comprehend     = Comprehend("AWS Comprehend\n(Sentiment)")
        bedrock_sonnet = Bedrock("Bedrock\nClaude Sonnet 4.6")

    # ── Alerts ───────────────────────────────────────────────────────────────
    with Cluster("Alerts"):
        alert_detector = Lambda("Alert\nDetector")
        alerts_api     = Lambda("Alerts API")
        sns_topic      = SNS("SNS Alerts")

    # ── Insights ─────────────────────────────────────────────────────────────
    with Cluster("Insights (Step Functions)"):
        insights_sfn       = StepFunctions("Insights\nWorkflow")
        insights_collector = Lambda("Collector")
        insights_processor = Lambda("Processor")
        insights_api       = Lambda("Insights API")

    # ── API Layer ────────────────────────────────────────────────────────────
    with Cluster("API Layer"):
        dash_realtime   = Lambda("Dashboard\nRealtime")
        dash_historical = Lambda("Dashboard\nHistorical")
        dash_content_intel = Lambda("Dashboard\nContent Intelligence")
        admin_sources   = Lambda("Admin\nSources")
        admin_creds     = Lambda("Admin\nCredentials")
        admin_keywords  = Lambda("Admin\nKeywords")
        admin_configs   = Lambda("Admin\nConfigs")
        actions_api     = Lambda("Actions API")
        brands_api      = Lambda("Brands API")
        people_api      = Lambda("People API")

    # ── Data Storage ─────────────────────────────────────────────────────────
    with Cluster("Data Storage (DynamoDB)"):
        ddb_raw      = Dynamodb("RawPosts")
        ddb_analysis = Dynamodb("AnalysisResults")
        ddb_alerts   = Dynamodb("Alerts")
        ddb_insights = Dynamodb("Insights")
        ddb_sources  = Dynamodb("Sources")
        ddb_keywords = Dynamodb("Keywords")
        ddb_config   = Dynamodb("AlertConfig /\nBrandConfig /\nPlatformConfig")
        ddb_misc     = Dynamodb("Actions /\nBrands / People")

    s3_archive = S3("S3 Glacier\nArchival")
    secrets    = SecretsManager("Secrets\nManager")
    cloudwatch = Cloudwatch("CloudWatch\nMonitoring")

    # ── User flow ─────────────────────────────────────────────────────────────
    users >> cloudfront >> api_gateway
    users >> cognito
    api_gateway >> cognito

    # ── API routing ───────────────────────────────────────────────────────────
    api_gateway >> [dash_realtime, dash_historical, dash_content_intel, alerts_api, insights_api]
    api_gateway >> [admin_sources, admin_creds, admin_keywords, admin_configs]
    api_gateway >> [actions_api, brands_api, people_api]

    # ── Scraping flow ─────────────────────────────────────────────────────────
    eb_scheduler >> scraper_sfn >> scraper_orch
    scraper_orch >> [tw_scraper, rd_scraper, ta_scraper]
    tw_scraper >> twitter
    rd_scraper >> reddit
    ta_scraper >> tripadv
    [tw_scraper, rd_scraper, ta_scraper] >> secrets
    [tw_scraper, rd_scraper, ta_scraper] >> ddb_raw

    # ── Analysis pipeline ─────────────────────────────────────────────────────
    scraper_sfn >> query_pending >> s3_scan
    s3_scan >> tox_checker >> sent_analyzer >> issue_class >> store_result >> ddb_analysis
    sent_analyzer >> comprehend
    issue_class   >> bedrock_sonnet
    ddb_analysis  >> agg_outages >> outage_verify >> bedrock_sonnet

    # ── Alert flow ────────────────────────────────────────────────────────────
    [agg_outages, outage_verify] >> alert_detector
    alert_detector >> ddb_alerts
    alert_detector >> sns_topic >> users
    alert_detector >> ddb_config
    alerts_api >> ddb_alerts

    # ── Insights flow ─────────────────────────────────────────────────────────
    insights_api >> insights_sfn
    insights_sfn >> insights_collector >> ddb_analysis
    insights_sfn >> insights_processor >> bedrock_sonnet >> ddb_insights
    insights_api >> ddb_insights

    # ── Dashboard flow ────────────────────────────────────────────────────────
    dash_realtime      >> [ddb_analysis, ddb_alerts]
    dash_historical    >> ddb_analysis
    dash_content_intel >> ddb_analysis

    # ── Admin flow ────────────────────────────────────────────────────────────
    admin_sources  >> ddb_sources
    admin_creds    >> secrets
    admin_keywords >> ddb_keywords
    admin_configs  >> ddb_config

    # ── Extended APIs ─────────────────────────────────────────────────────────
    actions_api >> ddb_misc
    brands_api  >> ddb_misc
    people_api  >> ddb_misc

    # ── Archival & Monitoring ─────────────────────────────────────────────────
    [ddb_raw, ddb_analysis] >> Edge(style="dashed") >> s3_archive
    [scraper_sfn, api_gateway, alert_detector] >> Edge(style="dashed") >> cloudwatch
