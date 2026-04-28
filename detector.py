import boto3
import json
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

cloudwatch = boto3.client('cloudwatch', region_name=os.getenv('AWS_REGION'))
lambda_client = boto3.client('lambda', region_name=os.getenv('AWS_REGION'))
ses = boto3.client('ses', region_name=os.getenv('AWS_REGION'))

def get_lambda_functions():
    print("Scanning Lambda functions...")
    functions = []
    paginator = lambda_client.get_paginator('list_functions')
    
    for page in paginator.paginate():
        for func in page['Functions']:
            functions.append({
                'name': func['FunctionName'],
                'memory': func['MemorySize'],
                'timeout': func['Timeout'],
                'runtime': func.get('Runtime', 'unknown')
            })
    
    print(f"Found {len(functions)} Lambda function(s)\n")
    return functions

def get_function_metrics(function_name, hours=24):
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours)
    
    metrics = {}
    
    # Get invocations
    try:
        response = cloudwatch.get_metric_statistics(
            Namespace='AWS/Lambda',
            MetricName='Invocations',
            Dimensions=[{'Name': 'FunctionName', 'Value': function_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=3600,
            Statistics=['Sum']
        )
        total_invocations = sum(d['Sum'] for d in response['Datapoints'])
        metrics['invocations'] = round(total_invocations)
    except:
        metrics['invocations'] = 0

    # Get errors
    try:
        response = cloudwatch.get_metric_statistics(
            Namespace='AWS/Lambda',
            MetricName='Errors',
            Dimensions=[{'Name': 'FunctionName', 'Value': function_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=3600,
            Statistics=['Sum']
        )
        total_errors = sum(d['Sum'] for d in response['Datapoints'])
        metrics['errors'] = round(total_errors)
    except:
        metrics['errors'] = 0

    # Get throttles
    try:
        response = cloudwatch.get_metric_statistics(
            Namespace='AWS/Lambda',
            MetricName='Throttles',
            Dimensions=[{'Name': 'FunctionName', 'Value': function_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=3600,
            Statistics=['Sum']
        )
        total_throttles = sum(d['Sum'] for d in response['Datapoints'])
        metrics['throttles'] = round(total_throttles)
    except:
        metrics['throttles'] = 0

    # Get duration
    try:
        response = cloudwatch.get_metric_statistics(
            Namespace='AWS/Lambda',
            MetricName='Duration',
            Dimensions=[{'Name': 'FunctionName', 'Value': function_name}],
            StartTime=start_time,
            EndTime=end_time,
            Period=3600,
            Statistics=['Average']
        )
        if response['Datapoints']:
            avg_duration = sum(d['Average'] for d in response['Datapoints']) / len(response['Datapoints'])
            metrics['avg_duration_ms'] = round(avg_duration, 2)
        else:
            metrics['avg_duration_ms'] = 0
    except:
        metrics['avg_duration_ms'] = 0

    return metrics

def detect_noisy_neighbours(functions, metrics_data):
    print("Detecting noisy neighbours...\n")
    noisy = []
    warnings = []

    for func in functions:
        name = func['name']
        metrics = metrics_data.get(name, {})
        invocations = metrics.get('invocations', 0)
        errors = metrics.get('errors', 0)
        throttles = metrics.get('throttles', 0)
        duration = metrics.get('avg_duration_ms', 0)

        issues = []

        # High throttle rate
        if throttles > 10:
            issues.append(f"HIGH THROTTLES: {throttles} throttles in 24h")
            noisy.append(name)

        # High error rate
        if invocations > 0 and errors / invocations > 0.1:
            error_rate = round(errors / invocations * 100, 1)
            issues.append(f"HIGH ERROR RATE: {error_rate}% errors")
            if name not in noisy:
                noisy.append(name)

        # Long duration
        if duration > 5000:
            issues.append(f"SLOW FUNCTION: {duration}ms avg duration")
            warnings.append(name)

        if issues:
            print(f"NOISY: {name}")
            for issue in issues:
                print(f"  - {issue}")
        else:
            if invocations > 0:
                print(f"OK: {name} — {invocations} invocations, {errors} errors")
            else:
                print(f"IDLE: {name} — no activity in 24h")

    return noisy, warnings

def send_report(functions, metrics_data, noisy, warnings):
    noisy_details = []
    for name in noisy:
        metrics = metrics_data.get(name, {})
        noisy_details.append(
            f"- {name}: {metrics.get('throttles', 0)} throttles, "
            f"{metrics.get('errors', 0)} errors, "
            f"{metrics.get('avg_duration_ms', 0)}ms avg duration"
        )

    message = f"""
NOISY NEIGHBOUR DETECTOR REPORT
================================
Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

SUMMARY:
Total functions scanned: {len(functions)}
Noisy neighbours detected: {len(noisy)}
Functions with warnings: {len(warnings)}

NOISY NEIGHBOURS:
{chr(10).join(noisy_details) or 'None detected — all functions behaving well'}

RECOMMENDATIONS:
- Review throttled functions and increase reserved concurrency
- Investigate high error rate functions immediately
- Optimize slow functions to reduce duration and cost

Noisy Neighbour Detector
    """

    try:
        ses.send_email(
            Source=os.getenv('YOUR_EMAIL'),
            Destination={'ToAddresses': [os.getenv('YOUR_EMAIL')]},
            Message={
                'Subject': {
                    'Data': f"Noisy Neighbour Report — {len(noisy)} issues found"
                },
                'Body': {'Text': {'Data': message}}
            }
        )
        print(f"\nReport sent to {os.getenv('YOUR_EMAIL')}")
    except Exception as e:
        print(f"\nEmail failed: {e}")

def run():
    print("Noisy Neighbour Detector")
    print("========================\n")

    # Step 1 — Get functions
    print("Step 1: Discovering Lambda functions...")
    functions = get_lambda_functions()

    if not functions:
        print("No Lambda functions found!")
        return

    # Step 2 — Get metrics
    print("Step 2: Fetching CloudWatch metrics for last 24 hours...")
    metrics_data = {}
    for func in functions:
        metrics_data[func['name']] = get_function_metrics(func['name'])

    # Step 3 — Detect noisy neighbours
    print("Step 3: Analyzing metrics...\n")
    noisy, warnings = detect_noisy_neighbours(functions, metrics_data)

    print(f"\nNoisy neighbours: {len(noisy)}")
    print(f"Warnings: {len(warnings)}")

    # Step 4 — Send report
    print("\nStep 4: Sending report...")
    send_report(functions, metrics_data, noisy, warnings)

    # Save report
    report = {
        'timestamp': datetime.now().isoformat(),
        'functions_scanned': len(functions),
        'noisy_neighbours': noisy,
        'warnings': warnings,
        'metrics': metrics_data
    }

    with open('noisy_report.json', 'w') as f:
        json.dump(report, f, indent=2)

    print("Report saved to noisy_report.json")
    print("\nNoisy Neighbour Detector complete!")

if __name__ == "__main__":
    run()