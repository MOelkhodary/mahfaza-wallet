# Mahfaza incident reporter and alerter
# Runs when the CloudWatch alarm sends a message to the SNS topic "mahfaza-alerts".
# 1) Saves a short incident report (JSON file) into the S3 bucket, so every attack
#    leaves a record the team can review later.
# 2) Sends a clear alert email to the team through the SNS topic "mahfaza-team-alerts".
import json
import os
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")
sns = boto3.client("sns")
BUCKET = os.environ["BUCKET"]
ALERT_TOPIC_ARN = os.environ["ALERT_TOPIC_ARN"]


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

        # 1) Save the report in S3
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        key = f"incidents/{now}_{report['alarm']}.json"
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(report, indent=2),
            ContentType="application/json",
        )
        print("Saved incident report:", key)

        # 2) Alert the team (only when the alarm turns red)
        if report["state"] == "ALARM":
            message = (
                "Mahfaza security alert\n\n"
                "Someone tried to reach our load balancer directly, skipping Cloudflare.\n"
                "Every one of those requests was blocked with 403.\n\n"
                f"What happened: {report['reason']}\n"
                f"When (UTC): {report['time']}\n"
                f"Report saved in S3: {key}\n\n"
                f"What to do: {report['next_step']}."
            )
            sns.publish(
                TopicArn=ALERT_TOPIC_ARN,
                Subject="Mahfaza security alert: someone tried the back door",
                Message=message,
            )
            print("Alert sent to the team")

    return {"reports_saved": len(event["Records"])}
