# Mahfaza incident reporter
# Runs when the CloudWatch alarm sends a message to the SNS topic "mahfaza-alerts".
# It saves a short incident report (JSON file) into the S3 bucket, so every attack
# leaves a record the team can review later.
import json
import os
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")
BUCKET = os.environ["BUCKET"]


def lambda_handler(event, context):
    for record in event["Records"]:
        # SNS gives us the CloudWatch alarm as JSON text
        alarm = json.loads(record["Sns"]["Message"])

        report = {
            "alarm": alarm.get("AlarmName"),
            "state": alarm.get("NewStateValue"),
            "reason": alarm.get("NewStateReason"),
            "time": alarm.get("StateChangeTime"),
            "next_step": "Check Cloudflare Security Events and the CloudWatch dashboard",
        }

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        key = f"incidents/{now}_{report['alarm']}.json"

        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(report, indent=2),
            ContentType="application/json",
        )
        print("Saved incident report:", key)

    return {"reports_saved": len(event["Records"])}
