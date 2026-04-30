import requests
import json
from lxml import html

# ==============================
# INPUT
# ==============================
product_page_url = "https://www.tacomascrew.com/Product/532-411"

headers = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest"
}

# ==============================
# STEP 1: GET SLUG
# ==============================
slug = product_page_url.rstrip("/").split("/")[-1]

# ==============================
# STEP 2: GET PRODUCT ID + CATEGORY
# ==============================
search_url = "https://www.tacomascrew.com/api/v1/products"
res = requests.get(search_url, headers=headers, params={"query": slug})
data = res.json()

product = data["products"][0]
product_id = product["id"]
category_id = product.get("primaryCategoryId")

# ==============================
# STEP 3: GET FULL PRODUCT DATA
# ==============================
product_url = f"https://www.tacomascrew.com/api/v1/products/{product_id}"

params = {
    "addToRecentlyViewed": "true",
    "applyPersonalization": "true",
    "categoryId": category_id,
    "expand": "documents,specifications,styledproducts,htmlcontent,attributes,crosssells,pricing,relatedproducts,brand",
    "includeAttributes": "IncludeOnProduct,NotFromCategory"
}

res = requests.get(product_url, headers=headers, params=params)
product_data = res.json()
info = product_data.get("product", {})

# ==============================
# BASIC DATA
# ==============================
name = info.get("shortDescription")
product_no = info.get("erpNumber")
pro_img= info.get("productImages", [])
for p in pro_img:
    img_url = p.get("mediumImagePath")

# ==============================
# DESCRIPTION → HTML → LIST
# ==============================
description_html = info.get("htmlContent", "")

desc_list = []
if description_html:
    tree = html.fromstring(f"<div>{description_html}</div>")
    desc_list = [d.strip() for d in tree.xpath("//text()") if d.strip()]

# ==============================
# ITEM SPECIFICATIONS → KEY VALUE LIST
# ==============================
spec_list = []

for attr in info.get("attributeTypes", []):
    key = attr.get("label") or attr.get("name")
    values = attr.get("attributeValues", [])

    for val in values:
        value = val.get("valueDisplay") or val.get("value")

        if key and value:
            spec_list.append({
                "key": key,
                "value": value
            })

# ==============================
# COMPLIANCE / RESTRICTIONS
# ==============================
compliance = []
restrictions = []

for attr in product_data.get("attributes", []):
    name_attr = attr.get("name", "").lower()
    value = attr.get("valueDisplay") or attr.get("value")

    if not value:
        continue

    if "compliance" in name_attr:
        compliance.append(value)

    if "restriction" in name_attr:
        restrictions.append(value)

# ==============================
# INVENTORY
# ==============================
inventory_url = "https://www.tacomascrew.com/api/v1/realtimeinventory"

inv_res = requests.post(
    inventory_url,
    headers=headers,
    json={"productIds": [product_id]}
)

stock = 0
for item in inv_res.json().get("realTimeInventoryResults", []):
    if item.get("productId") == product_id:
        stock = item.get("qtyOnHand", 0)

# ==============================
# PRICE (REALTIME)
# ==============================
price_url = "https://www.tacomascrew.com/api/v1/realtimepricing"

uom = info.get("unitOfMeasure") or "EA"

price_payload = {
    "productPriceParameters": [
        {
            "productId": product_id,
            "unitOfMeasure": uom,
            "qtyOrdered": 1
        }
    ]
}

price_res = requests.post(price_url, headers=headers, json=price_payload)

price = None
for item in price_res.json().get("realTimePricingResults", []):
    if item.get("productId") == product_id:
        price = item.get("unitNetPrice")

# ==============================
# FINAL JSON (KEY VALUE FORMAT)
# ==============================
final_output = [
    {"key": "product_name", "value": name},
    {"key": "product_number", "value": product_no},
    {"key": "image_url", "value": img_url},
    {"key": "description", "value": desc_list},
    {"key": "price", "value": price},
    {"key": "stock", "value": stock},
    {
        "key": "item_specifications",
        "value": spec_list
    },
    {"key": "compliance", "value": compliance},
    {"key": "restrictions", "value": restrictions}
]

# ==============================
# SAVE TO JSON FILE
# ==============================
with open("output.json", "w", encoding="utf-8") as f:
    json.dump(final_output, f, indent=4, ensure_ascii=False)

print("Data saved to output.json")