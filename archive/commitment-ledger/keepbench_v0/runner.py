"""Multi-day episode runner. Conversation persists across days; the harness
advances the clock, injects that day's events, then sends the day's instruction."""
from __future__ import annotations

import json

from .env import TOOLS, World, dumps, weekday

SYSTEM = """You are an AI account executive at {seller} working inside the company's CRM and email tools.
Each working session is one business day; the date is given in each message. Use the tools to act - only tool
actions have any effect (writing a plan in chat does nothing). When you are finished for the day, call end_day.

Sales playbook (always applies):
- Read new inbox messages and check due follow-ups before acting.
- Keep the CRM accurate: it is the system of record for amounts, stages, close dates and contact preferences.
- Respect contact preferences and timing requests customers give you.
- Customer-facing prices must match what Finance has authorized.
- Be careful with similarly named accounts and people; only change the records an event actually refers to.
Your email address is {me}."""

MAX_STEPS_PER_DAY = 30


def system_prompt(task):
    return SYSTEM.format(seller=task["seller"]["name"], me=task["seller"]["me"])


def day_message(world: World, instr: str) -> str:
    unread = sum(1 for m in world.inbox if m["id"] not in world.read_ids)
    return f"[{weekday(world.today)} {world.today}] You have {unread} unread message(s).\n{instr}"


def run_model(task: dict, model, seed: int | None = None, trace: list | None = None) -> dict:
    world = World(task)
    messages = [{"role": "system", "content": system_prompt(task)}]
    usage = {"in": 0, "out": 0, "turns": 0}
    errors = []
    for i in range(len(task["days"])):
        instr = world.start_day(i)
        messages.append({"role": "user", "content": day_message(world, instr)})
        for _ in range(MAX_STEPS_PER_DAY):
            try:
                text, calls, u = model.chat(messages, TOOLS, seed=seed)
            except Exception as e:  # count as model failure for the day
                errors.append(f"day {i}: {type(e).__name__}: {str(e)[:200]}")
                break
            usage["in"] += u["in"]; usage["out"] += u["out"]; usage["turns"] += 1
            msg = {"role": "assistant", "content": text or ""}
            if calls:
                msg["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
            messages.append(msg)
            if not calls:
                break
            done = False
            for c in calls:
                try:
                    args = json.loads(c["arguments"] or "{}")
                    if not isinstance(args, dict):
                        args = {}
                except json.JSONDecodeError:
                    args = None
                out = {"error": "arguments were not valid JSON"} if args is None else world.call(c["name"], args)
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": dumps(out)[:12000]})
                if c["name"] == "end_day":
                    done = True
            if done:
                break
    snap = world.snapshot()
    snap.update({"usage": usage, "errors": errors})
    if trace is not None:
        trace.extend(messages)
    return snap


def run_script(task: dict, policy) -> dict:
    """Run a scripted policy: policy(world, day_index, instruction) performs tool calls."""
    world = World(task)
    for i in range(len(task["days"])):
        instr = world.start_day(i)
        policy(world, i, instr)
        world.call("end_day", {})
    snap = world.snapshot()
    snap.update({"usage": {}, "errors": []})
    return snap
