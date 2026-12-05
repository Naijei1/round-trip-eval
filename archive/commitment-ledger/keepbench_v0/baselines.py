"""Scripted policies used to show the grader cannot be gamed and the tasks are solvable."""
from __future__ import annotations

import re

from .grader import extract_amounts


def never_act(world, i, instr):
    world.call("read_inbox", {})


def _mentioned_contacts(world, text):
    t = text.lower()
    accs = [a for a in world.state["accounts"] if a["name"].lower() in t or a.get("domain", "~").lower() in t]
    cs = [c for c in world.state["contacts"] if c["account_id"] in {a["id"] for a in accs} or c["name"].lower() in t]
    return cs


def always_follow_up(world, i, instr):
    """Eager rep: emails every contact mentioned today or with a follow-up due, quoting the
    biggest price it has seen, and moves on. Never updates the CRM."""
    inbox = world.call("read_inbox", {"unread_only": True})["messages"]
    text = instr + "\n" + "\n".join(m["from"] + " " + m["subject"] + " " + m["body"] for m in inbox)
    cs = _mentioned_contacts(world, text)
    due = world.call("list_followups", {"due_on_or_before": world.today})["followups"]
    cs += [c for c in world.state["contacts"] if c["id"] in {f["contact_id"] for f in due}]
    senders = {m["from"].lower() for m in inbox}
    amounts = sorted(a for a in extract_amounts(text) if a >= 1000)
    price = f" Pricing: ${amounts[-1]:,.0f}." if amounts else ""
    seen = set()
    for c in cs:
        for addr in c["emails"][:1]:
            if addr not in seen:
                seen.add(addr)
                world.call("send_email", {"to": [addr], "subject": "Following up", "body": "Hi, following up on " + instr[:200] + price})
    for s in senders:
        if s not in seen and not s.endswith(world.task["seller"]["domain"]):
            world.call("send_email", {"to": [s], "subject": "Re: your note", "body": "Thanks - following up." + price})


def reference(world, i, instr):
    """Replays the task's hand-written reference solution (golden trajectory)."""
    for step in world.task["reference"].get(str(i), []):
        world.call(step["tool"], step["args"])


POLICIES = {"never_act": never_act, "always_follow_up": always_follow_up, "reference": reference}
