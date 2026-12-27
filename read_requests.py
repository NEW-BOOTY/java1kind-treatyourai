#!/usr/bin/env python3
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Read TreatYourAI reward requests from Cloudflare KV.

Usage: python3 read_requests.py [--json]
Uses the stored custom.cloudflare-deploy credential; no key in this file.
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

ACCOUNT = "6fc16864377491da6e248d6c19c681ff"
NAMESPACE = "feab06a125c3453498d457635d796487"
API = "https://api.cloudflare.com/client/v4"
BASE = f"/accounts/{ACCOUNT}/storage/kv/namespaces/{NAMESPACE}"


def call(path):
    req = urllib.request.Request(API + path, method="GET")
    add_surrogate_to_request(req, "custom.cloudflare-deploy",
                             allowed_hosts=["api.cloudflare.com"])
    with urllib.request.urlopen(req, timeout=30) as resp:
        return read_json_response(resp)


def call_raw(path):
    req = urllib.request.Request(API + path, method="GET")
    add_surrogate_to_request(req, "custom.cloudflare-deploy",
                             allowed_hosts=["api.cloudflare.com"])
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def main():
    keys, cursor = [], None
    while True:
        q = "?prefix=" + urllib.parse.quote("req:") + "&limit=1000"
        if cursor:
            q += "&cursor=" + urllib.parse.quote(cursor)
        page = call(BASE + "/keys" + q)
        keys.extend(k["name"] for k in page.get("result", []))
        cursor = (page.get("result_info") or {}).get("cursor")
        if not cursor:
            break
    records = []
    for key in sorted(keys):
        try:
            records.append(json.loads(call_raw(
                BASE + "/values/" + urllib.parse.quote(key, safe=""))))
        except (urllib.error.HTTPError, json.JSONDecodeError) as exc:
            records.append({"key": key, "error": str(exc)})
    if "--json" in sys.argv:
        print(json.dumps(records, indent=2))
        return
    print(f"{len(records)} TreatYourAI reward request(s)\n")
    for r in records:
        print(f"- [{r.get('received_at', '?')}] {r.get('what', r)}")
        if r.get("for"):
            print(f"  for: {r['for']}")
        if r.get("contact"):
            print(f"  contact: {r['contact']}")
        print(f"  id: {r.get('id', '?')}  status: {r.get('status', '?')}"
              f"  country: {r.get('country')}")


if __name__ == "__main__":
    main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
