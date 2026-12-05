"""Mint a short-lived Bedrock API key from ambient AWS creds so Bedrock's
OpenAI-compatible endpoint can be used with --backend openai:
  export BEDROCK_TOKEN=$(python scripts/bedrock_openai_token.py)
  python run_eval.py run --backend openai --base-url https://bedrock-runtime.us-east-1.amazonaws.com/openai/v1 \
      --api-key-env BEDROCK_TOKEN --model openai.gpt-oss-120b-1:0
"""
from aws_bedrock_token_generator import provide_token
print(provide_token(region="us-east-1"))
