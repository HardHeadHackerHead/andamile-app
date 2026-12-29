"""Treadmills, straps and sensors described by data. Strangers write these descriptions, so nothing in one is trusted.

A profile says how to recognise a device and where the numbers stand in its messages. It holds no code, no patterns and
no formulas. Control is always our own tested code under limits.py; a profile can make a limit lower, never higher
(`Book.may_control`). A treadmill with its own language can have its messages described (`commands`): our code builds
them (`message`) and commands.py sends them. That is for the owner's own computer, and for the public list at `works`.

  python profiles.py check [folder]              checks every profile and replays every recording
  python profiles.py suggest recording.json      proposes a profile, by looking for the numbers that were typed
  python profiles.py replay profile.json recording.json      (these three also with --json)
  python profiles.py list 7 list.json            writes list number 7, ready to be signed
  python profiles.py public                      copies profiles, recordings and this check to public/devices

No Bluetooth and no network in this file. The public repository uses it too, with nothing but Python itself.
"""
import fnmatch
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import limits

_here = Path(__file__).resolve().parent
FOLDER = _here.parent if (_here.parent / "schema.json").is_file() else _here.parent / "shared" / "devices"  # the first in the public repository
MAX_PROFILE, MAX_LIST, MAX_RECORDING, MAX_PROFILES, MAX_PACKETS = 16_000, 2 << 20, 320_000, 2000, 6000
# Where nothing is ever written, whoever asks: places where chips take new firmware or keep their own settings. A name
# here blocks a service and a characteristic alike, and "*" stands for the whole family. Sources: Nordic's
# bluetooth-numbers-database, Nordic, ST, Espressif and Renesas documents; the last lines are from open projects.
NEVER_WRITE = (
    "fe59", "*-f315-4f60-9fb8-838830daea50", "0000153?-1212-efde-1523-785feabcd123", "0000162?-1212-efde-1623-785feabcd123",  # Nordic and Lego DFU
    "8d53dc1d-1db7-4cd3-868b-8a527460aa84", "da2e7828-fbce-4e01-ae9e-261174997c48",                          # SMP (mcumgr)
    "ffc?", "f000ffc?-0451-4000-b000-000000000000", "f000ffd?-0451-4000-b000-000000000000",                    # Texas Instruments OAD, reset
    "fe20", "fe22", "fe23", "fe24", "0000fe2?-cc7a-482a-984a-7f2ed5b3e58f", "0000fe2?-8e22-4541-9d4c-21edae82ed19",  # ST
    "fef5", "8082caa8-41a6-4021-91c6-56f9b954cc34", "8018", "802?",                                             # Renesas/Dialog, Espressif
    "e95d93b?-251d-470a-a062-fa1922dfa9a8", "ef6801*", "a3c875*-8ed3-4bdf-8a39-a01bebede295",                 # settings of boards and beacons
    "00010203-0405-0607-0809-0a0b0c0d1912", "00010203-0405-0607-0809-0a0b0c0d2b1?",                            # Telink
    "1d14d6ee-fd63-4fa1-bfa4-8f47b42119f0", "f7bf3564-fb6d-4e53-88a4-5e37e0326063", "984227f3-34fc-4045-a5d0-2c581f81a153",  # Silicon Labs
    "0000d0ff-3c17-d293-8e48-14fe2e4da212", "feb3", "fed?", "ae00", "ae0?",                                     # Realtek, Alibaba, Jieli
    "49535343-6daa-4d02-abf6-19569aca69fe", "49535343-aca3-481c-91ec-d85e28a60318")                            # settings of Microchip/ISSC serial chips
NOT_PROFILES = ("schema.json", "version.json")
FTMS = "1826"
STANDARD = {"ftms": (FTMS, "2acd"), "rsc": ("1814", "2a53"), "heart": ("180d", "2a37")}
UNITS = {"speed": {"km/h": 1.0, "mph": limits.MPH, "m/s": 3.6}, "incline": {"%": 1.0},
         "distance": {"m": 1.0, "km": 1000.0, "mi": 1000 * limits.MPH}, "heart": {"bpm": 1.0},
         "cadence": {"steps/min": 1.0, "strides/min": 2.0}}
NAMES = {"speed": "kmh", "incline": "incline", "distance": "meters", "heart": "bpm", "cadence": "cadence"}
POSSIBLE = {"kmh": (0, 30), "incline": (-10, 20), "meters": (0, 1e6), "bpm": (25, 250), "cadence": (0, 300)}


class Bad(ValueError):
    """What is wrong with a profile or a recording, in one plain sentence."""


# ---------- strict reading ----------
def load(text, most):
    """JSON without the things that JSON readers disagree about: names given twice, NaN, endless numbers."""
    raw = text.encode("utf-8", "replace") if isinstance(text, str) else bytes(text)
    if len(raw) > most:
        raise Bad(f"too large: {len(raw)} bytes, at most {most}")

    def once(pairs):
        out = dict(pairs)
        if len(out) != len(pairs):
            raise Bad("a name is given twice")
        return out

    def never(what):
        raise Bad(f"{what} is not a number")

    def whole(digits):
        if len(digits) > 15:
            raise Bad("a number is too long")
        return int(digits)
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=once, parse_constant=never, parse_int=whole)
    except Bad:
        raise
    except (ValueError, RecursionError) as e:
        raise Bad(f"not readable: {e}") from None


TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "number": (int, float), "integer": int}
KNOWN = {"$schema", "title", "description", "type", "additionalProperties", "required", "properties", "enum", "pattern", "minLength",
         "maxLength", "minimum", "maximum", "minItems", "maxItems", "items", "minProperties"}
_patterns = {}


def fits(value, rule, where="profile"):
    """Checks a value against our own schema.json. Only the words in KNOWN are understood: any other word is a mistake
    in the schema, and then nothing passes. An entry the schema does not name never passes either."""
    if unknown := set(rule) - KNOWN:
        raise Bad(f"the schema uses unknown words: {sorted(unknown)}")
    if "enum" in rule:
        if not any(type(value) is type(v) and value == v for v in rule["enum"]):
            raise Bad(f"{where}: must be one of {', '.join(map(str, rule['enum']))}")
        return
    kind = rule["type"]
    if not isinstance(value, TYPES[kind]) or isinstance(value, bool) and kind != "boolean":
        raise Bad(f"{where}: must be of type {kind}")

    def between(n, low, high, of):
        if not low <= n <= high:  # also refuses NaN
            raise Bad(f"{where}: must {'have' if of else 'be'} {low} to {high} {of}".rstrip())
    if kind in ("number", "integer"):
        between(value, rule["minimum"], rule["maximum"], "")
    elif kind == "string":
        between(len(value), rule.get("minLength", 0), rule["maxLength"], "letters")
        if not value.isprintable():
            raise Bad(f"{where}: has letters that cannot be shown")
        if "pattern" in rule:
            pattern = _patterns.setdefault(rule["pattern"], re.compile(rule["pattern"]))
            if not pattern.fullmatch(value):
                raise Bad(f"{where}: is not written the right way")
    elif kind == "object":
        rules = rule["properties"]
        for k in value:
            if k not in rules:
                raise Bad(f"{where}: unknown entry {k[:40]!r}")
        for k in rule.get("required", ()):
            if k not in value:
                raise Bad(f"{where}: {k} is missing")
        between(len(value), rule.get("minProperties", 0), 99, "entries")
        for k, v in value.items():
            fits(v, rules[k], f"{where}.{k}")
    elif kind == "array":
        between(len(value), rule.get("minItems", 0), rule["maxItems"], "entries")
        for v in value:
            fits(v, rule["items"], where)


def schema(folder=FOLDER):
    return json.loads((Path(folder) / "schema.json").read_text("utf-8"))


@dataclass(frozen=True)
class Profile:
    data: dict
    origin: str = "list"   # "list": ours, signed. "local": the person's own. "community": a stranger's, not approved
    hash: str = ""

    def __getattr__(self, name):
        if name in ("id", "version", "kind", "maker", "model", "step", "match", "reads"):
            return self.data[name]
        raise AttributeError(name)

    @property
    def title(self):
        return f"{self.maker} {self.model}"

    @property
    def speaks(self):
        return self.reads["speaks"]

    @property
    def quirks(self):
        return tuple(self.data.get("quirks", ()))

    def abilities_described(self):
        return set(self.data["commands"]) & {"stop", "start", "speed", "incline", "pause"}

    @property
    def abilities(self):
        """What the setup may offer, or None: then the machine itself says it (standard FTMS)."""
        if "commands" in self.data:
            return self.abilities_described()
        return set(self.data["abilities"]) if "abilities" in self.data else None

    def row(self):
        return {k: self.data[k] for k in ("id", "version", "kind", "maker", "model", "step")} | {
            "title": self.title, "sources": self.data["sources"], "thanks": self.data.get("thanks", [])}


# ---------- messages to a treadmill with its own language ----------
def crc16(data, start, poly, mirrored):
    c = start
    for b in data:
        c ^= b if mirrored else b << 8
        for _ in range(8):
            c = (c >> 1 ^ poly if c & 1 else c >> 1) if mirrored else (c << 1 ^ poly if c & 0x8000 else c << 1) & 0xFFFF
    return c


def xor(d):
    out = 0
    for b in d:
        out ^= b
    return out


CHECKSUMS = {"sum": (1, lambda d: sum(d) & 255), "xor": (1, xor), "twos": (1, lambda d: -sum(d) & 255),
             "crc16-modbus": (2, lambda d: crc16(d, 0xFFFF, 0xA001, True)), "crc16-xmodem": (2, lambda d: crc16(d, 0, 0x1021, False)),
             "crc16-ccitt": (2, lambda d: crc16(d, 0xFFFF, 0x1021, False))}


def message(commands, name, mph=0.0, incline=0.0):
    """The bytes of one command. The speed sent is never above what was asked for; both stay within what the profile
    offers and what limits.py allows."""
    frame = commands[name]
    d = bytearray.fromhex(frame["message"])
    for p in frame.get("put", ()):
        if p["what"] == "speed":
            value = max(0, min(limits.number(mph), limits.HARD_MAX_MPH)) * limits.MPH / UNITS["speed"][p["unit"]]
        else:
            value = max(-10, min(limits.number(incline), limits.HARD_MAX_INCLINE))
        number = math.floor(min(max(value, p["low"]), p["high"]) / p.get("scale", 1) + 1e-6)
        d[p["at"]:p["at"] + p["bytes"]] = number.to_bytes(p["bytes"], p.get("order", "little"), signed=p.get("signed", False))
    if c := frame.get("checksum"):
        n, of = CHECKSUMS[c["kind"]]
        d[c["at"]:c["at"] + n] = of(bytes(d[c["from"]:c["to"] + 1])).to_bytes(n, c.get("order", "little"))
    return bytes(d)


def span(commands, what):
    """(lowest, highest) in km/h or %, as far as our own limits go; None if it cannot be set."""
    p = next((p for p in commands.get(what, {}).get("put", ()) if p["what"] == what), None)
    if p is None:
        return None
    k, most = (UNITS["speed"][p["unit"]], limits.HARD_MAX_MPH * limits.MPH) if what == "speed" else (1, limits.HARD_MAX_INCLINE)
    return p["low"] * k, min(p["high"] * k, most)


def never_write(uuid):
    """The standard's own places (device name, bonding, the treadmill's control point) belong to our own code only."""
    u = short(uuid)
    return bool(re.fullmatch("(18|2[abc])[0-9a-f]{2}", u)) or any(fnmatch.fnmatchcase(u, b) for b in NEVER_WRITE)


def read_commands(c, reads):
    """What a person can get wrong when writing down a language, as far as it can be seen without the machine."""
    if never_write(c["service"]) or never_write(c["characteristic"]):
        raise Bad("commands: nothing is ever sent there. It belongs to the standard, to the firmware or to the chip's settings")
    if reads["speaks"] not in ("layout", "ftms"):
        raise Bad("commands: the app must be able to read the speed")
    if ("alive" in c) != ("every" in c):
        raise Bad("commands: `alive` and `every` belong together")
    masks = {}
    for name in ("stop", "start", "pause", "alive", "speed", "incline"):
        if name not in c:
            continue
        frame, where = c[name], f"commands.{name}"
        size, puts, taken = len(frame["message"]) // 2, frame.get("put", ()), set()
        if name in ("stop", "start", "pause", "alive") and puts:
            raise Bad(f"{where}: must be the same bytes every time")
        if name in ("speed", "incline") and name not in [p["what"] for p in puts]:
            raise Bad(f"{where}: does not say where the {name} stands")
        if len({p["what"] for p in puts}) != len(puts):
            raise Bad(f"{where}: puts the same number in twice")
        for p in puts:
            if (p["unit"] == "%") != (p["what"] == "incline"):
                raise Bad(f"{where}: {p['what']} cannot be in {p['unit']}")
            places = set(range(p["at"], p["at"] + p["bytes"]))
            if max(places) >= size or places & taken:
                raise Bad(f"{where}: {p['what']} lies outside the message or on top of something else")
            taken |= places
            if p["low"] >= p["high"] or (p["low"] < 0 if p["what"] == "speed" else p["low"] > 0):
                raise Bad(f"{where}: low and high make no sense")
            least, most = (math.floor(p[k] / p.get("scale", 1) + 1e-6) for k in ("low", "high"))
            top = 1 << 8 * p["bytes"] - p.get("signed", False)
            if most >= top or least < (-top if p.get("signed") else 0):
                raise Bad(f"{where}: {p['what']} does not fit into {p['bytes']} bytes")
            if most - least < 5:
                raise Bad(f"{where}: the scale leaves almost nothing to choose from")
        if k := frame.get("checksum"):
            places = set(range(k["at"], k["at"] + CHECKSUMS[k["kind"]][0]))
            if max(places) >= size or places & taken or not k["from"] <= k["to"] < size or places & set(range(k["from"], k["to"] + 1)):
                raise Bad(f"{where}: the checksum lies outside the message or on top of something else")
            taken |= places
        masks[name] = [None if i in taken else b for i, b in enumerate(bytes.fromhex(frame["message"]))]
    names = list(masks)
    for i, a in enumerate(names):  # a Stop that could also be read as a Start or as a speed must never get through
        for b in names[i + 1:]:
            if len(masks[a]) == len(masks[b]) and all(x is None or y is None or x == y for x, y in zip(masks[a], masks[b])):
                if {a, b} == {"speed", "incline"} and c[a] == c[b] and len(c[a]["put"]) == 2:
                    continue  # one message for both together is common
                raise Bad(f"commands: {a} and {b} cannot be told apart")


def print_of(profile):
    """Changes with everything that could change what is sent or read. A passed setup counts for one print only."""
    if profile is None:
        return ""
    if profile.origin == "community":
        return f"c-{profile.hash[:32]}"  # any other text is another profile
    what = {k: profile.data.get(k) for k in ("reads", "control", "abilities", "commands", "quirks", "limits")}
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()[:16]


def hash_of(text):
    """What a profile of a stranger is known by: the SHA-256 of its text exactly as it was sent."""
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def lengths(profile):
    """How long the messages are that this profile would send."""
    return sorted({len(f["message"]) // 2 for f in profile.data.get("commands", {}).values() if isinstance(f, dict)})


def read_community(text, rules):
    """The text of a profile that somebody else wrote and nobody approved. Never trusted: the same rules as for the
    list, and some more."""
    if not isinstance(text, str):
        raise Bad("not a text")
    value = load(text, MAX_PROFILE)
    p = read_profile(value, rules, origin="community")
    if p.kind != "treadmill" or p.speaks == "own":
        raise Bad("only treadmills")
    if not all(len(n.strip()) >= 4 for n in p.match.get("names", ["", ""])):
        raise Bad("match: needs names of at least 4 letters")
    if max(lengths(p), default=0) > 20:
        raise Bad("commands: a message is too long")
    return Profile(value, "community", hash_of(text))


def read_profile(value, rules, local=False, origin=None):
    """A Profile, or Bad. The schema decides about the shape, the lines below about what fits together.
    local: written by the person, for this computer only. origin "community": see read_community."""
    origin = origin or ("local" if local else "list")
    fits(value, rules)
    p, reads, match = Profile(value, origin), value["reads"], value["match"]
    speaks = reads["speaks"]
    given = set(reads) - {"speaks"}
    need = {"ant": {"ant"}, "layout": {"service", "characteristic", "fields"}, "advert": {"fields"}}.get(speaks, set())
    may = {"layout": {"begins", "size"}, "advert": {"begins", "size"}}.get(speaks, set())
    if need - given or given - need - may:
        raise Bad(f"reads: {speaks} takes {', '.join(sorted(need | may)) or 'nothing else'}")
    seen = set()
    for f in reads.get("fields", ()):
        if f["unit"] not in UNITS[f["what"]]:
            raise Bad(f"reads.fields: {f['what']} cannot be in {f['unit']}")
        if f["what"] in seen:
            raise Bad(f"reads.fields: {f['what']} is given twice")
        if f["at"] + f["bytes"] > reads.get("size", 244):
            raise Bad(f"reads.fields: {f['what']} lies outside the message")
        seen.add(f["what"])
    if speaks == "advert" and (seen != {"heart"} or "company" not in match):
        raise Bad("reads: advertisements are read for heart rate only, and need match.company")
    if speaks == "layout" and "names" not in match and not any(len(s) == 36 for s in match.get("services", ())):
        raise Bad("match: an own layout needs a name or the maker's own service to be recognised by")
    if "names" not in match and "company" not in match and "services" not in match:
        raise Bad("match: a length alone says nothing")
    if value["kind"] == "strap" and (speaks not in ("heart", "advert", "ant", "layout") or speaks == "ant" and reads["ant"] != "heart"
                                     or speaks == "layout" and not seen <= {"heart", "cadence"}):
        raise Bad("reads: a strap gives heart rate")
    if value["kind"] == "treadmill" and speaks not in ("ftms", "rsc", "layout", "own"):
        raise Bad("reads: a treadmill gives its speed")
    if value["kind"] == "treadmill" and speaks == "layout" and "speed" not in seen:
        raise Bad("reads.fields: a treadmill needs its speed")
    # Control: only our own code, only a treadmill, only firmware that was named, only recognised closely.
    control, able = value.get("control"), set(value.get("abilities", ()))
    if ("commands" in value) != (control == "commands"):
        raise Bad("control: must be `commands` exactly when commands are described")
    if control and (value["kind"] != "treadmill" or control == "ftms" and speaks != "ftms"):
        raise Bad("control: only for a treadmill, and `ftms` only if it speaks ftms")
    if control and "speed-in-mph" in value.get("quirks", ()):
        raise Bad("control: never for a machine that does not send kilometres")
    if able and (not control or "stop" not in able):
        raise Bad("abilities: only with control, and never without stop")
    if "commands" in value:
        if origin == "list" and value["step"] != "works":
            raise Bad("commands: on the public list only at step works")
        read_commands(value["commands"], reads)
        if able and able != p.abilities_described():
            raise Bad("abilities: must be the ones that commands describe")
    if origin == "community" and value["step"] not in ("heard", "reads"):
        raise Bad("step: what nobody has approved is `heard` or `reads`")
    if origin == "local" and value["step"] != "heard":
        raise Bad("step: a profile on your own computer is always `heard`")
    if value["step"] in ("testing", "works"):
        if not control or "firmware" not in value:
            raise Bad(f"step: {value['step']} needs control and the firmware that was tested")
        if not match.get("services") or not all(len(n.strip()) >= 4 for n in match.get("names", [""])):
            raise Bad(f"step: {value['step']} needs the service and names of at least 4 letters")
    proven = set(value.get("proven", ()))
    if (value["step"] == "works") != bool(proven) or proven and not {"stop", "speed"} <= proven or proven - (able or proven):
        raise Bad("proven: belongs to step works, and holds at least stop and speed")
    if value["step"] in ("reads", "testing", "works") and not value.get("recordings"):
        raise Bad(f"step: {value['step']} needs a recording from a real device")
    return p


# ---------- recognising ----------
def short(uuid):
    """Standard numbers as 4 letters, others in full, both small."""
    u = str(uuid).lower().removeprefix("0x")
    return u[4:8] if u.startswith("0000") and u.endswith("-0000-1000-8000-00805f9b34fb") else u


def suits(profile, advert, services):
    """How closely a device fits: 0 is not at all."""
    m, name = profile.match, str(advert.get("name") or "")
    score = 0
    if "names" in m:
        begins = [len(n) for n in m["names"] if name.lower().startswith(n.lower())]
        if not begins:
            return 0
        score += 100 * max(begins)
    if "length" in m:
        if len(name) != m["length"]:
            return 0
        score += 50
    if "company" in m:
        if m["company"] not in {int(k) for k in advert.get("maker") or {}}:
            return 0
        score += 20
    if "services" in m:
        if not set(m["services"]) <= services:
            return 0
        score += len(m["services"])
    return score


@dataclass(frozen=True)
class Allowed:
    """What a machine may be asked for. Never more than limits.py allows."""
    max_mph: float
    max_incline: float
    speed_step: float
    incline_step: float
    down_only: bool = False


class Book:
    """All profiles the app knows, from its own folder or from the signed list."""
    def __init__(self, folder=FOLDER):
        self.rules = schema(folder)
        self.version = load((Path(folder) / "version.json").read_bytes(), 1000)["version"]
        self.local = {}  # profiles the person wrote, by id
        self.community = {}  # what others added and the person chose to use, by hash
        self.gone = set()    # hashes of such profiles whose control was taken away
        self.taken = {}  # id -> version of the profile whose control was taken away on the quick way
        self.put([load(path.read_bytes(), MAX_PROFILE) for path in files(folder)])

    def put(self, values):
        """One that this app does not understand is left out (a newer app may), and with it all it would allow."""
        self.profiles, self.left_out = {}, []
        for value in values[:MAX_PROFILES]:
            try:
                p = read_profile(value, self.rules)
                if p.id in self.profiles:
                    raise Bad("the same id twice")
                self.profiles[p.id] = p
            except Bad as e:
                self.left_out.append(f"{str(value.get('id') if isinstance(value, dict) else value)[:40]}: {e}")

    def match(self, advert, services=None):
        """The profile that fits most closely, or None. Services found after connecting count as well."""
        have = {short(s) for s in (advert.get("services") or ())} | {short(s) for s in services or ()}
        def best(book):
            found = max(((suits(p, advert, have), -STEP_ORDER[p.step], i) for i, p in book.items()), default=(0,))
            return book[found[2]] if found[0] else None
        if own := best(self.local):  # one's own description comes first
            return own
        ours, theirs = best(self.profiles), best(self.community)
        # Then what the person chose from others, but only as long as we know no better, and never around a withdrawal.
        if theirs and (ours is None or ours.speaks != "own" and self.step(ours) in ("heard", "reads")):
            return theirs
        return ours

    def is_local(self, profile):
        return profile is not None and self.local.get(profile.id) is profile

    def is_community(self, profile):
        return profile is not None and self.community.get(profile.hash) is profile

    @staticmethod
    def print_of(profile):
        return print_of(profile)

    def step(self, profile):
        if self.is_local(profile):
            return profile.step
        if profile.origin == "community":
            return "heard" if self.is_community(profile) and profile.hash not in self.gone else "withdrawn"
        p = self.profiles.get(profile.id)
        return "withdrawn" if p is None or p.version <= self.taken.get(p.id, 0) else p.step

    def may_control(self, profile, firmware, experimental=False):
        """Allowed, or None for reading only. `experimental`: the owner switched it on for this one machine; how far it
        may go before its guided setup is passed is then up to ftms.py. Asks the book again: an old profile gives nothing."""
        experimental, less, proven = experimental is True, {}, {"incline"}
        if profile is None:
            if not experimental:
                return None
        else:
            p = profile if self.is_local(profile) or self.is_community(profile) else self.profiles.get(profile.id) if profile.origin == "list" else None
            if p is None or p.speaks == "own" or self.step(p) == "withdrawn":
                return None
            works = self.step(p) == "works" and isinstance(firmware, str) and firmware in p.data["firmware"]
            if not works and not experimental:
                return None
            less = p.data.get("limits", {})
            proven = proven if experimental else set(p.data["proven"])
        return Allowed(min(limits.HARD_MAX_MPH, less.get("max_mph", 99)),
                       min(limits.HARD_MAX_INCLINE, less.get("max_incline", 99)) if "incline" in proven else 0.0,
                       min(limits.SPEED_STEP, less.get("speed_step", 99)), min(limits.INCLINE_STEP, less.get("incline_step", 99)))


# When two fit equally well, the one that allows less wins.
STEP_ORDER = {"withdrawn": 0, "heard": 1, "reads": 2, "testing": 3, "works": 4}


def files(folder):
    return sorted(p for p in Path(folder).glob("*.json") if p.name not in NOT_PROFILES)


class Shelf:
    """The signed list on this computer. A list counts only with our signature, and never after a newer one."""
    def __init__(self, book, folder, check):
        self.book, self.folder, self.check = book, Path(folder), check
        self.body = None
        saved = self._read("list.json")
        try:
            self._use(saved["body"], saved["signature"])
        except (Bad, KeyError, TypeError):
            pass  # damaged or older than what the app brought along: that one counts
        taken = self._read("taken.json")
        for i, v in taken.items() if isinstance(taken, dict) else ():
            self._take(i, v)

    def _read(self, name):
        try:
            return json.loads((self.folder / name).read_text("utf-8"))
        except (OSError, ValueError, RecursionError):
            return {}

    def _write(self, name, value):
        self.folder.mkdir(parents=True, exist_ok=True)
        side = self.folder / f"{name}.tmp"
        side.write_text(json.dumps(value), "utf-8")
        os.replace(side, self.folder / name)

    def _use(self, body, signature):
        if not isinstance(body, str) or not isinstance(signature, str) or len(body) > MAX_LIST:
            raise Bad("not a list")
        if self.check(body.encode("utf-8", "replace"), signature) is not True:
            raise Bad("the signature is not ours")
        value = load(body, MAX_LIST)
        if not isinstance(value, dict) or value.get("what") != "devices" or not isinstance(value.get("profiles"), list):
            raise Bad("not a list of devices")
        version = value.get("version")
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise Bad("not a list of devices")
        if version < self.book.version:
            raise Bad("this list is older than the one in use")
        if version == self.book.version and self.body not in (None, body):
            raise Bad("another list with the same number is in use")
        if version > self.book.version or self.body is None:
            self.book.put(value["profiles"])
            self.book.version, self.body = version, body

    def offer(self, body, signature):
        """A list from the server or from GitHub. Bad when it is refused; the one in use then stays."""
        self._use(body, signature)
        self._write("list.json", {"body": self.body, "signature": signature})
        return self.book.version

    def _take(self, i, version):
        if isinstance(i, str) and len(i) <= 40 and isinstance(version, int) and not isinstance(version, bool) and len(self.book.taken) < MAX_PROFILES:
            self.book.taken[i] = max(version, self.book.taken.get(i, 0))

    def take_away(self, ids):
        """Control ends for these. Needs no signature, because it can only make things safer. A signed list with a newer
        version of the profile gives it back."""
        for i in ids if isinstance(ids, list) else ():
            if isinstance(i, str) and i in self.book.profiles:
                self._take(i, self.book.profiles[i].version)
        self._write("taken.json", self.book.taken)


# ---------- reading ----------
def whole(d, at, n, signed=False, order="little"):
    if at + n > len(d):
        raise ValueError("short packet")
    return int.from_bytes(d[at:at + n], order, signed=signed)


def read_heart(d):
    wide = whole(d, 0, 1) & 1
    return {"bpm": whole(d, 1, 2 if wide else 1)}


def read_rsc(d):
    flags = whole(d, 0, 1)
    out = {"kmh": whole(d, 1, 2) / 256 * 3.6, "cadence": whole(d, 3, 1)}
    if flags & 2:
        out["meters"] = whole(d, 6 if flags & 1 else 4, 4) / 10
    return out


def read_ant(kind, d):
    """The 8 bytes of an ANT+ page. heart: every page. stride: pages 1 and 2. fitness: pages 16 and 17."""
    if len(d) < 8:
        raise ValueError("short packet")
    if kind == "heart":
        return {"bpm": d[7]}
    page = d[0]
    if kind == "stride" and page in (1, 2):
        out = {"kmh": ((d[4] & 15) + d[5] / 256) * 3.6}
        if page == 2:
            out["cadence"] = (d[3] + (d[4] >> 4) / 16) * 2
        return out
    if kind == "fitness" and page == 16 and whole(d, 4, 2) != 0xFFFF:
        return {"kmh": whole(d, 4, 2) * 0.0036}
    if kind == "fitness" and page == 17 and whole(d, 4, 2) != 0x7FFF:
        return {"incline": whole(d, 4, 2, True) / 100}
    return {}


def read_layout(reads, d):
    if not d.startswith(bytes.fromhex(reads.get("begins", ""))) or len(d) != reads.get("size", len(d)):
        return {}
    return {NAMES[f["what"]]: whole(d, f["at"], f["bytes"], f.get("signed", False), f.get("order", "little"))
            * f.get("scale", 1) * UNITS[f["what"]][f["unit"]] for f in reads["fields"]}


class Reader:
    """Turns messages into readings: kmh, incline, meters, bpm, cadence. Knows no way to send anything."""
    def __init__(self, profile):
        self.profile, reads = profile, profile.reads
        self.speaks = reads["speaks"]
        self.service, self.characteristic = STANDARD.get(self.speaks, (reads.get("service"), reads.get("characteristic")))
        self.listen = [(self.service, self.characteristic)] if self.service else []

    def feed(self, characteristic, value, now=0.0):
        """A reading, or None for a message that is damaged, impossible, or not about the numbers we want."""
        d, reads = bytes(value), self.profile.reads
        try:
            if self.speaks == "advert":
                out = read_layout(reads, d) if characteristic == "advert" else {}
            elif self.speaks == "ant":
                out = read_ant(reads["ant"], d) if characteristic == "ant" else {}
            elif short(characteristic) != self.characteristic:
                return None
            else:
                out = {"ftms": limits.parse_treadmill, "rsc": read_rsc, "heart": read_heart}.get(
                    self.speaks, lambda d: read_layout(reads, d))(d)
        except (ValueError, IndexError):
            return None
        quirks = self.profile.quirks
        if "speed-in-mph" in quirks and "kmh" in out:
            out["kmh"] *= limits.MPH
        if "cadence-in-strides" in quirks and "cadence" in out:
            out["cadence"] *= 2
        for quirk, name in (("no-incline", "incline"), ("no-distance", "meters")):
            if quirk in quirks:
                out.pop(name, None)
        if out.get("bpm") == 0:
            del out["bpm"]  # worn, but nothing found yet
        if not all(POSSIBLE[k][0] <= v <= POSSIBLE[k][1] for k, v in out.items()):
            return None  # one impossible number means that the others cannot be believed either
        return {k: round(v, 3) for k, v in out.items()} or None

    def advert(self, advert):
        """Heart rate straight from an advertisement."""
        data = {int(k): v for k, v in (advert.get("maker") or {}).items()}.get(self.profile.match.get("company"))
        return self.feed("advert", data) if data is not None and self.speaks == "advert" else None


def reader(profile):
    return Reader(profile)


# ---------- recordings ----------
TYPED = {"speed", "incline", "distance", "bpm", "cadence"}
AFTER, BEFORE = 6.0, 1.0   # s around the moment of typing that count


def calm(value, deep=0):
    """Plain, short data without end. What it says is a stranger's word, to be looked at and never followed."""
    if isinstance(value, dict):
        return deep < 7 and len(value) <= 40 and all(isinstance(k, str) and len(k) <= 40 and calm(v, deep + 1) for k, v in value.items())
    if isinstance(value, list):
        return deep < 7 and len(value) <= 400 and all(calm(v, deep + 1) for v in value)
    return value is None or isinstance(value, (bool, int, float)) or isinstance(value, str) and len(value) <= 1100


def read_recording(value):
    """Checks a recording from outside: only the entries we know, all within bounds."""
    def text(v, most):
        return isinstance(v, str) and len(v) <= most and v.isprintable()
    if not isinstance(value, dict) or value.get("what") != "recording" or value.get("format") != 1:
        raise Bad("not a recording")
    if set(value) - {"what", "format", "kind", "maker", "model", "firmware", "units", "from", "name", "services", "company", "about", "characteristics", "typed", "packets", "setup", "errors", "words"}:
        raise Bad("the recording has unknown entries")
    if value.get("kind") not in ("treadmill", "strap", "sensor") or value.get("units") not in ("mi", "km") or value.get("from", "screen") not in ("screen", "app"):
        raise Bad("the recording does not say what it is of")
    if not all(text(value.get(k, ""), 60) for k in ("maker", "model", "firmware", "name")):
        raise Bad("a name in the recording is not right")
    if not isinstance(value.get("services", []), list) or not all(text(s, 36) for s in value.get("services", [])):
        raise Bad("the services are not right")
    value = {"characteristics": {}, "packets": [], "typed": []} | value  # a report may have none: "nothing works at all"
    names, packets, typed = value["characteristics"], value["packets"], value["typed"]
    if not calm(value.get("about", {})) or not isinstance(value.get("setup", []), list) or not calm(value.get("setup", [])):
        raise Bad("what the recording says about the device is not right")
    errors, words = value.get("errors", []), value.get("words", "")
    if not isinstance(errors, list) or len(errors) > 50 or not all(text(e, 300) for e in errors) or not isinstance(words, str) or len(words) > 1000:
        raise Bad("the words in the recording are not right")
    if not isinstance(names, dict) or len(names) > 40 or not all(text(k, 3) and text(v, 80) for k, v in names.items()):
        raise Bad("the characteristics are not right")
    if not isinstance(packets, list) or len(packets) > MAX_PACKETS or not isinstance(typed, list) or len(typed) > 40:
        raise Bad("too many messages, or none")
    last = 0
    try:
        for t, which, data in packets:
            if not last <= limits.number(t) <= 3600 or which not in names or len(bytes.fromhex(data)) > 512:
                raise Bad("a message in the recording is not right")
            last = t
        for row in typed:
            if not 0 <= limits.number(row["at"]) <= 3600 or not text(row["step"], 20) or set(row) - {"at", "step"} - TYPED:
                raise Bad("a typed value is not right")
            for k in TYPED & set(row):
                if not -20 <= limits.number(row[k]) <= 100_000:
                    raise Bad("a typed value is not right")
    except Bad:
        raise
    except (TypeError, ValueError, KeyError):
        raise Bad("the recording is damaged") from None
    return value


def wanted(row, units):
    """What was typed, in our own units."""
    k = limits.MPH if units == "mi" else 1.0
    out = {"kmh": row["speed"] * k} if "speed" in row else {}
    out |= {"meters": row["distance"] * k * 1000} if "distance" in row else {}
    return out | {n: row[t] for t, n in (("incline", "incline"), ("bpm", "bpm"), ("cadence", "cadence")) if t in row}


def tolerance(name, value):
    return {"kmh": max(0.25, value * 0.04), "incline": 0.55, "meters": max(35, value * 0.05), "bpm": max(6, value * 0.06),
            "cadence": max(8, value * 0.06)}[name]


def around(rows, at):
    return [v for t, v in rows if at - BEFORE <= t <= at + AFTER]


MOMENTS = {"slow": "first speed", "middle": "second speed", "quick": "third speed", "incline-low": "first incline", "incline-high": "second incline",
           "distance": "distance", "stop": "stop", "still": "first heart rate", "moving": "second heart rate"}


def in_units(name, value, units):
    """A reading the way the person typed it."""
    if name in ("kmh", "meters"):
        value /= (limits.MPH if units == "mi" else 1) * (1000 if name == "meters" else 1)
    unit = {"kmh": " mph" if units == "mi" else " km/h", "meters": f" {units}", "incline": " %", "bpm": " beats a minute", "cadence": " steps a minute"}[name]
    return f"{round(value, 2 if name == 'meters' else 0 if name in ('bpm', 'cadence') else 1):g}{unit}"


@dataclass
class Replayed:
    agrees: bool
    checked: int
    notes: list
    readings: int


def replay(profile, recording):
    """Plays a recording through the real reader and compares with what the person read from the screen."""
    r, rows, notes, checked, count, wrong = reader(profile), {}, [], 0, 0, False
    names = {k: short(v.split("/")[-1]) for k, v in recording["characteristics"].items()}
    for t, which, data in recording["packets"]:
        if out := r.feed(names[which], bytes.fromhex(data), t):
            count += 1
            for k, v in out.items():
                rows.setdefault(k, []).append((t, v))
    for row in recording["typed"]:
        for name, value in wanted(row, recording["units"]).items():
            what = {"kmh": "speed", "meters": "distance", "bpm": "heart rate"}.get(name, name)
            when = MOMENTS.get(row["step"], f'step "{row["step"]}"')
            heard = around(rows.get(name, []), row["at"])
            if not heard:
                if name in rows and not (name == "kmh" and value == 0):  # many send nothing while the belt stands still
                    wrong = True
                    notes.append(f"At the {when} we heard no {what}.")
                continue
            got = statistics.median(heard)
            checked += value != 0  # a zero that is a zero proves little
            if abs(got - value) > tolerance(name, value):
                wrong = True
                notes.append(f"At the {when} you typed {in_units(name, value, recording['units'])}, but we heard {in_units(name, got, recording['units'])}.")
    main = {"treadmill": "kmh", "strap": "bpm", "sensor": "kmh"}[profile.kind]
    if main not in rows:
        notes.append("We heard nothing that this description can read.")
    different = {round(v[main], 1) for row in recording["typed"] if (v := wanted(row, recording["units"])).get(main)}
    if profile.kind == "treadmill" and len(different) < 2:
        notes.append("Type at least two different speeds from its screen, so that we can be sure.")
    enough = checked > 0 and main in rows and (profile.kind != "treadmill" or len(different) >= 2)
    return Replayed(enough and not wrong, checked, notes[:3], count)


# ---------- proposing ----------
SCALES = (1, 0.1, 0.01, 0.001, 0.5, 0.05, 0.25, 1 / 256)


def find(recording, name):
    """Where in the messages does this number stand? Tries every place, width, order, scale and unit against everything
    that was typed, and gives the layouts that fit, best first."""
    marks = [(row["at"], v[name]) for row in recording["typed"] if name in (v := wanted(row, recording["units"]))]
    marks = [(t, v) for t, v in marks if v or name in ("incline",)]
    if len({round(v, 2) for _, v in marks}) < (3 if name == "kmh" else 2):
        return []  # two points fit far too many places
    what = next(k for k, v in NAMES.items() if v == name)
    groups = {}
    for t, which, data in recording["packets"]:
        d = bytes.fromhex(data)
        groups.setdefault((which, len(d), d[:1]), []).append((t, d))
    out = []
    for (which, size, first), rows in groups.items():
        windows = [[d for d in around(rows, t)] for t, _ in marks]
        if not all(windows) or size > 64:
            continue
        for n in (1, 2, 3):
            for at in range(size - n + 1):
                for order in ("little", "big") if n > 1 else ("little",):
                    for signed in (False, True) if name == "incline" else (False,):
                        got = [statistics.median_low([int.from_bytes(d[at:at + n], order, signed=signed) for d in w]) for w in windows]
                        if len(set(got)) < 2:
                            continue
                        for unit, factor in UNITS[what].items():
                            for scale in SCALES:
                                off = [abs(g * scale * factor - v) / tolerance(name, v) for g, (_, v) in zip(got, marks)]
                                if max(off) <= 1:
                                    field = {"what": what, "at": at, "bytes": n, "signed": signed, "order": order, "scale": round(scale, 8), "unit": unit}
                                    out.append((round(statistics.mean(off), 2), n != 2, scale not in (1, 0.1, 0.01), which, size, first.hex(), field))
    return sorted(out, key=lambda x: x[:3] + (x[3], x[6]["at"]))


def suggest(recording):
    """A first profile from a recording, always as `heard`: a person decides about the rest. (profile or None, notes)"""
    kind, seen = recording["kind"], [short(v.split("/")[-1]) for v in recording["characteristics"].values()]
    slug = "-".join(re.findall(r"[a-z0-9]+", f"{recording.get('maker', '')} {recording.get('model', '')}".lower()))[:40].strip("-")
    name = recording.get("name", "")
    match = {"names": [name[:30]]} if len(name) >= 2 else {}
    draft = {"schema": 1, "id": slug if len(slug) >= 3 else "new-device", "version": 1, "kind": kind,
             "maker": recording.get("maker") or "Unknown", "model": recording.get("model") or "Unknown", "step": "heard",
             "match": match, "reads": {}, "sources": [{"title": "A recording from an owner"}]}
    if recording.get("firmware"):
        draft["firmware"] = [recording["firmware"][:30]]
    rules, notes = schema(), []

    def attempt(reads, extra=None, more=None):
        value = draft | {"reads": reads, "match": match | (more or {})} | (extra or {})
        try:
            p = read_profile(value, rules)
        except Bad as e:
            notes.append(str(e))
            return None
        result = replay(p, recording)
        if not result.agrees:
            notes.extend(result.notes)
        return value if result.agrees else None

    for speaks, (service, characteristic) in STANDARD.items():
        if characteristic in seen and not (kind == "strap" and speaks != "heart" or kind != "strap" and speaks == "heart"):
            for quirks in ({}, {"quirks": ["speed-in-mph"]}, {"quirks": ["no-incline"]}) if speaks == "ftms" else ({},):
                if got := attempt({"speaks": speaks}, quirks, {"services": [service]}):
                    return got, ["It speaks a standard that we know, and the numbers agree."]
    main = "bpm" if kind == "strap" else "kmh"
    for _, _, _, which, size, first, field in find(recording, main)[:20]:
        place = recording["characteristics"][which]
        fields = [field]
        for other in ("incline", "meters") if kind != "strap" else ():
            fields += [f[6] for f in find(recording, other) if f[3:6] == (which, size, first)
                       and not set(range(f[6]["at"], f[6]["at"] + f[6]["bytes"])) & {i for g in fields for i in range(g["at"], g["at"] + g["bytes"])}][:1]
        reads = {"size": size, "fields": fields} | ({"begins": first} if first else {})
        if place == "advert":
            got = attempt({"speaks": "advert"} | reads, more={"company": recording["company"]} if "company" in recording else {})
        else:
            service, characteristic = (short(x) for x in place.split("/"))
            got = attempt({"speaks": "layout", "service": service, "characteristic": characteristic} | reads)
        if got:
            return got, [f"It has its own language. We found the {field['what']} in it, and the numbers agree."]
    return None, list(dict.fromkeys(notes))[:3] or ["We did not find the numbers you typed in what the device sent. Send it anyway: a person will look at it."]


# ---------- checking everything ----------
def check(folder=FOLDER, base=None):
    """(number of profiles, number of recordings, problems). `base`: our own folder with the schema, when `folder`
    comes from a stranger: then their schema is not even looked at."""
    folder, rules, problems, ids, played = Path(folder), schema(base or folder), [], {}, 0
    used = set()
    paths = files(folder)
    if len(paths) > MAX_PROFILES:
        raise Bad("too many files")
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file():
                raise Bad("must be a plain file")
            p = read_profile(load(path.read_bytes(), MAX_PROFILE), rules)
            if p.id != path.stem:
                raise Bad(f"the file must be called {p.id}.json")
            if base and p.step not in ("heard", "reads"):
                was = Path(base) / path.name
                if not was.is_file() or was.read_bytes() != path.read_bytes():
                    raise Bad(f"step: only the owner of the project can set {p.step}. Propose it as heard or reads")
            ids[p.id] = p
            for name in p.data.get("recordings", ()):
                file = folder / "recordings" / name
                used.add(name)
                if file.is_symlink() or not file.is_file():
                    raise Bad(f"the recording {name} is missing")
                recording = read_recording(load(file.read_bytes(), MAX_RECORDING))
                played += 1
                result = replay(p, recording) if p.speaks != "own" else replay(Profile(p.data | {"reads": {"speaks": "ftms"}}), recording)
                if not result.agrees:
                    raise Bad(f"{name} does not agree: {'; '.join(result.notes)[:400]}")
        except (Bad, OSError) as e:
            problems.append(f"{path.name}: {e}")
    for path in sorted((folder / "recordings").glob("*")) if (folder / "recordings").is_dir() else ():
        if path.name not in used:
            problems.append(f"recordings/{path.name}: no profile uses it")
    twins = {}
    for p in ids.values():
        for n in p.match.get("names", ()):
            key = (n.lower(), p.match.get("length"), p.kind, p.speaks, tuple(p.match.get("services", ())))
            if key in twins:
                problems.append(f"{p.id}.json: recognised by the same name as {twins[key]}.json ({n})")
            twins[key] = p.id
    return len(ids), played, problems


def make_list(version, folder=FOLDER):
    """The body of the signed list. Every byte counts for the signature, so it is only ever passed on as it is."""
    count, _, problems = check(folder)
    if problems:
        raise Bad("; ".join(problems))
    values = [{k: v for k, v in load(p.read_bytes(), MAX_PROFILE).items() if k != "$schema"} for p in files(folder)]
    return json.dumps({"what": "devices", "version": version, "profiles": values}, ensure_ascii=False, separators=(",", ":")), count


def public_files():
    """What the public repository gets, as {path under public/devices: bytes}."""
    here = Path(__file__).parent
    out = {f"check/{n}": (here / n).read_bytes() for n in ("profiles.py", "limits.py")}
    for p in [*files(FOLDER), FOLDER / "schema.json", FOLDER / "version.json", *sorted((FOLDER / "recordings").glob("*.json"))]:
        out[p.relative_to(FOLDER).as_posix()] = p.read_bytes()
    return {k: v.replace(b"\r\n", b"\n") for k, v in out.items()}


def main(args):
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]

    def show(value):
        print(json.dumps(value))
    if args[:1] == ["check"] and len(args) <= 3:
        began = time.perf_counter()
        count, played, problems = check(*args[1:])
        if as_json:
            show({"profiles": count, "recordings": played, "problems": problems})
            return bool(problems)
        for p in problems:  # a stranger's text: nothing in it may steer the screen or GitHub's log
            print("  " + p.encode("ascii", "replace").decode().replace("::", ": :").translate({i: "?" for i in range(32)}))
        print(f"{count} profiles, {played} recordings replayed, {len(problems)} problems, {time.perf_counter() - began:.2f} s")
        return bool(problems)
    if args[:1] == ["suggest"] and len(args) == 2:
        value, notes = suggest(read_recording(load(Path(args[1]).read_bytes(), MAX_RECORDING)))
        if as_json:
            show({"profile": value, "notes": notes})
            return value is None
        if value:
            print(json.dumps(value, indent=2))
        print("\n".join(notes), file=sys.stderr)
        return value is None
    if args[:1] == ["replay"] and len(args) == 3:
        p = read_profile(load(Path(args[1]).read_bytes(), MAX_PROFILE), schema())
        got = replay(p, read_recording(load(Path(args[2]).read_bytes(), MAX_RECORDING)))
        show(vars(got)) if as_json else print("Agrees" if got.agrees else "Does not agree", *got.notes, sep="\n  ")
        return not got.agrees
    if args[:1] == ["list"] and len(args) == 3:
        body, count = make_list(int(args[1]))
        Path(args[2]).write_bytes(body.encode())
        print(f"List {args[1]} with {count} profiles: {args[2]}. Now sign it: node game/tools/pack.mjs --sign {args[2]}")
        return False
    if args == ["public"]:
        to = FOLDER.parent.parent / "public" / "devices"
        for name, data in (made := public_files()).items():
            (to / name).parent.mkdir(parents=True, exist_ok=True)
            (to / name).write_bytes(data)
        print(f"{len(made)} files in {to}")
        return False
    print(__doc__)
    return True


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Bad, OSError) as e:
        sys.exit(f"Not possible: {e}")
