# Ran once on 11 Dec 2026 and made https://square.link/u/jYaRyPNy. Name, price and location are written below: change them for the next piece.
# Run: SQ=<Square production access token> python3 make_link.py <photo.png>  (token only from the env or the secure box, never in git)
# Create the Cocktail Ring 22K Gold payment link on the MA Square account (Alex, 11 Dec 2026: "make a link for this $7350 cocktail ring 22k gold").
# Shapes read from Square's Python SDK 46.1.0 (API 2026-11-18): catalog/object upsert, catalog/images (multipart "request"+"image_file"),
# online-checkout/payment-links (order + checkout_options). No charge is made by anything here.
import json, os, sys, uuid, requests
TOKEN = os.environ["SQ"]; LOC = "LHHPJDT56SA9Z"; BASE = "https://connect.squareup.com/v2"
H = {"Authorization": f"Bearer {TOKEN}", "Square-Version": "2026-11-18"}
PHOTO = sys.argv[1]
def call(method, path, body=None):
    r = requests.request(method, BASE + path, headers={**H, "Content-Type": "application/json"}, json=body, timeout=60)
    d = r.json()
    if r.status_code >= 300 or "errors" in d: print("FAILED", method, path, r.status_code, json.dumps(d)[:800]); sys.exit(1)
    return d
# 1. catalog item, one variation at $7,350
item = call("POST", "/catalog/object", {"idempotency_key": str(uuid.uuid4()), "object": {
    "type": "ITEM", "id": "#ring", "item_data": {"name": "Cocktail Ring 22K Gold", "variations": [{
        "type": "ITEM_VARIATION", "id": "#ring-var", "item_variation_data": {"item_id": "#ring", "name": "Regular",
        "pricing_type": "FIXED_PRICING", "price_money": {"amount": 735000, "currency": "USD"}}}]}}})["catalog_object"]
item_id = item["id"]; var_id = item["item_data"]["variations"][0]["id"]
print("item", item_id, "variation", var_id, "price", item["item_data"]["variations"][0]["item_variation_data"]["price_money"])
# 2. his photo as the item's primary image (uploaded as-is, no pixel changes)
req = {"idempotency_key": str(uuid.uuid4()), "object_id": item_id, "is_primary": True,
       "image": {"type": "IMAGE", "id": "#ring-img", "image_data": {"name": "Cocktail Ring 22K Gold"}}}
with open(PHOTO, "rb") as fh:
    r = requests.post(BASE + "/catalog/images", headers=H, timeout=120,
        files={"request": (None, json.dumps(req), "application/json; charset=utf-8"), "image_file": ("cocktail-ring-22k.png", fh, "image/png")})
d = r.json()
if r.status_code >= 300 or "errors" in d: print("IMAGE FAILED", r.status_code, json.dumps(d)[:600])
else: print("image", d["image"]["id"], d["image"]["image_data"].get("url"))
# 3. the payment link: order with the catalog line, shipping address asked, wallets on
link = call("POST", "/online-checkout/payment-links", {"idempotency_key": str(uuid.uuid4()),
    "description": "Cocktail Ring 22K Gold, $7,350 (Alex, 11 Dec 2026)",
    "order": {"location_id": LOC, "line_items": [{"catalog_object_id": var_id, "quantity": "1"}]},
    "checkout_options": {"ask_for_shipping_address": True,
        "accepted_payment_methods": {"apple_pay": True, "google_pay": True, "cash_app_pay": True}}})["payment_link"]
print("link", link["id"], link["url"], "| long", link["long_url"], "| order", link["order_id"])
# 4. read back the link and its order total
back = call("GET", f"/online-checkout/payment-links/{link['id']}")["payment_link"]
order = call("GET", f"/orders/{back['order_id']}")["order"]
print("read back:", back["url"], back.get("checkout_options"))
print("order total", order["total_money"], "tax", order.get("total_tax_money"), "lines", [(l["name"], l.get("variation_name"), l["quantity"], l["base_price_money"]) for l in order["line_items"]], "state", order["state"])
json.dump({"item_id": item_id, "variation_id": var_id, "link_id": link["id"], "url": link["url"], "long_url": link["long_url"], "order_id": link["order_id"]}, open(os.path.join(os.path.dirname(__file__), "made.json"), "w"))
