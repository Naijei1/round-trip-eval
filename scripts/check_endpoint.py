"""Verify an OpenAI-compatible endpoint does tool calling.
  python scripts/check_endpoint.py --base-url URL --model NAME [--api-key-env VAR]"""
import argparse
import json
import os

from openai import OpenAI

p = argparse.ArgumentParser()
p.add_argument("--base-url", required=True); p.add_argument("--model", required=True); p.add_argument("--api-key-env", default="OPENAI_API_KEY")
a = p.parse_args()
c = OpenAI(base_url=a.base_url, api_key=os.environ.get(a.api_key_env, "none"), timeout=600)
tools = [{"type": "function", "function": {"name": "get_quote_total", "description": "Look up a quote total by id",
                                           "parameters": {"type": "object", "properties": {"quote_id": {"type": "string"}}, "required": ["quote_id"]}}}]
r = c.chat.completions.create(model=a.model, messages=[{"role": "user", "content": "What is the total on quote Q-17? Use the tool."}], tools=tools, temperature=0)
tc = r.choices[0].message.tool_calls
print(json.dumps({"model": a.model, "tool_calls": [{"name": t.function.name, "arguments": t.function.arguments} for t in (tc or [])]}))
assert tc and tc[0].function.name == "get_quote_total", "endpoint did not return a tool call"
print("OK: tool calling works")
