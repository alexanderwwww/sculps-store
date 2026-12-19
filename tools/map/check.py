#!/usr/bin/env python3
"""Compile-check a Pine script with TradingView's own compiler (the endpoint the Pine Editor linter uses).

    python3 tools/map/check.py tools/map/map.pine

Sends ONLY the Pine source, as user "Guest". Exit code 0 = compiles, 1 = errors, 2 = could not reach the compiler.
"""
import json, sys, uuid, urllib.request

URL = ("https://pine-facade.tradingview.com/pine-facade/translate_light"
       "?user_name=Guest&pine_id=00000000-0000-0000-0000-000000000000")


def compile_pine(source: str) -> dict:
    boundary = "----map" + uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"source\"\r\n\r\n{source}\r\n--{boundary}--\r\n").encode("utf-8")
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Origin": "https://www.tradingview.com",
        "Referer": "https://www.tradingview.com/",
        "User-Agent": "Mozilla/5.0",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def fmt(item: dict) -> str:
    msg = item.get("message", "")
    for k, v in (item.get("ctx") or {}).items():
        msg = msg.replace("{" + k + "}", str(v))
    s = item.get("start", {})
    return f"line {s.get('line')}, col {s.get('column')}: {msg} ({item.get('code', '')})"


def main() -> int:
    path = sys.argv[1]
    source = open(path, encoding="utf-8").read()
    lines = source.split("\n")
    try:
        res = compile_pine(source)
    except Exception as e:  # network, HTTP, JSON
        print(f"COULD NOT REACH THE COMPILER: {e}")
        return 2
    if not res.get("success"):
        print("COMPILER REFUSED THE REQUEST:", json.dumps(res)[:500])
        return 2
    result = res.get("result", {})
    errors, warnings = result.get("errors2", []) or result.get("errors", []), result.get("warnings2", []) or result.get("warnings", [])
    for label, items in (("ERROR", errors), ("WARNING", warnings)):
        for it in items:
            print(f"{label}: {fmt(it)}")
            ln = (it.get("start") or {}).get("line")
            if ln and 0 < ln <= len(lines):
                print("    | " + lines[ln - 1].rstrip())
    if errors:
        print(f"DOES NOT COMPILE: {len(errors)} error(s), {len(warnings)} warning(s)  [{path}]")
        return 1
    print(f"COMPILES on TradingView's compiler: 0 errors, {len(warnings)} warning(s)  [{path}, {len(lines)} lines]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
