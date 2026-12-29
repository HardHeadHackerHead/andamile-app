"""Safety rules and FTMS parsing. No I/O, so all of it is testable."""
import math
import re

MPH = 1.609344
HARD_MAX_MPH, HARD_MAX_INCLINE, MIN_MPH = 12.0, 12.0, 0.5
SPEED_STEP, SPEED_EVERY = 0.5, 1.0        # the belt speeds up at most 0.5 mph per second
SPEED_DOWN = 1.0
INCLINE_STEP, INCLINE_EVERY = 1.0, 2.0    # % per 2 seconds
FRESH = 4.0                               # s; no change is sent on older readings than this
DEFAULTS = {"max_mph": 8.0, "max_incline": 6.0, "hill_strength": 50, "units": "mi", "weight_kg": 75.0,
            "max_hr": 185, "presets": [3.0, 5.0, 6.5], "strap_id": 0}
RANGES = {"max_mph": (1, HARD_MAX_MPH), "max_incline": (0, HARD_MAX_INCLINE), "hill_strength": (0, 100),
          "weight_kg": (25, 250), "max_hr": (100, 230), "strap_id": (0, 65535)}


def number(value):
    """A finite number, or ValueError. Bools and strings are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("not a number")
    return value


def clean_settings(old, new):
    out = dict(old)
    for key, value in new.items():
        if key in RANGES:
            low, high = RANGES[key]
            value = min(max(number(value), low), high)
            out[key] = int(value) if key in ("strap_id", "max_hr") else value
        elif key == "units" and value in ("mi", "km"):
            out[key] = value
        elif key == "presets" and isinstance(value, list) and len(value) == 3:
            out[key] = [round(min(max(number(v), MIN_MPH), HARD_MAX_MPH), 1) for v in value]
    return out



RUNNER_ID, OPTION_ID = re.compile(r"[a-z0-9-]{1,40}"), re.compile(r"[A-Za-z0-9_-]{1,24}")
HEX = re.compile(r"#[0-9a-fA-F]{6}")
MAX_RUNNERS, MAX_NAME = 12, 24
LOOK_NUMBERS = {"height": (145, 205), "build": (0, 2)}


def default_runners():
    return {"active": "runner-1", "list": [{"id": "runner-1", "name": "Runner 1", "look": {}}]}


def match(pattern, value, what):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"bad {what}")
    return value


def clean_look(look):
    """Colours and numbers are checked; options stay short plain ids, as only the game knows which exist."""
    if not isinstance(look, dict) or len(look) > 40:
        raise ValueError("bad look")
    out = {}
    for key, value in look.items():
        match(OPTION_ID, key, "look")
        if key in LOOK_NUMBERS:
            low, high = LOOK_NUMBERS[key]
            out[key] = min(max(number(value), low), high)
        else:
            out[key] = match(HEX if key == "skin" or key.endswith("Color") else OPTION_ID, value, key)
    return out


def clean_runner(value):
    if not isinstance(value, dict):
        raise ValueError("bad runner")
    name = value.get("name")
    name = name.strip() if isinstance(name, str) else ""
    if not 0 < len(name) <= MAX_NAME or not name.isprintable():
        raise ValueError("bad name")
    return {"id": match(RUNNER_ID, value.get("id"), "runner id"), "name": name, "look": clean_look(value.get("look"))}


REWARD_ID = re.compile(r"[a-z0-9-]{1,40}")
WHEN = re.compile(r"[0-9T:.Z+-]{10,40}")
MAX_REWARDS = 200
FAR = 1e8  # metres: no journey and no total is longer
NO_REWARDS = {"journey": "", "since": 0, "bank": {}, "badges": {}}


def meters(value):
    return min(max(number(value), 0), FAR)


def clean_rewards(old, value):
    """What may be kept about badges and journeys, with `value` laid over what was there. A badge once earned stays, with its first date."""
    if not isinstance(value, dict):
        raise ValueError("bad rewards")
    out = {"journey": old["journey"], "since": old["since"], "bank": dict(old["bank"]), "badges": dict(old["badges"])}
    if "journey" in value:
        out["journey"] = match(REWARD_ID, value["journey"], "journey") if value["journey"] != "" else ""
    if "since" in value:
        out["since"] = meters(value["since"])
    for key in ("bank", "badges"):
        if not isinstance(value.get(key, {}), dict):
            raise ValueError(f"bad {key}")
    for key, far in value.get("bank", {}).items():
        out["bank"][match(REWARD_ID, key, "journey")] = meters(far)
    for key, when in value.get("badges", {}).items():
        out["badges"].setdefault(match(REWARD_ID, key, "badge"), match(WHEN, when, "date"))
    if len(out["bank"]) > MAX_REWARDS or len(out["badges"]) > MAX_REWARDS:
        raise ValueError("too many rewards")
    return out


LEG = re.compile(r"[a-z0-9-]{1,40}/[a-z0-9-]{1,40}")


def clean_legs(value):
    """Where a run went that was chosen on the map: "map/trail" from metre to metre. Anything else is left out, so that the run itself still counts."""
    if not isinstance(value, list) or not 0 < len(value) <= 200:
        return None
    try:
        return [[way, meters(a), meters(b)] for way, a, b in value if LEG.fullmatch(way)] or None
    except (TypeError, ValueError):
        return None


def run_row(run):
    """The few facts of a saved run that badges and journeys count, or None when the file is not a run."""
    try:
        row = {k: run[k] for k in ("id", "startedAt", "route")}
        if not all(isinstance(v, str) and len(v) <= 60 for v in row.values()):
            return None
        row |= {"from": meters(run.get("from", 0)), "meters": meters(run["meters"]), "seconds": meters(run["seconds"])}
        legs = clean_legs(run.get("legs"))
        return {**row, "legs": legs} if legs else row
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def clean_runners(value):
    """A saved file, or ValueError when it is damaged."""
    if not isinstance(value, dict) or not isinstance(value.get("list"), list):
        raise ValueError("bad runners")
    runners = [clean_runner(r) for r in value["list"]]
    ids = [r["id"] for r in runners]
    if not 0 < len(ids) <= MAX_RUNNERS or len(set(ids)) != len(ids):
        raise ValueError("bad runners")
    return {"active": value.get("active") if value.get("active") in ids else ids[0], "list": runners}


def next_speed(now, target):
    """The next speed to command on the way from now to target, in mph."""
    return round(min(max(target, now - SPEED_DOWN), now + SPEED_STEP), 1)


def next_incline(now, target):
    return round(min(max(target, now - INCLINE_STEP), now + INCLINE_STEP), 1)


def parse_treadmill(d):
    flags, i, out = int.from_bytes(d[:2], "little"), 2, {}

    def take(n, signed=False):
        nonlocal i
        if i + n > len(d):
            raise ValueError("short packet")
        i += n
        return int.from_bytes(d[i - n:i], "little", signed=signed)

    if not flags & 1:
        out["kmh"] = take(2) / 100
    if flags & 2:
        take(2)
    if flags & 4:
        out["meters"] = take(3)
    if flags & 8:
        out["incline"] = take(2, True) / 10
        take(2)
    return out
