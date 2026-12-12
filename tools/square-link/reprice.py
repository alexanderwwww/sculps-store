# Reprice the ring's Square link: new price on the catalog variation, a new link, then the old link removed.
# usage: SQ=<token> python3 reprice.py <price in dollars> <old link id> "<why>" ["<note>"]
# <note> goes on the order line and as the payment note (Square adds it to the payment and the buyer's confirmation email).
# 11 Dec 2026, Alex "remake the link for 7,000": 7000 SQRMZUAYHNKQO5J7. 12 Dec 2026, Alex "can you do it 2000?": 2000 UMUCUJY4NYDOU2Q7,
# then "write in the notes that this is partial payment": 2000 3AUSE5MK56FT7JW7 "..." "Partial payment".
import json, os, sys, uuid, requests
T = os.environ["SQ"]; B = "https://connect.squareup.com/v2"; LOC = "LHHPJDT56SA9Z"
H = {"Authorization": f"Bearer {T}", "Square-Version": "2026-11-18", "Content-Type": "application/json"}
ITEM, VAR = "E6E5Z6KGE354U6MCSNL24YX4", "DM3JJKYHWQXIUCXN23S553QO"
USD, OLD, WHY = int(sys.argv[1]), sys.argv[2], sys.argv[3]; CENTS = USD * 100
NOTE = sys.argv[4] if len(sys.argv) > 4 else None
def call(m, p, body=None):
    r = requests.request(m, B + p, headers=H, json=body, timeout=60); d = r.json() if r.text else {}
    if r.status_code >= 300 or "errors" in d: print("FAILED", m, p, r.status_code, json.dumps(d)[:600]); sys.exit(1)
    return d
pays = call("GET", "/payments?limit=10").get("payments", [])
print("payments on the account before changing anything:", len(pays))
if pays: print("STOP: a payment exists, not touching the old link"); sys.exit(1)
old = call("GET", f"/online-checkout/payment-links/{OLD}")["payment_link"]
old_order = call("GET", f"/orders/{old['order_id']}")["order"]
print("old link", old["id"], old["url"], "| order", old_order["state"], old_order["total_money"], "| tenders", len(old_order.get("tenders", [])))
if old_order.get("tenders") or old_order["state"] != "DRAFT": print("STOP: the old link's order is not an unpaid draft"); sys.exit(1)
v = call("GET", f"/catalog/object/{VAR}")["object"]
d = v["item_variation_data"]; print("variation now", d["price_money"], "version", v["version"])
v2 = call("POST", "/catalog/object", {"idempotency_key": str(uuid.uuid4()), "object": {"type": "ITEM_VARIATION", "id": VAR, "version": v["version"],
    "item_variation_data": {"item_id": ITEM, "name": d.get("name", "Regular"), "pricing_type": "FIXED_PRICING", "price_money": {"amount": CENTS, "currency": "USD"}}}})["catalog_object"]
print("variation after", v2["item_variation_data"]["price_money"])
link = call("POST", "/online-checkout/payment-links", {"idempotency_key": str(uuid.uuid4()),
    "description": f"Cocktail Ring 22K Gold, ${USD:,} ({WHY})",
    "order": {"location_id": LOC, "line_items": [dict({"catalog_object_id": VAR, "quantity": "1"}, **({"note": NOTE} if NOTE else {}))]},
    **({"payment_note": NOTE} if NOTE else {}),
    "checkout_options": {"ask_for_shipping_address": True, "accepted_payment_methods": {"apple_pay": True, "google_pay": True, "cash_app_pay": True}}})["payment_link"]
order = call("GET", f"/orders/{link['order_id']}")["order"]
print("NEW link", link["id"], link["url"], "| order", link["order_id"], "| total", order["total_money"], "| tax", order.get("total_tax_money"), "|", [(l["name"], l["base_price_money"]) for l in order["line_items"]])
if order["total_money"]["amount"] != CENTS: print(f"STOP: new total is not ${USD:,}, old link kept"); sys.exit(1)
if NOTE:
    got = call("GET", f"/online-checkout/payment-links/{link['id']}")["payment_link"].get("payment_note"); lnote = order["line_items"][0].get("note")
    print("payment note:", repr(got), "| line note:", repr(lnote))
    if got != NOTE or lnote != NOTE: print("STOP: the note did not land, old link kept"); sys.exit(1)
call("DELETE", f"/online-checkout/payment-links/{OLD}")
gone = requests.get(B + f"/online-checkout/payment-links/{OLD}", headers=H, timeout=60)
print("old link", OLD, "after delete:", gone.status_code)
json.dump({"link_id": link["id"], "url": link["url"], "order_id": link["order_id"], "usd": USD, "note": NOTE}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"made_{USD}.json"), "w"))
