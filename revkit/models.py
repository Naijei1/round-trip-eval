"""Model backends. Both speak OpenAI chat-completions message format internally.

  openai  : any OpenAI-compatible /chat/completions endpoint with tool calling
            (vLLM, Vercel AI Gateway, OpenRouter, OpenAI, Together, ...)
  bedrock : AWS Bedrock Converse API (uses the ambient AWS credentials)
"""
from __future__ import annotations

import json
import re
import time
import uuid


def clean_name(n: str) -> str:
    """Models sometimes leak template tokens into tool names (e.g. 'crm_get<|channel|>commentary')."""
    n = (n or "").split("<|")[0]
    n = re.sub(r"[^A-Za-z0-9_-]", "", n)[:64]
    return n or "invalid_tool"


class OpenAIChat:
    def __init__(self, model: str, base_url: str, api_key: str, temperature: float = 0.0, extra_body: dict | None = None):
        from openai import OpenAI
        self.client = OpenAI(base_url=base_url, api_key=api_key or "none", timeout=180)
        self.model, self.temperature, self.extra_body = model, temperature, extra_body or {}

    def chat(self, messages, tools, seed=None):
        r = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools,
                                                temperature=self.temperature, seed=seed, extra_body=self.extra_body)
        m = r.choices[0].message
        calls = [{"id": tc.id, "name": clean_name(tc.function.name), "arguments": tc.function.arguments or "{}"} for tc in (m.tool_calls or [])]
        u = r.usage
        return m.content or "", calls, {"in": getattr(u, "prompt_tokens", 0), "out": getattr(u, "completion_tokens", 0)}


class BedrockChat:
    def __init__(self, model: str, region: str = "us-east-1", temperature: float = 0.0, max_tokens: int = 4096):
        import boto3
        from botocore.config import Config
        self.client = boto3.client("bedrock-runtime", region_name=region, config=Config(read_timeout=300, retries={"max_attempts": 8, "mode": "adaptive"}))
        self.model, self.temperature, self.max_tokens = model, temperature, max_tokens

    @staticmethod
    def _convert(messages):
        system, out = [], []

        def push(role, block):
            if out and out[-1]["role"] == role:
                out[-1]["content"].append(block)
            else:
                out.append({"role": role, "content": [block]})

        for m in messages:
            if m["role"] == "system":
                system.append({"text": m["content"]})
            elif m["role"] == "user":
                push("user", {"text": m["content"]})
            elif m["role"] == "assistant":
                if m.get("content"):
                    push("assistant", {"text": m["content"]})
                for tc in m.get("tool_calls") or []:
                    try:
                        args = json.loads(tc["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if not isinstance(args, dict):
                        args = {"value": args}
                    push("assistant", {"toolUse": {"toolUseId": tc["id"], "name": tc["function"]["name"], "input": args}})
                if not m.get("content") and not m.get("tool_calls"):
                    push("assistant", {"text": "(no reply)"})
            elif m["role"] == "tool":
                push("user", {"toolResult": {"toolUseId": m["tool_call_id"], "content": [{"text": m["content"]}]}})
        return system, out

    def chat(self, messages, tools, seed=None):
        system, msgs = self._convert(messages)
        tool_cfg = {"tools": [{"toolSpec": {"name": t["function"]["name"], "description": t["function"]["description"],
                                             "inputSchema": {"json": t["function"]["parameters"]}}} for t in tools]}
        for attempt in range(6):
            try:
                cfg = {"maxTokens": self.max_tokens}
                if not getattr(self, "no_temp", False):
                    cfg["temperature"] = self.temperature
                r = self.client.converse(modelId=self.model, system=system, messages=msgs, toolConfig=tool_cfg, inferenceConfig=cfg)
                break
            except Exception as e:  # throttling etc.
                if "temperature" in str(e):
                    self.no_temp = True  # newer models (e.g. Claude 5.5) reject temperature
                    continue
                if attempt == 5 or "ValidationException" in type(e).__name__ + str(e)[:40]:
                    raise
                time.sleep(2 ** attempt)
        text, calls = [], []
        for b in r["output"]["message"]["content"]:
            if "text" in b:
                text.append(b["text"])
            elif "toolUse" in b:
                tu = b["toolUse"]
                calls.append({"id": tu.get("toolUseId") or uuid.uuid4().hex[:12], "name": clean_name(tu["name"]), "arguments": json.dumps(tu.get("input") or {})})
        u = r.get("usage", {})
        return "\n".join(text), calls, {"in": u.get("inputTokens", 0), "out": u.get("outputTokens", 0)}


def make_model(backend: str, model: str, base_url: str | None = None, api_key: str | None = None, temperature: float = 0.0):
    if backend == "bedrock":
        return BedrockChat(model, temperature=temperature)
    return OpenAIChat(model, base_url=base_url, api_key=api_key, temperature=temperature)
