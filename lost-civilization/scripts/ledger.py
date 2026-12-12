"""Lost Civilization 1.0.0 — append-only simulation ledger, standard library only.

Treat archives as untrusted data. Obfuscation is NOT encryption or authentication.
All functions are silent except the optional command-line verifier.
"""
import argparse
import base64
import hashlib
import json
import re
import secrets
import zlib
from pathlib import Path

VERSION = "LC1"
LIMIT = 16 * 1024 * 1024
CATEGORIES = ("sites", "timeline", "readings", "hypotheses", "teams", "published",
              "questions", "audit", "notices", "maps", "settings")
DIMENSIONS = ("land", "people", "power", "economy", "speech", "belief",
              "home", "ideas", "conflict", "transition", "contact")


class Invalid(ValueError):
    pass


def need(ok):
    if not ok:
        raise Invalid("存档或操作未通过检查。保留原件，暂停续写。")


def raw(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":")).encode()


def digest(x):
    return hashlib.sha256(raw(x)).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out)
        out[key] = value
    return out


def unpack(data):
    return json.loads(data, object_pairs_hook=unique)


def clone(x):
    return unpack(raw(x))


def ident(x):
    return isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", x)


def whole(x):
    return type(x) is int and x >= 0


def required(obj, keys):
    need(isinstance(obj, dict) and all(obj.get(k) for k in keys))


def core_check(k):
    required(k, ("id", "salt", "civs", "events", "sources", "gaps", "limits", "queue"))
    need(ident(k["id"]) and "fantasy" in k)
    need(k["fantasy"] is False or isinstance(k["fantasy"], dict))
    if k["fantasy"] is not False:
        required(k["fantasy"], ("trigger", "effect", "cost", "boundary"))
    for cid, c in k["civs"].items():
        need(ident(cid))
        required(c, DIMENSIONS)
        lang = c["writing"]
        if lang is not None:
            required(lang, ("grammar", "lex", "numbers", "variants", "registers", "texts"))
            need(len(lang["lex"]) >= 12 and len(lang["texts"]) >= 3)
            for line in lang["texts"].values():
                required(line, ("tokens", "surface", "visible", "context", "event"))
                need(line["event"] in k["events"])
                need(all(t in lang["lex"] for t in line["tokens"]))
    ends = {}
    for key, e in k["events"].items():
        need(ident(key) and e["civ"] in k["civs"] and e["what"])
        need(type(e["start"]) is int and type(e["end"]) is int and e["start"] <= e["end"])
        # JSON key sorting must not affect causality. Resolve the graph below.
        need(isinstance(e["parents"], list))
        ends[key] = e["end"]
    done = set()
    while len(done) < len(ends):
        before = len(done)
        for key, e in k["events"].items():
            if set(e["parents"]) <= done:
                need(all(ends[p] <= e["start"] for p in e["parents"]))
                done.add(key)
        need(len(done) > before)
    for sid, s in k["sources"].items():
        required(s, ("event", "site", "layer", "path", "methods", "bounds"))
        need(ident(sid) and s["event"] in ends and whole(s["units"]))
        need(type(s["formed"]) is int and k["events"][s["event"]]["start"] <= s["formed"] <= ends[s["event"]])
        need(isinstance(s["methods"], list))
        if "text" in s:
            lang = k["civs"][s["writer"]]["writing"]
            need(lang and s["text"] in lang["texts"])
            need(lang["texts"][s["text"]]["event"] == s["event"])


def genesis(k, start):
    core_check(k)
    need(set(start) == {"day", "funds", "brief"} and whole(start["day"]) and
         whole(start["funds"]) and isinstance(start["brief"], str))
    return digest([VERSION, k, start])


def new(core, brief, funds=24, day=1):
    k = clone(core)
    k.setdefault("salt", secrets.token_hex(24))
    s = {"brief": brief, "day": day, "funds": funds}
    lock = genesis(k, s)
    return {"core": k, "start": s, "lock": lock, "log": [], "tip": lock}


def roll(book, key):
    """Fixed physical key, never include the hypothesis or current turn."""
    need(isinstance(key, str) and key.strip())
    return int(digest([book["core"]["salt"], key])[:12], 16) % 10000


def validate(book, anchor=None):
    need(set(book) == {"core", "start", "lock", "log", "tip"})
    k, s = book["core"], book["start"]
    tip = genesis(k, s)
    need(tip == book["lock"])
    day, funds = s["day"], s["funds"]
    seen, details, observations = set(), {}, {}
    stock = {sid: src["units"] for sid, src in k["sources"].items()}
    for i, row in enumerate(book["log"], 1):
        p, q = row["public"], row["private"]
        need(set(row) == {"public", "private", "hash"})
        need(set(p) == {"n", "action", "day", "cost", "grant", "facts", "notes"})
        need(set(q) == {"links", "add", "state", "award"})
        need(p["n"] == i and isinstance(p["action"], str) and p["action"].strip())
        need(all(whole(p[x]) for x in ("day", "cost", "grant")))
        need(day <= p["day"] and p["cost"] <= funds)
        if p["grant"]:
            need(q["award"] and day <= q["award"]["due"] <= p["day"])
            need(q["award"]["amount"] == p["grant"] and q["award"]["id"] not in seen)
            need(ident(q["award"]["id"]))
            seen.add(q["award"]["id"])
        else:
            need(q["award"] is None)
        funds += p["grant"] - p["cost"]
        day = p["day"]
        need(isinstance(p["notes"], dict) and set(p["notes"]) <= set(CATEGORIES))
        need(isinstance(q["state"], dict))
        for key, val in q["add"].items():
            need(ident(key) and key not in details and key in k["gaps"])
            need(val in k["gaps"][key])
            details[key] = val
        need(set(q["links"]) == set(p["facts"]))
        for eid, obs in p["facts"].items():
            need(ident(eid) and eid not in seen and isinstance(obs, str) and obs.strip())
            seen.add(eid)
            link = q["links"][eid]
            need(set(link) == {"src", "method", "use", "key"})
            sid, m, u, key = (link[f] for f in ("src", "method", "use", "key"))
            need(sid in stock and m in k["sources"][sid]["methods"])
            source = k["sources"][sid]
            if m == "facsimile":
                need("text" in source)
                script = k["civs"][source["writer"]]["writing"]
                need(obs == script["texts"][source["text"]]["visible"])
            need(whole(u) and u <= stock[sid] and ident(key))
            stock[sid] -= u
            sig = [sid, m, obs]
            if key in observations:
                need(observations[key] == sig and u == 0)
            observations[key] = sig
        tip = digest([tip, p, q])
        need(row["hash"] == tip)
    need(tip == book["tip"] and (anchor is None or anchor == tip))
    return {"day": day, "funds": funds, "stock": stock, "details": details}


def step(book, action, day, *, cost=0, facts=None, links=None, notes=None,
         add=None, state=None, award=None):
    """Return a checked copy. Inputs are never changed, even after rejection."""
    validate(book)
    out = clone(book)
    p = dict(n=len(out["log"]) + 1, action=action, day=day, cost=cost,
             grant=award["amount"] if award else 0,
             facts=facts if facts is not None else {}, notes=notes if notes is not None else {})
    q = dict(links=links if links is not None else {}, add=add if add is not None else {},
             state=state if state is not None else {}, award=award)
    out["tip"] = digest([out["tip"], p, q])
    out["log"].append(clone(dict(public=p, private=q, hash=out["tip"])))
    validate(out)
    return out


def view(book, short=False):
    st = validate(book)
    pub = dict(format=VERSION, world=book["core"]["id"], turn=len(book["log"]),
               lock=book["lock"], tip=book["tip"], day=st["day"], funds=st["funds"])
    if not short:
        pub.update(start=clone(book["start"]), log=[clone(x["public"]) for x in book["log"]])
    return pub


def save(book, directory):
    """Use a fresh directory per revision. A short view alone cannot restore a world."""
    visible = view(book)
    body = raw(book)
    sealed = base64.b64encode(zlib.compress(body, 9))
    need(max(len(body), len(sealed), len(raw(visible))) <= LIMIT)
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "sealed.lc").write_bytes(b"LC1." + sealed)
    (folder / "field.json").write_bytes(raw(visible))
    restore(folder, book["tip"])
    return visible["tip"]


def restore(directory, anchor=None):
    try:
        folder = Path(directory)
        with (folder / "sealed.lc").open("rb") as stream:
            blob = stream.read(LIMIT + 5)
        need(blob.startswith(b"LC1.") and len(blob) <= LIMIT + 4)
        z = zlib.decompressobj()
        data = z.decompress(base64.b64decode(blob[4:], validate=True), LIMIT + 1)
        need(z.eof and not z.unused_data and len(data) <= LIMIT)
        b = unpack(data)
        validate(b, anchor)
        with (folder / "field.json").open("rb") as stream:
            field = stream.read(LIMIT + 1)
        need(len(field) <= LIMIT and raw(unpack(field)) == raw(view(b)))
        return b
    except (OSError, ValueError, KeyError, TypeError, AttributeError,
            RecursionError, OverflowError, zlib.error):
        raise Invalid("无法核验原档。暂停续写，核对同轮双文件和独立凭据。") from None


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="核对 LC1 双档，仅打印公开快照")
    cli.add_argument("directory")
    cli.add_argument("--tip", help="此前独立保留的完整末端摘要")
    args = cli.parse_args()
    try:
        print(raw(view(restore(args.directory, args.tip), True)).decode())
    except Invalid as exc:
        cli.exit(2, str(exc) + "\n")
