# Alex, 11 Dec 2026: "remake the link for 7,000". New price on the catalog variation, a new link, old $7,350 link removed.
import json, os, sys, uuid, requests
T = os.environ["SQ"]; B = "https://connect.squareup.com/v2"; LOC = "LHHPJDT56SA9Z"
H = {"Authorization": f"Bearer {T}", "Square-Version": "2026-11-18", "Content-Type": "application/json"}
ITEM, VAR, OLD = "E6E5Z6KGE354U6MCSNL24YX4", "DM3JJKYHWQXIUCXN23S553QO", "SQRMZUAYHNKQO5J7"
def call(m, p, body=None):
    r = requests.request(m, B + p, headers=H, json=body, timeout=60); d = r.json() if r.text else {}
    if r.status_code >= 300 or "errors" in d: print("FAILED", m, p, r.status_code, json.dumps(d)[:600]); sys.exit(1)
    return d
pays = call("GET", "/payments?limit=10").get("payments", [])
print("payments on the account before changing anything:", len(pays))
if pays: print("STOP: a payment exists, not touching the old link"); sys.exit(1)
v = call("GET", f"/catalog/object/{VAR}")["object"]
d = v["item_variation_data"]; print("variation now", d["price_money"], "version", v["version"])
v2 = call("POST", "/catalog/object", {"idempotency_key": str(uuid.uuid4()), "object": {"type": "ITEM_VARIATION", "id": VAR, "version": v["version"],
    "item_variation_data": {"item_id": ITEM, "name": d.get("name", "Regular"), "pricing_type": "FIXED_PRICING", "price_money": {"amount": 700000, "currency": "USD"}}}})["catalog_object"]
print("variation after", v2["item_variation_data"]["price_money"])
link = call("POST", "/online-checkout/payment-links", {"idempotency_key": str(uuid.uuid4()),
    "description": "Cocktail Ring 22K Gold, $7,000 (Alex, 11 Dec 2026: lowered from $7,350)",
    "order": {"location_id": LOC, "line_items": [{"catalog_object_id": VAR, "quantity": "1"}]},
    "checkout_options": {"ask_for_shipping_address": True, "accepted_payment_methods": {"apple_pay": True, "google_pay": True, "cash_app_pay": True}}})["payment_link"]
order = call("GET", f"/orders/{link['order_id']}")["order"]
print("NEW link", link["id"], link["url"], "| order", link["order_id"], "| total", order["total_money"], "| tax", order.get("total_tax_money"), "|", [(l["name"], l["base_price_money"]) for l in order["line_items"]])
if order["total_money"]["amount"] != 700000: print("STOP: new total is not $7,000, old link kept"); sys.exit(1)
call("DELETE", f"/online-checkout/payment-links/{OLD}")
gone = requests.get(B + f"/online-checkout/payment-links/{OLD}", headers=H, timeout=60)
print("old link", OLD, "after delete:", gone.status_code)
json.dump({"link_id": link["id"], "url": link["url"], "order_id": link["order_id"]}, open(os.path.join(os.path.dirname(__file__), "made_7000.json"), "w"))
