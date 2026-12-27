#!/usr/bin/env python3
"""probe_cache.py — dated snapshots for external facts.

Cache venue/catalog/price/fee/listing/registry/endpoint facts with
per-kind TTLs. A fresh snapshot is served with fetched/expiry/source
labels; a stale one is a MISS (exit 10, body withheld) unless
--allow-stale, which labels it STALE prominently. Never serve expired
data as current.

TTL defaults: venue/registry 168h, catalog/fee/listing/endpoint 24h,
price 6h (override --ttl-hours). Keys are normalized (lowercase,
whitespace->-, trailing / stripped). Snapshots are not proof:
re-verify live before a money, fee/free, listing, or "cheapest/live"
claim.

Usage:
  probe_cache.py get --kind venue|catalog|price|fee|listing|registry|endpoint --key K [--allow-stale]
  probe_cache.py put --kind K --key KEY --source S [--ttl-hours H] [--file F]
  probe_cache.py list [--kind K] | prune
Exit: 0 fresh/served, 10 miss/stale, 2 usage/IO.
State: --cache PATH or $PROBE_CACHE (default ./.probe-cache.json).
"""
import argparse, json, os, sys, tempfile
from datetime import datetime, timedelta, timezone

DEFAULT = os.environ.get("PROBE_CACHE", ".probe-cache.json")
TTL = {"venue": 168, "registry": 168, "catalog": 24, "fee": 24,
       "listing": 24, "endpoint": 24, "price": 6}
import re
def norm_key(key):
    return re.sub(r"\s+", "-", key.strip().lower()).rstrip("/")

def now():
    return datetime.now(timezone.utc)

def load(path):
    try:
        d = json.load(open(path))
        if not isinstance(d, dict) or not isinstance(d.get("entries"), dict):
            raise ValueError("probe cache has no entries object")
        return d
    except FileNotFoundError:
        return {"version": 1, "entries": {}}
    # corrupt cache fails loudly, never silently resets to empty

def save(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)),
                               prefix=".probe-cache.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=1, sort_keys=True); f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def label(kind, key, e, fresh):
    age_h = (now() - datetime.fromisoformat(e["fetched_at"])).total_seconds() / 3600
    return (f"[snapshot {'FRESH' if fresh else 'STALE'} kind={kind} key={key} "
            f"fetched={e['fetched_at']} expires={e['expires_at']} "
            f"age={age_h:.1f}h source={e['source']}]")

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", default=os.environ.get("PROBE_CACHE", DEFAULT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("get", "put"):
        p = sub.add_parser(name)
        p.add_argument("--kind", required=True, choices=sorted(TTL))
        p.add_argument("--key", required=True)
        if name == "get":
            p.add_argument("--allow-stale", action="store_true")
        else:
            p.add_argument("--source", required=True)
            p.add_argument("--ttl-hours", type=float)
            p.add_argument("--file")
    p = sub.add_parser("list"); p.add_argument("--kind", choices=sorted(TTL))
    sub.add_parser("prune")
    x = ap.parse_args(argv)
    path = os.path.expanduser(x.cache)
    try:
        d = load(path); entries = d["entries"]
        if x.cmd == "put":
            body = open(x.file).read() if x.file else sys.stdin.read()
            if not body.strip():
                print("refusing empty snapshot", file=sys.stderr); return 2
            ttl = x.ttl_hours if x.ttl_hours is not None else TTL[x.kind]
            t = now()
            x.key = norm_key(x.key)
            entries[f"{x.kind}:{x.key}"] = {
                "kind": x.kind, "key": x.key, "body": body,
                "source": x.source, "fetched_at": t.isoformat(),
                "expires_at": (t + timedelta(hours=ttl)).isoformat(),
                "ttl_hours": ttl}
            save(path, d)
            print(label(x.kind, x.key, entries[f"{x.kind}:{x.key}"], True))
            return 0
        if x.cmd == "get":
            e = entries.get(f"{x.kind}:{norm_key(x.key)}") or \
                entries.get(f"{x.kind}:{x.key}")  # pre-normalization entry
            if e is not None:
                x.key = e["key"]
            if e is None:
                print(f"MISS no snapshot kind={x.kind} key={x.key} — probe live")
                return 10
            fresh = datetime.fromisoformat(e["expires_at"]) > now()
            print(label(x.kind, x.key, e, fresh))
            if not fresh and not x.allow_stale:
                print("MISS stale snapshot withheld — re-probe, then put")
                return 10
            print("[not load-bearing: re-verify live before money/"
                  "fee/free/listing claims]")
            sys.stdout.write(e["body"] if e["body"].endswith("\n")
                             else e["body"] + "\n")
            return 0
        if x.cmd == "list":
            for k in sorted(entries):
                e = entries[k]
                if x.kind and e["kind"] != x.kind:
                    continue
                fresh = datetime.fromisoformat(e["expires_at"]) > now()
                print(label(e["kind"], e["key"], e, fresh))
            return 0
        if x.cmd == "prune":
            before = len(entries)
            d["entries"] = {k: e for k, e in entries.items()
                            if datetime.fromisoformat(e["expires_at"]) > now()}
            save(path, d)
            print(json.dumps({"pruned": before - len(d["entries"]),
                              "remaining": len(d["entries"])}))
            return 0
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    return 2

if __name__ == "__main__":
    sys.exit(main())
