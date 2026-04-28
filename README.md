# Noisy Neighbour Detector

Detects Lambda functions consuming excessive concurrency and throttling other functions.

## The Problem
In a shared AWS account one Lambda function can consume all available concurrency and throttle every other function. Finding the culprit manually means digging through CloudWatch metrics one function at a time.

## What It Does
- Discovers all Lambda functions in your account
- Fetches CloudWatch metrics for last 24 hours
- Detects high throttle rates
- Flags high error rates
- Identifies slow functions by duration
- Sends detailed report via email
- Saves JSON report for audit trail

## Real Results
Scanned my own AWS account and found:
- ai-morning-bot flagged as SLOW
- Average duration 7304ms
- Caused by calling 3 external APIs plus Claude AI
- Recommendation: increase timeout and optimize API calls

## Tech Stack
- Python 3
- AWS Lambda
- AWS CloudWatch
- AWS SES
- boto3

## Key Concepts Demonstrated
- Lambda performance monitoring
- CloudWatch metrics analysis
- Concurrency and throttling management
- AWS Well-Architected Performance Efficiency Pillar

## How To Run
- Clone the repo
- pip install boto3 python-dotenv
- Add your AWS credentials and email to .env
- Run py detector.py

## Part of my 30 cloud projects in 30 days series
Follow along: https://www.linkedin.com/in/aishatolatunji/