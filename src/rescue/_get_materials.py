import hashlib
import json
import pathlib
import urllib.request

MAN = pathlib.Path(r"D:\A7R5\a7r5-rea-main\a7r5-rea-main\a7r5-firmware-features\materials\snapshot-repair.json")
OUT = pathlib.Path(r"D:\A7R5\dl\rea-materials")
OUT.mkdir(parents=True, exist_ok=True)

d = json.loads(MAN.read_text(encoding="utf-8"))
ok = bad = 0
for f in d["files"]:
    rel = f["path"]
    url = f["display_url"].replace("https://github.com/", "https://gh-proxy.com/https://github.com/").replace("/blob/", "/raw/")
    dst = OUT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = urllib.request.urlopen(url, timeout=60).read()
        sha1 = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        good = sha1 == f["sha"]
        if good:
            dst.write_bytes(data)
            ok += 1
        else:
            bad += 1
        print(("OK  " if good else "BAD "), rel, len(data), sha1[:12], "expect", f["sha"][:12], flush=True)
    except Exception as exc:
        bad += 1
        print("ERR ", rel, type(exc).__name__, str(exc)[:60], flush=True)
print(f"done ok={ok} bad={bad}")
