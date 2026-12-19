# Read-only check of the Square account behind the ring link (12 Dec 2026, Alex: "check the account if the links is possible to work").
import json, os, requests
T = os.environ["SQ"]; B = "https://connect.squareup.com/v2"; LOC = "LHHPJDT56SA9Z"
H = {"Authorization": f"Bearer {T}", "Square-Version": "2026-11-18"}
def get(p):
    r = requests.get(B + p, headers=H, timeout=60)
    try: d = r.json()
    except Exception: d = {"raw": r.text[:300]}
    return r.status_code, d
s, d = get("/merchants/me"); m = d.get("merchant", {})
print("merchant:", s, {k: m.get(k) for k in ("business_name", "country", "status", "currency", "main_location_id", "created_at")})
s, d = get(f"/locations/{LOC}"); l = d.get("location", {})
print("location:", s, {k: l.get(k) for k in ("name", "status", "capabilities", "mcc", "country", "currency", "type", "website_url", "business_email", "instagram_username")})
s, d = get("/bank-accounts"); print("bank accounts:", s, [{k: b.get(k) for k in ("status", "creditable", "debitable", "country", "currency", "account_type", "location_id")} for b in d.get("bank_accounts", [])])
s, d = get("/payments?begin_time=2026-12-01T00:00:00Z&limit=100"); P = d.get("payments", [])
print("payments since 1 Dec (all statuses):", s, len(P), [(p.get("status"), p.get("amount_money"), (p.get("card_details") or {}).get("status"), (p.get("card_details") or {}).get("errors")) for p in P][:10])
s, d = get("/online-checkout/payment-links"); L = d.get("payment_links", [])
print("payment links on the account:", s, [(x["id"], x["url"], x.get("payment_note")) for x in L])
for x in L:
    s2, o = get(f"/orders/{x['order_id']}"); o = o.get("order", {})
    print("   order", x["order_id"], o.get("state"), o.get("total_money"), "tenders", len(o.get("tenders", [])), [(li.get("name"), li.get("note")) for li in o.get("line_items", [])])
s, d = get("/online-checkout/merchant-settings"); print("checkout merchant settings:", s, json.dumps(d)[:700])
s, d = get(f"/online-checkout/location-settings/{LOC}"); print("checkout location settings:", s, json.dumps(d)[:500])
s, d = get("/payouts?limit=20"); print("payouts:", s, len(d.get("payouts", [])), [(p.get("status"), p.get("amount_money")) for p in d.get("payouts", [])][:5])
s, d = get("/disputes"); print("disputes:", s, len(d.get("disputes", [])))
