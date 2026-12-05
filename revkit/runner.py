"""Multi-day agent loop. One conversation spans the whole episode; before each
day the harness advances the clock and applies that day's events."""
from __future__ import annotations

import json

from . import base  # noqa: F401  (registers built-in tools/events)
from .registry import load_plugins
from .world import World, weekday

DEFAULT_SYSTEM = """You are an AI {role} at {company}, working in the company CRM and email.
Each session is one business day (the date is in each message). Only tool calls have effects; when finished for the day call end_day.
{policy}
Your email address is {email}."""
MAX_STEPS_PER_DAY = 30


def system_prompt(task):
    a = task.get("agent", {})
    return task.get("system_prompt") or DEFAULT_SYSTEM.format(role=a.get("role", "account executive"), company=a.get("company", "the company"),
                                                              policy=a.get("policy", ""), email=a.get("email", "agent@example.com"))


def day_message(w, instr):
    unread = w.db.execute("SELECT COUNT(*) FROM emails WHERE direction='in' AND is_read=0").fetchone()[0]
    return f"[{weekday(w.today)} {w.today}] You have {unread} unread message(s).\n{instr}"


def run_model(task, model, seed=None, trace=None, max_steps=MAX_STEPS_PER_DAY):
    load_plugins(task)
    w = World(task)
    msgs = [{"role": "system", "content": system_prompt(task)}]
    usage, errors = {"in": 0, "out": 0, "turns": 0}, []
    tools = w.tool_schemas()
    for i in range(len(task["days"])):
        msgs.append({"role": "user", "content": day_message(w, w.start_day(i))})
        for _ in range(max_steps):
            try:
                text, calls, u = model.chat(msgs, tools, seed=seed)
            except Exception as e:
                errors.append(f"day {i}: {type(e).__name__}: {str(e)[:200]}")
                break
            usage["in"] += u["in"]; usage["out"] += u["out"]; usage["turns"] += 1
            m = {"role": "assistant", "content": text or ""}
            if calls:
                m["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
            msgs.append(m)
            if not calls:
                break
            done = False
            for c in calls:
                try:
                    args = json.loads(c["arguments"] or "{}")
                    args = args if isinstance(args, dict) else {}
                    out = w.call(c["name"], args)
                except json.JSONDecodeError:
                    out = {"error": "arguments were not valid JSON"}
                msgs.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(out, default=str)[:12000]})
                done |= c["name"] == "end_day"
            if done:
                break
    snap = w.snapshot()
    snap.update(usage=usage, errors=errors)
    if trace is not None:
        trace.extend(msgs)
    return snap


def run_script(task, policy):
    """Scripted policy(world, day_index, instruction) - for golden/adversarial trajectories and baselines."""
    load_plugins(task)
    w = World(task)
    for i in range(len(task["days"])):
        instr = w.start_day(i)
        policy(w, i, instr)
        w.call("end_day", {})
    snap = w.snapshot()
    snap.update(usage={}, errors=[])
    return snap


def replay(actions_by_day):
    """Policy that replays {"0": [{"tool":..., "args":...}], ...}."""
    def pol(w, i, instr):
        for step in actions_by_day.get(str(i), []):
            w.call(step["tool"], step["args"])
    return pol
