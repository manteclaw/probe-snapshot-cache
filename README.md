# probe-snapshot-cache

Dated snapshot cache for external facts (venue/catalog/price/fee/
listing/registry/endpoint): per-kind TTLs, fresh snapshots served with
fetched/expiry/source labels, stale ones are a miss with the body
withheld unless explicitly allowed and labelled STALE.

For agent/dashboard builders who re-probe the same endpoints and risk
serving expired facts as current.

## Usage

```sh
echo "$FACTS" | python3 probe_cache.py put --kind price --key example --source "api.example.com"
python3 probe_cache.py get --kind price --key example   # exit 0 fresh, 10 miss/stale
python3 probe_cache.py get --kind price --key example --allow-stale
python3 probe_cache.py list [--kind price]
python3 probe_cache.py prune
```

State file: `--cache PATH` or `$PROBE_CACHE`
(default `./.probe-cache.json`). Ship/use an empty cache; snapshots are
yours to fill.

TTL defaults: venue/registry 168h, catalog/fee/listing/endpoint 24h,
price 6h (`--ttl-hours` overrides). Keys are normalized so variants hit
the same snapshot.

## Discipline

Never serve expired data as current. Snapshots are not proof —
re-verify live before a money, fee/free, listing, or "cheapest/live"
claim. A corrupt cache fails loudly; it never silently resets.

## Tests

```sh
python3 -m pytest test_probe_cache.py
```

Python 3 standard library only.
