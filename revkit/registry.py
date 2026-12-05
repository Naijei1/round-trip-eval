"""Plug-in registries. Task families add tools, check types, event types and
scripted policies by importing these decorators (see families/example_proration)."""
TOOLS: dict = {}     # name -> {"fn": callable(world, **args), "schema": {...}}
CHECKS: dict = {}    # type -> callable(task, run, check) -> (bool, str)
EVENTS: dict = {}    # type -> callable(world, event)
POLICIES: dict = {}  # name -> callable(world, day_index, instruction)


def tool(name, description, parameters, required=()):
    def deco(fn):
        TOOLS[name] = {"fn": fn, "schema": {"type": "function", "function": {
            "name": name, "description": description,
            "parameters": {"type": "object", "properties": parameters, "required": list(required)}}}}
        return fn
    return deco


def check(type_name):
    def deco(fn):
        CHECKS[type_name] = fn
        return fn
    return deco


def event(type_name):
    def deco(fn):
        EVENTS[type_name] = fn
        return fn
    return deco


def policy(name):
    def deco(fn):
        POLICIES[name] = fn
        return fn
    return deco


def load_plugins(task):
    """Import family modules named in task['plugins'] so their registrations run."""
    import importlib
    for mod in task.get("plugins", []):
        importlib.import_module(mod)
