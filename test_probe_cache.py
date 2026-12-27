import subprocess, sys

def run(cache, *args, inp=None):
    return subprocess.run([sys.executable, "probe_cache.py",
                           "--cache", str(cache), *args],
                          input=inp, capture_output=True, text=True)

def test_put_get_fresh(tmp_path):
    c = tmp_path / "c.json"
    assert run(c, "put", "--kind", "price", "--key", "Example Key",
               "--source", "test", inp="fact\n").returncode == 0
    r = run(c, "get", "--kind", "price", "--key", "example-key")
    assert r.returncode == 0 and "FRESH" in r.stdout and "fact" in r.stdout

def test_miss(tmp_path):
    r = run(tmp_path / "c.json", "get", "--kind", "venue", "--key", "nope")
    assert r.returncode == 10

def test_stale_withheld(tmp_path):
    c = tmp_path / "c.json"
    run(c, "put", "--kind", "price", "--key", "k", "--source", "t",
        "--ttl-hours", "-1", inp="old\n")
    r = run(c, "get", "--kind", "price", "--key", "k")
    assert r.returncode == 10 and "old" not in r.stdout
    r = run(c, "get", "--kind", "price", "--key", "k", "--allow-stale")
    assert r.returncode == 0 and "STALE" in r.stdout
