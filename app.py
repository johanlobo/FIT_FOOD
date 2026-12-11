import csv
import hashlib
import io
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from flask import Flask, Response, jsonify, redirect, render_template_string, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("FITFOOD_SECRET_KEY", "fitfood-vtu-77-dev-secret-key")

DATA_DIR = Path(os.environ.get("FITFOOD_DATA_DIR", Path(__file__).resolve().parent / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "fitfood_db.json"

MAX_PANTRY_ITEMS = 50
WASTE_REASONS = ["Bought Too Much", "Cooked Too Much", "Forgot It", "Spoiled Early"]
WASTE_REASON_TIPS = {
    "Bought Too Much": 'Use the "Before You Shop" checker before grocery runs and buy smaller 3-day batches.',
    "Cooked Too Much": "Halve batch sizes for staples like rice and dal, or freeze extra portions right after cooking.",
    "Forgot It": "Turn on Alerts and move older items to the front of your fridge so they stay visible.",
    "Spoiled Early": "Keep dairy off fridge doors and store leafy greens in a paper-towel-lined airtight box.",
}

QUICK_FOODS = [
    {"name": "Milk", "icon": "🥛", "category": "Milk & Liquid Dairy", "location": "Fridge", "days": 4},
    {"name": "Curd / Dahi", "icon": "🥣", "category": "Curd / Yogurt / Cream", "location": "Fridge", "days": 4},
    {"name": "Paneer", "icon": "🧈", "category": "Paneer / Cheese / Tofu", "location": "Fridge", "days": 5},
    {"name": "Bread", "icon": "🍞", "category": "Bread & Bakery", "location": "Pantry", "days": 3},
    {"name": "Eggs", "icon": "🥚", "category": "Eggs", "location": "Fridge", "days": 10},
    {"name": "Chicken", "icon": "🍗", "category": "Raw Meat / Chicken / Fish", "location": "Freezer", "days": 3},
    {"name": "Spinach", "icon": "🥬", "category": "Leafy Greens", "location": "Fridge", "days": 2},
    {"name": "Tomato", "icon": "🍅", "category": "Fresh Vegetables", "location": "Fridge", "days": 4},
    {"name": "Onion", "icon": "🧅", "category": "Root Vegetables", "location": "Pantry", "days": 14},
    {"name": "Potato", "icon": "🥔", "category": "Root Vegetables", "location": "Pantry", "days": 14},
    {"name": "Ginger-Garlic Paste", "icon": "🧄", "category": "Pastes & Chutneys", "location": "Fridge", "days": 10},
    {"name": "Chocolates", "icon": "🍫", "category": "Chocolates & Mithai", "location": "Pantry", "days": 14},
]

HOUSEHOLD_CATALOG = [
    {
        "group": "Vegetables & Greens",
        "items": [
            {"name": "Onion", "icon": "🧅", "category": "Root Vegetables", "location": "Pantry", "days": 14},
            {"name": "Potato", "icon": "🥔", "category": "Root Vegetables", "location": "Pantry", "days": 14},
            {"name": "Tomato", "icon": "🍅", "category": "Fresh Vegetables", "location": "Fridge", "days": 4},
            {"name": "Spinach (Palak)", "icon": "🥬", "category": "Leafy Greens", "location": "Fridge", "days": 2},
            {"name": "Carrot", "icon": "🥕", "category": "Root Vegetables", "location": "Fridge", "days": 7},
            {"name": "Coriander (Dhania)", "icon": "🌿", "category": "Leafy Greens", "location": "Fridge", "days": 3},
            {"name": "Green Chilli", "icon": "🌶️", "category": "Fresh Vegetables", "location": "Fridge", "days": 7},
            {"name": "Garlic", "icon": "🧄", "category": "Root Vegetables", "location": "Pantry", "days": 14},
            {"name": "Ginger", "icon": "🫚", "category": "Root Vegetables", "location": "Fridge", "days": 10},
            {"name": "Brinjal", "icon": "🍆", "category": "Fresh Vegetables", "location": "Fridge", "days": 5},
            {"name": "Capsicum", "icon": "🫑", "category": "Fresh Vegetables", "location": "Fridge", "days": 5},
            {"name": "Cucumber", "icon": "🥒", "category": "Fresh Vegetables", "location": "Fridge", "days": 5},
            {"name": "Cauliflower", "icon": "🥦", "category": "Fresh Vegetables", "location": "Fridge", "days": 5},
            {"name": "Green Peas", "icon": "🫛", "category": "Fresh Vegetables", "location": "Freezer", "days": 14},
            {"name": "Sweet Corn", "icon": "🌽", "category": "Fresh Vegetables", "location": "Fridge", "days": 4},
            {"name": "Lemon", "icon": "🍋", "category": "Fresh Fruits", "location": "Fridge", "days": 10},
            {"name": "Mushroom", "icon": "🍄", "category": "Fresh Vegetables", "location": "Fridge", "days": 3},
        ],
    },
    {
        "group": "Dairy & Creams",
        "items": [
            {"name": "Milk", "icon": "🥛", "category": "Milk & Liquid Dairy", "location": "Fridge", "days": 4},
            {"name": "Curd / Dahi", "icon": "🥣", "category": "Curd / Yogurt / Cream", "location": "Fridge", "days": 4},
            {"name": "Paneer", "icon": "🧀", "category": "Paneer / Cheese / Tofu", "location": "Fridge", "days": 5},
            {"name": "Butter", "icon": "🧈", "category": "Butter / Ghee", "location": "Fridge", "days": 14},
            {"name": "Fresh Cream / Malai", "icon": "🍦", "category": "Curd / Yogurt / Cream", "location": "Fridge", "days": 3},
            {"name": "Ghee", "icon": "🍯", "category": "Butter / Ghee", "location": "Pantry", "days": 30},
            {"name": "Cheese", "icon": "🧀", "category": "Paneer / Cheese / Tofu", "location": "Fridge", "days": 14},
        ],
    },
    {
        "group": "Pastes, Sauces & Condiments",
        "items": [
            {"name": "Ginger-Garlic Paste", "icon": "🧄", "category": "Pastes & Chutneys", "location": "Fridge", "days": 10},
            {"name": "Tomato Puree", "icon": "🍅", "category": "Pastes & Chutneys", "location": "Fridge", "days": 7},
            {"name": "Tamarind Paste", "icon": "🥫", "category": "Pastes & Chutneys", "location": "Fridge", "days": 14},
            {"name": "Green Chutney", "icon": "🥣", "category": "Pastes & Chutneys", "location": "Fridge", "days": 3},
            {"name": "Coconut Chutney", "icon": "🥥", "category": "Pastes & Chutneys", "location": "Fridge", "days": 2},
            {"name": "Pickle (Achar)", "icon": "🫙", "category": "Pickles & Sauces", "location": "Pantry", "days": 30},
            {"name": "Mayonnaise / Spread", "icon": "🥫", "category": "Pickles & Sauces", "location": "Fridge", "days": 14},
        ],
    },
    {
        "group": "Veg Staples, Breads & Leftovers",
        "items": [
            {"name": "Bread", "icon": "🍞", "category": "Bread & Bakery", "location": "Pantry", "days": 3},
            {"name": "Roti / Chapati", "icon": "🫓", "category": "Cooked Rice / Grains", "location": "Fridge", "days": 2},
            {"name": "Cooked Rice", "icon": "🍚", "category": "Cooked Rice / Grains", "location": "Fridge", "days": 2},
            {"name": "Idli / Dosa Batter", "icon": "🥣", "category": "Idli / Dosa Batter", "location": "Fridge", "days": 4},
            {"name": "Cooked Dal / Curry", "icon": "🍲", "category": "Cooked Veg / Dal / Sabzi", "location": "Fridge", "days": 2},
            {"name": "Meal Box", "icon": "🍱", "category": "Cooked Veg / Dal / Sabzi", "location": "Fridge", "days": 2},
            {"name": "Tofu / Soya", "icon": "🧆", "category": "Paneer / Cheese / Tofu", "location": "Fridge", "days": 5},
        ],
    },
    {
        "group": "Non-Veg",
        "items": [
            {"name": "Chicken", "icon": "🍗", "category": "Raw Meat / Chicken / Fish", "location": "Freezer", "days": 3},
            {"name": "Eggs", "icon": "🥚", "category": "Eggs", "location": "Fridge", "days": 10},
            {"name": "Fish", "icon": "🐟", "category": "Raw Meat / Chicken / Fish", "location": "Freezer", "days": 2},
            {"name": "Mutton", "icon": "🥩", "category": "Raw Meat / Chicken / Fish", "location": "Freezer", "days": 3},
            {"name": "Prawns", "icon": "🦐", "category": "Raw Meat / Chicken / Fish", "location": "Freezer", "days": 2},
        ],
    },
    {
        "group": "Fruits & Sweets",
        "items": [
            {"name": "Apple", "icon": "🍎", "category": "Fresh Fruits", "location": "Fridge", "days": 9},
            {"name": "Banana", "icon": "🍌", "category": "Fresh Fruits", "location": "Counter", "days": 3},
            {"name": "Mango", "icon": "🥭", "category": "Fresh Fruits", "location": "Counter", "days": 4},
            {"name": "Grapes", "icon": "🍇", "category": "Fresh Fruits", "location": "Fridge", "days": 5},
            {"name": "Pomegranate", "icon": "🍎", "category": "Fresh Fruits", "location": "Fridge", "days": 10},
            {"name": "Chocolates", "icon": "🍫", "category": "Chocolates & Mithai", "location": "Pantry", "days": 14},
            {"name": "Mithai / Sweets", "icon": "🍮", "category": "Chocolates & Mithai", "location": "Fridge", "days": 4},
        ],
    },
]

CATEGORIES = [
    "Cooked Non-Veg / Stew / Curry",
    "Cooked Veg / Dal / Sabzi",
    "Raw Meat / Chicken / Fish",
    "Eggs",
    "Leafy Greens",
    "Root Vegetables",
    "Fresh Vegetables",
    "Fresh Fruits",
    "Milk & Liquid Dairy",
    "Curd / Yogurt / Cream",
    "Paneer / Cheese / Tofu",
    "Butter / Ghee",
    "Bread & Bakery",
    "Cooked Rice / Grains",
    "Idli / Dosa Batter",
    "Pastes & Chutneys",
    "Pickles & Sauces",
    "Chocolates & Mithai",
    "Packaged Snacks",
    "Beverages & Juices",
]


def today_str() -> str:
    return date.today().isoformat()


def add_days_str(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def get_days_left(expiry_str: str) -> int:
    try:
        exp = date.fromisoformat(str(expiry_str)[:10])
        return (exp - date.today()).days
    except ValueError:
        return 0


def format_days_label(days: int) -> str:
    if days < 0:
        abs_d = abs(days)
        return f"Expired {abs_d} {'day' if abs_d == 1 else 'days'} ago"
    if days == 0:
        return "Expires today"
    return f"{days} {'day' if days == 1 else 'days'} left"


def hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def default_user_state() -> Dict[str, Any]:
    return {
        "items": [],
        "history": [],
        "notifLog": [],
        "notificationsEnabled": False,
        "slots": ["09:00", "14:00", "19:00"],
        "sentSlotsToday": {},
    }


def load_db() -> Dict[str, Any]:
    if not DB_FILE.exists():
        return {"users": {}, "states": {}}
    try:
        with DB_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"users": {}, "states": {}}
        data.setdefault("users", {})
        data.setdefault("states", {})
        return data
    except Exception:
        return {"users": {}, "states": {}}


def save_db(data: Dict[str, Any]) -> None:
    tmp_file = DB_FILE.with_suffix(".tmp")
    with tmp_file.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_file, DB_FILE)


def get_current_user() -> Optional[Dict[str, str]]:
    email = session.get("user_email")
    if not email:
        return None
    db = load_db()
    user = db["users"].get(email)
    if not user:
        return None
    return {"email": email, "name": user.get("name", email.split("@")[0])}


def get_category_suggestion(category: str, name: str) -> Dict[str, str]:
    templates = {
        "Cooked Non-Veg / Stew / Curry": (
            f"Reheat or Freeze {name}",
            f"Bring {name} to a thorough boil and serve with rice, roti, or toasted bread, or portion into an airtight container and freeze to extend shelf life.",
        ),
        "Cooked Veg / Dal / Sabzi": (
            f"Repurpose {name}",
            f"Reheat {name} thoroughly for lunch, or use it as a filling for parathas, wraps, or rice bowls.",
        ),
        "Raw Meat / Chicken / Fish": (
            f"Cook or Freeze {name}",
            f"Marinate and cook {name} today, or move it immediately to the freezer in a sealed bag if you won't use it within 24 hours.",
        ),
        "Eggs": (
            f"Use {name} Quickly",
            f"Hard-boil {name} for grab-and-go snacks, or whisk into an omelette, bhurji, or baked dish.",
        ),
        "Leafy Greens": (
            f"Preserve or Saute {name}",
            f"Saute {name} with garlic for a quick side dish, blend into a soup/puree, or blanch for 60 seconds and freeze.",
        ),
        "Root Vegetables": (
            f"Roast or Batch-Cook {name}",
            f"Cube and roast {name}, or dice and freeze for upcoming curries, soups, and stir-fries.",
        ),
        "Fresh Vegetables": (
            f"Stir-Fry or Soup with {name}",
            f"Chop {name} for a quick stir-fry, sabzi, or roast, or prep and freeze in portioned bags.",
        ),
        "Fresh Fruits": (
            f"Smoothie or Freeze {name}",
            f"Eat {name} fresh today, blend into a smoothie, or slice and freeze for future shakes.",
        ),
        "Milk & Liquid Dairy": (
            f"Boil or Culture {name}",
            f"Boil {name} to extend freshness by 1 to 2 days, set into homemade curd/dahi, or use in tea, coffee, or porridge.",
        ),
        "Curd / Yogurt / Cream": (
            f"Use {name} in Drinks or Marinades",
            f"Whisk {name} into buttermilk/lassi, raita, or a marinade for curries and grills.",
        ),
        "Paneer / Cheese / Tofu": (
            f"Grill or Freeze {name}",
            f"Pan-sear {name} with spices for wraps or curries, or submerge fresh paneer in water (or freeze grated cheese) to keep it fresh.",
        ),
        "Butter / Ghee": (
            f"Store {name} Airtight",
            f"Keep {name} tightly sealed away from moisture and direct sunlight, or refrigerate butter to prevent rancidity.",
        ),
        "Bread & Bakery": (
            f"Toast or Freeze {name}",
            f"Freeze remaining slices of {name} (toast straight from frozen), or cube and bake into crisp croutons or breadcrumbs.",
        ),
        "Cooked Rice / Grains": (
            f"Fried Rice or Cutlets with {name}",
            f"Toss {name} in a hot pan with basic spices for quick fried rice/pulao, or bind into crispy tikkis.",
        ),
        "Idli / Dosa Batter": (
            f"Make Uttapam or Paniyaram with {name}",
            f"Use tangy {name} right away for crisp dosas, uttapam, or paniyaram.",
        ),
        "Pastes & Chutneys": (
            f"Freeze {name} in Cubes",
            f"Spoon remaining {name} into an ice-cube tray and freeze, then pop out one cube whenever cooking.",
        ),
        "Pickles & Sauces": (
            f"Check Seal on {name}",
            f"Use a clean, dry spoon for {name} and refrigerate after opening to prevent spoilage.",
        ),
        "Chocolates & Mithai": (
            f"Chill or Melt {name}",
            f"Refrigerate {name} to preserve texture, or melt into warm milk or drizzle over desserts.",
        ),
        "Packaged Snacks": (
            f"Reseal {name} Airtight",
            f"Transfer {name} to an airtight jar to keep it crisp and consume before the best-before date.",
        ),
        "Beverages & Juices": (
            f"Chill or Freeze {name}",
            f"Keep {name} refrigerated and finish within 2 to 3 days of opening, or freeze in popsicle moulds.",
        ),
    }
    title, desc = templates.get(
        category,
        (
            f"Use {name} Before Expiry",
            f"Keep {name} properly sealed and plan to use it before its expiry date.",
        ),
    )
    return {"title": title, "desc": desc}


def get_culinary_tags(item: Dict[str, Any]) -> set:
    name = str(item.get("name", "")).lower()
    cat = str(item.get("category", "")).lower()
    tags = set()

    if re.search(r"\b(chocolate|cocoa|brownie|fudge|nutella|mithai|gulab|laddu|barfi|halwa|jalebi|kheer|cake|pastry|cookie|sweet|jam|honey|ice cream)\b", name) or "chocolate" in cat or "mithai" in cat:
        tags.add("sweet")
        if re.search(r"chocolate|cocoa|nutella", name):
            tags.add("chocolate")
    if re.search(r"\b(chicken|mutton|lamb|beef|pork|keema|sausage|bacon|meat)\b", name):
        tags.update(["savory", "meat", "chicken"])
    if re.search(r"\b(fish|prawn|shrimp|seafood|crab|tuna|salmon)\b", name):
        tags.update(["savory", "fish"])
    if re.search(r"\b(egg|eggs|omelette)\b", name) or cat == "eggs":
        tags.update(["savory", "egg"])
    if re.search(r"\b(noodle|noodles|maggi|ramen|hakka|chowmein|pasta|macaroni|spaghetti|vermicelli)\b", name):
        tags.update(["savory", "noodles"])
    if re.search(r"\b(paneer|tofu|cheese|mozzarella|cheddar)\b", name) or "paneer" in cat:
        tags.update(["savory", "paneer_cheese"])
        if re.search(r"paneer|tofu", name):
            tags.add("paneer")
        if re.search(r"cheese|mozzarella|cheddar", name):
            tags.add("cheese")
    if re.search(r"\b(spinach|palak|methi|coriander|cilantro|mint|pudina|lettuce|cabbage|greens|kale|curry leaves)\b", name) or "leafy" in cat:
        tags.update(["savory", "greens", "veg"])
    if re.search(r"\b(tomato|onion|potato|carrot|capsicum|bell pepper|beans|peas|cauliflower|broccoli|okra|bhindi|brinjal|zucchini|cucumber|mushroom|corn|garlic|ginger|chilli|vegetable|sabzi)\b", name) or "vegetable" in cat:
        tags.update(["savory", "veg"])
    if re.search(r"\b(rice|pulao|biryani|khichdi)\b", name) or "rice" in cat:
        tags.update(["savory", "rice"])
    if re.search(r"\b(bread|pav|bun|toast|roti|chapati|paratha|naan|wrap|tortilla)\b", name) or "bread" in cat:
        tags.add("bread_roti")
        if re.search(r"roti|chapati|paratha|naan", name):
            tags.add("roti")
        if re.search(r"bread|pav|bun|toast", name):
            tags.add("bread")
    if re.search(r"\b(dal|lentil|rajma|chole|sambar|stew|curry|gravy)\b", name) or "cooked veg" in cat or "cooked non-veg" in cat:
        tags.add("savory")
        if "cooked non-veg" in cat or re.search(r"chicken|mutton|fish", name):
            tags.add("cooked_meat")
        else:
            tags.add("cooked_veg")
    if re.search(r"\b(idli|dosa|batter|uttapam)\b", name) or "batter" in cat:
        tags.update(["savory", "batter"])
    if "milk" in name or "milk" in cat:
        tags.add("milk")
    if re.search(r"\b(curd|dahi|yogurt|yoghurt|buttermilk|lassi|cream|malai)\b", name) or "curd" in cat:
        tags.add("curd_cream")
        if re.search(r"curd|dahi|yogurt|yoghurt", name):
            tags.add("curd")
        if re.search(r"cream|malai", name):
            tags.add("cream")
    if re.search(r"\b(butter|ghee)\b", name) or "butter" in cat:
        tags.add("butter_ghee")
    if re.search(r"\b(apple|banana|mango|berry|berries|strawberry|grape|orange|papaya|watermelon|pineapple|pomegranate|fruit)\b", name) or "fruits" in cat:
        tags.add("fruit")
    if re.search(r"\b(paste|chutney|sauce|soy|ketchup|mayo|pickle|pesto|masala)\b", name) or "pastes" in cat or "pickles" in cat:
        tags.update(["savory", "condiment"])
    if re.search(r"\b(juice|smoothie|soda|cola|tea|coffee)\b", name) or "beverages" in cat:
        tags.add("beverage")
    if not tags:
        tags.add("snack" if "snacks" in cat else "savory")
    return tags


def generate_rescue_plan(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not items:
        return []
    sorted_items = sorted(items, key=lambda x: get_days_left(x.get("expiry", today_str())))
    urgent = [i for i in sorted_items if get_days_left(i.get("expiry", today_str())) <= 4]
    candidates = [i for i in sorted_items if get_days_left(i.get("expiry", today_str())) <= 7] if len(urgent) >= 2 else sorted_items

    pool = [{"item": i, "tags": get_culinary_tags(i)} for i in candidates]
    meals: List[Dict[str, Any]] = []

    def take(entries: List[Dict[str, Any]]) -> None:
        nonlocal pool
        ids = {e["item"]["id"] for e in entries}
        pool = [e for e in pool if e["item"]["id"] not in ids]

    while len(pool) >= 2:
        matched = False
        noodle = next((p for p in pool if "noodles" in p["tags"]), None)
        chicken = next((p for p in pool if "chicken" in p["tags"] and "sweet" not in p["tags"]), None)
        if noodle and chicken:
            extras = [p for p in pool if p["item"]["id"] not in (noodle["item"]["id"], chicken["item"]["id"]) and ("veg" in p["tags"] or "greens" in p["tags"] or "condiment" in p["tags"] or "egg" in p["tags"]) and "sweet" not in p["tags"] and "fish" not in p["tags"]][:2]
            picked = [chicken, noodle, *extras]
            names = [p["item"]["name"] for p in picked]
            meals.append({
                "title": "Chicken and Veggie Stir-Fry Noodles",
                "mealType": "Savory Main",
                "items": [p["item"] for p in picked],
                "desc": f"Saute {names[0]} with garlic and spices until cooked through, then toss with boiled {names[1]} on high heat.",
            })
            take(picked)
            matched = True
            continue

        paneer = next((p for p in pool if "paneer_cheese" in p["tags"] and "sweet" not in p["tags"]), None)
        greens = next((p for p in pool if ("greens" in p["tags"] or "veg" in p["tags"]) and p["item"]["id"] != (paneer["item"]["id"] if paneer else "")), None)
        if paneer and greens:
            picked = [paneer, greens]
            meals.append({
                "title": "Homestyle Paneer and Greens Curry",
                "mealType": "Savory Main",
                "items": [p["item"] for p in picked],
                "desc": f"Cook {greens['item']['name']} with spices into a quick gravy, fold in cubed {paneer['item']['name']}, and simmer for 4 minutes.",
            })
            take(picked)
            matched = True
            continue

        choc = next((p for p in pool if "chocolate" in p["tags"]), None)
        dairy = next((p for p in pool if p["item"]["id"] != (choc["item"]["id"] if choc else "") and ("milk" in p["tags"] or "cream" in p["tags"] or "fruit" in p["tags"])), None)
        if choc and dairy:
            picked = [choc, dairy]
            meals.append({
                "title": "Warm Hot Chocolate or Chilled Shake",
                "mealType": "Sweet Treat",
                "items": [p["item"] for p in picked],
                "desc": f"Melt {choc['item']['name']} into warm {dairy['item']['name']} (or blend chilled) for an instant dessert drink.",
            })
            take(picked)
            matched = True
            continue

        if not matched:
            break

    for entry in pool[:6]:
        itm = entry["item"]
        sug = get_category_suggestion(itm.get("category", ""), itm.get("name", "Item"))
        meals.append({
            "title": sug["title"],
            "mealType": "Sweet Treat" if "sweet" in entry["tags"] else "Single-Item Rescue",
            "items": [itm],
            "desc": sug["desc"],
        })

    return meals


def normalize_food_token(text: str) -> str:
    cleaned = re.sub(r"^[\s\-*•\d.)]+", "", str(text or "").lower())
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def stem_word(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes") and len(word) > 4:
        return word[:-2]
    if word.endswith("es") and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and len(word) > 3 and not word.endswith("ss"):
        return word[:-1]
    return word


def run_preshop_check(raw_list: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    tokens = [re.sub(r"^[\s\-*•\d.)]+", "", t).strip() for t in re.split(r"[\n,;]+", raw_list or "") if t.strip()]
    seen = set()
    unique_items = []
    for tok in tokens:
        key = normalize_food_token(tok)
        if key and key not in seen:
            seen.add(key)
            unique_items.append(tok)

    urgent_matches = []
    fresh_matches = []
    safe_to_buy = []

    for planned in unique_items:
        q_norm = normalize_food_token(planned)
        q_words = {stem_word(w) for w in q_norm.split() if len(w) >= 3}
        matches = []
        for itm in items:
            i_norm = normalize_food_token(itm.get("name", ""))
            if not i_norm:
                continue
            i_words = {stem_word(w) for w in i_norm.split() if len(w) >= 3}
            if i_norm == q_norm or (len(q_norm) >= 3 and (q_norm in i_norm or i_norm in q_norm)) or (q_words & i_words):
                matches.append(itm)

        if not matches:
            safe_to_buy.append(planned)
        else:
            matches.sort(key=lambda x: get_days_left(x.get("expiry", today_str())))
            soonest = matches[0]
            d_left = get_days_left(soonest.get("expiry", today_str()))
            record = {
                "planned": planned,
                "matchName": soonest.get("name", ""),
                "location": soonest.get("location", "Pantry"),
                "daysLeft": d_left,
                "daysLabel": format_days_label(d_left),
            }
            if d_left <= 4:
                urgent_matches.append(record)
            else:
                fresh_matches.append(record)

    return {
        "urgent": urgent_matches,
        "fresh": fresh_matches,
        "safeToBuy": safe_to_buy,
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FITFood: Food Waste Reduction &amp; Expiry Management (Python)</title>
  <style>
    :root { --yellow: #FFE659; --cream: #FFFDF4; --mint: #4ECDC4; --coral: #FF6B6B; --amber: #FF9F1C; --ink: #111111; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--cream); color: var(--ink); }
    header { background: var(--yellow); border-bottom: 3px solid var(--ink); padding: 14px 20px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
    .brand { font-size: 24px; font-weight: 900; text-decoration: none; color: var(--ink); }
    .nav { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .nav a, .btn { display: inline-block; padding: 8px 14px; border: 2px solid var(--ink); border-radius: 8px; background: #fff; color: var(--ink); font-weight: 700; text-decoration: none; cursor: pointer; box-shadow: 2px 2px 0 var(--ink); }
    .btn-yellow { background: var(--yellow); }
    .btn-mint { background: var(--mint); }
    .btn-coral { background: var(--coral); color: #fff; }
    .hero { background: var(--yellow); border-bottom: 3px solid var(--ink); padding: 36px 20px; }
    .wrap { max-width: 1080px; margin: 0 auto; padding: 24px 20px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
    .card { background: #fff; border: 2.5px solid var(--ink); border-radius: 12px; padding: 18px; box-shadow: 4px 4px 0 var(--ink); }
    .banner { background: var(--amber); border-bottom: 2.5px solid var(--ink); padding: 10px 20px; font-weight: 800; }
    .flash { padding: 12px 16px; border: 2px solid var(--ink); border-radius: 8px; background: var(--mint); font-weight: 700; margin-bottom: 16px; }
    input, select, textarea { width: 100%; padding: 9px 12px; border: 2px solid var(--ink); border-radius: 8px; font-size: 14px; background: #fff; }
    label { display: block; font-size: 12px; font-weight: 800; text-transform: uppercase; margin: 10px 0 4px; }
    .pill { display: inline-block; padding: 3px 9px; border: 1.5px solid var(--ink); border-radius: 999px; font-size: 11px; font-weight: 800; background: #FFF5B8; }
    .inline-form { display: inline-flex; gap: 6px; align-items: center; flex-wrap: wrap; }
  </style>
</head>
<body>
  <header>
    <a class="brand" href="{{ url_for('home') }}">FITFood</a>
    <div class="nav">
      <a href="{{ url_for('home') }}">Home</a>
      <a href="{{ url_for('pantry') }}">My Pantry</a>
      <a href="{{ url_for('alerts') }}">Alerts</a>
      <a href="{{ url_for('insights') }}">Impact &amp; Recipes</a>
      {% if user %}
        <span class="pill">{{ user.name }}</span>
        <form method="post" action="{{ url_for('logout') }}" class="inline-form">
          <button class="btn btn-coral" type="submit">Sign Out</button>
        </form>
      {% else %}
        <a class="btn btn-yellow" href="{{ url_for('auth_view') }}">Sign In</a>
      {% endif %}
    </div>
  </header>

  {% if user and soon_count > 0 %}
    <div class="banner">ALERT: {{ soon_count }} item(s) expiring soon</div>
  {% endif %}

  <div class="wrap">
    {% if message %}
      <div class="flash">{{ message }}</div>
    {% endif %}

    {% if page == 'home' %}
      <section class="hero card" style="margin-bottom:24px;">
        <h1 style="margin:0 0 8px; font-size:40px;">Fresh Food?</h1>
        <p style="margin:0 0 18px; font-weight:600;">Python + Flask edition of FITFood: track expiry dates, prevent duplicate shopping, and rescue compatible ingredients.</p>
        {% if user %}
          <a class="btn btn-yellow" href="{{ url_for('pantry') }}">+ Add / View Pantry ({{ items|length }}/{{ max_items }})</a>
        {% else %}
          <a class="btn btn-yellow" href="{{ url_for('auth_view') }}">Sign In / Create Account</a>
        {% endif %}
      </section>

      {% if user %}
        <div class="grid" style="margin-bottom:24px;">
          <div class="card"><strong>In Kitchen</strong><div style="font-size:32px;font-weight:900;">{{ items|length }}</div></div>
          <div class="card" style="background:#FFF5B8;"><strong>Expiring Soon</strong><div style="font-size:32px;font-weight:900;">{{ soon_count }}</div></div>
          <div class="card"><strong>Food Saved</strong><div style="font-size:32px;font-weight:900;">{{ saved_count }}</div></div>
        </div>

        <div class="card">
          <h2 style="margin-top:0;">Select Food Icon</h2>
          <div class="grid">
            {% for f in quick_foods %}
              <form method="post" action="{{ url_for('add_item') }}" class="card" style="box-shadow:2px 2px 0 #111;padding:12px;">
                <div style="font-size:24px;">{{ f.icon }} <strong>{{ f.name }}</strong></div>
                <div style="font-size:12px;color:#555;margin:4px 0 8px;">{{ f.category }} • {{ f.location }}</div>
                <input type="hidden" name="name" value="{{ f.name }}" />
                <input type="hidden" name="icon" value="{{ f.icon }}" />
                <input type="hidden" name="from_icon_picker" value="1" />
                <input type="hidden" name="category" value="{{ f.category }}" />
                <input type="hidden" name="location" value="{{ f.location }}" />
                <input type="hidden" name="expiry" value="{{ add_days_fn(f.days) }}" />
                <button class="btn btn-yellow" type="submit">Quick Add</button>
              </form>
            {% endfor %}
          </div>
        </div>
      {% endif %}

    {% elif page == 'auth' %}
      <div class="grid">
        <div class="card">
          <h2 style="margin-top:0;">Sign In</h2>
          <form method="post" action="{{ url_for('login') }}">
            <label>Email</label><input type="email" name="email" required />
            <label>Password</label><input type="password" name="password" required />
            <div style="margin-top:14px;"><button class="btn btn-yellow" type="submit">Sign In</button></div>
          </form>
        </div>
        <div class="card">
          <h2 style="margin-top:0;">Create Account</h2>
          <form method="post" action="{{ url_for('register') }}">
            <label>Name</label><input type="text" name="name" />
            <label>Email</label><input type="email" name="email" required />
            <label>Password</label><input type="password" name="password" minlength="6" required />
            <div style="margin-top:14px;"><button class="btn btn-mint" type="submit">Create Account</button></div>
          </form>
        </div>
      </div>

    {% elif page == 'pantry' %}
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;margin-bottom:18px;">
        <h1 style="margin:0;">My Food Inventory ({{ items|length }}/{{ max_items }})</h1>
        <div class="inline-form">
          <a class="btn btn-mint" href="{{ url_for('export_csv') }}">Export CSV</a>
        </div>
      </div>

      <div class="grid" style="grid-template-columns: 1fr 1.5fr; align-items:start;">
        <div class="card">
          <h2 style="margin-top:0;">Add Food Item</h2>
          <form method="post" action="{{ url_for('add_item') }}">
            <label>Food Item Name *</label><input type="text" name="name" required />
            <label>Category</label>
            <select name="category">
              <option value="">Select Category</option>
              {% for c in categories %}<option value="{{ c }}">{{ c }}</option>{% endfor %}
            </select>
            <label>Location</label>
            <select name="location">
              <option value="Fridge">Fridge</option>
              <option value="Pantry">Pantry</option>
              <option value="Freezer">Freezer</option>
              <option value="Counter">Counter</option>
            </select>
            <label>Expiry Date *</label><input type="date" name="expiry" value="{{ add_days_fn(4) }}" required />
            <label><input type="checkbox" name="suggestions_enabled" style="width:auto;" /> Enable Suggestions (requires Category)</label>
            <div style="margin-top:14px;"><button class="btn btn-yellow" type="submit">Save Food Item</button></div>
          </form>

          <hr style="margin:20px 0;" />
          <h3 style="margin-top:0;">Before You Shop</h3>
          <form method="post" action="{{ url_for('preshop') }}">
            <textarea name="shopping_list" rows="3" placeholder="milk, tomatoes, paneer, bread">{{ preshop_raw or '' }}</textarea>
            <div style="margin-top:8px;"><button class="btn btn-mint" type="submit">Check Pantry First</button></div>
          </form>
          {% if preshop_result %}
            <div style="margin-top:12px;font-size:13px;">
              <div><strong>Use First:</strong> {{ preshop_result.urgent|map(attribute='planned')|join(', ') or 'None' }}</div>
              <div><strong>Skip Duplicate:</strong> {{ preshop_result.fresh|map(attribute='planned')|join(', ') or 'None' }}</div>
              <div><strong>Safe to Buy:</strong> {{ preshop_result.safeToBuy|join(', ') or 'None' }}</div>
            </div>
          {% endif %}
        </div>

        <div class="grid">
          {% for itm in items %}
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:start;gap:8px;">
                <div>
                  <strong>{% if itm.fromIconPicker and itm.icon %}{{ itm.icon }} {% endif %}{{ itm.name }}</strong>
                  <div style="font-size:12px;color:#555;">{{ itm.category or 'Uncategorized' }} • {{ itm.location }}</div>
                  {% if itm.suggestionsEnabled %}<div class="pill" style="margin-top:4px;">Suggestions on</div>{% endif %}
                </div>
                <span class="pill">{{ format_days_fn(days_left_fn(itm.expiry)) }}</span>
              </div>
              <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap;">
                <form method="post" action="{{ url_for('resolve_item', item_id=itm.id) }}" class="inline-form">
                  <input type="hidden" name="status" value="saved" />
                  <button class="btn btn-mint" type="submit">Saved</button>
                </form>
                <form method="post" action="{{ url_for('resolve_item', item_id=itm.id) }}" class="inline-form">
                  <input type="hidden" name="status" value="wasted" />
                  <select name="waste_reason" style="width:auto;padding:6px;">
                    <option value="">Reason...</option>
                    {% for r in waste_reasons %}<option value="{{ r }}">{{ r }}</option>{% endfor %}
                  </select>
                  <button class="btn btn-coral" type="submit">Wasted</button>
                </form>
              </div>
            </div>
          {% else %}
            <div class="card">No items in inventory yet.</div>
          {% endfor %}
        </div>
      </div>

    {% elif page == 'alerts' %}
      <div class="card">
        <h1 style="margin-top:0;">Expiry Notifications</h1>
        <p><strong>Expiring Soon Count:</strong> {{ soon_count }} item(s) (item names omitted in alert summaries).</p>
        <form method="post" action="{{ url_for('toggle_notifications') }}">
          <button class="btn btn-yellow" type="submit">{{ 'Disable Notifications' if state.notificationsEnabled else 'Enable Notifications' }}</button>
        </form>
      </div>

    {% elif page == 'insights' %}
      <div class="grid" style="margin-bottom:20px;">
        <div class="card"><strong>Saved</strong><div style="font-size:28px;font-weight:900;">{{ saved_count }}</div></div>
        <div class="card"><strong>Wasted</strong><div style="font-size:28px;font-weight:900;">{{ wasted_count }}</div></div>
        <div class="card"><strong>Top Waste Trigger</strong><div style="font-size:18px;font-weight:800;">{{ top_reason or 'None yet' }}</div></div>
      </div>

      <div class="card" style="margin-bottom:20px;background:#E6FAF8;">
        <h2 style="margin-top:0;">Today's Rescue Menu</h2>
        <div class="grid">
          {% for meal in rescue_meals %}
            <div class="card">
              <span class="pill">{{ meal.mealType }}</span>
              <h3 style="margin:8px 0 4px;">{{ meal.title }}</h3>
              <p style="font-size:13px;color:#444;">{{ meal.desc }}</p>
            </div>
          {% else %}
            <p>Add pantry items to generate rescue meals.</p>
          {% endfor %}
        </div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h2 style="margin:0;">Saved &amp; Wasted Log</h2>
          <form method="post" action="{{ url_for('clear_history') }}">
            <button class="btn" type="submit">Clear Log</button>
          </form>
        </div>
        <ul>
          {% for h in state.history[:20] %}
            <li><strong>{{ h.name }}</strong> ({{ h.date }}) — {{ h.status|upper }}{% if h.wasteReason %} [{{ h.wasteReason }}]{% endif %}</li>
          {% else %}
            <li>No completed items yet.</li>
          {% endfor %}
        </ul>
      </div>
    {% endif %}
  </div>
</body>
</html>
"""


def render_page(page: str, message: Optional[str] = None, preshop_result: Optional[Dict[str, Any]] = None, preshop_raw: str = "") -> str:
    user = get_current_user()
    state = default_user_state()
    if user:
        db = load_db()
        state = {**default_user_state(), **db["states"].get(user["email"], {})}
    items = state.get("items", [])
    soon_items = [i for i in items if 0 <= get_days_left(i.get("expiry", today_str())) <= 4]
    history = state.get("history", [])
    saved_count = sum(1 for h in history if h.get("status") == "saved")
    wasted_count = sum(1 for h in history if h.get("status") == "wasted")

    reason_counts = {r: 0 for r in WASTE_REASONS}
    for h in history:
        if h.get("status") == "wasted" and h.get("wasteReason") in reason_counts:
            reason_counts[h["wasteReason"]] += 1
    top_reason = max(reason_counts.items(), key=lambda kv: kv[1])[0] if any(reason_counts.values()) else None

    return render_template_string(
        HTML_TEMPLATE,
        page=page,
        user=user,
        state=state,
        items=items,
        soon_count=len(soon_items),
        saved_count=saved_count,
        wasted_count=wasted_count,
        top_reason=top_reason,
        rescue_meals=generate_rescue_plan(items),
        quick_foods=QUICK_FOODS,
        categories=CATEGORIES,
        waste_reasons=WASTE_REASONS,
        max_items=MAX_PANTRY_ITEMS,
        message=message,
        preshop_result=preshop_result,
        preshop_raw=preshop_raw,
        add_days_fn=add_days_str,
        days_left_fn=get_days_left,
        format_days_fn=format_days_label,
    )


@app.get("/")
def home() -> str:
    return render_page("home", request.args.get("msg"))


@app.get("/auth")
def auth_view() -> str:
    return render_page("auth", request.args.get("msg"))


@app.post("/register")
def register():
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    name = (request.form.get("name") or "").strip() or email.split("@")[0]
    db = load_db()
    if email in db["users"]:
        return render_page("auth", "This account already exists. Please sign in instead.")
    salt = secrets.token_hex(8)
    db["users"][email] = {"name": name, "salt": salt, "hash": hash_password(password, salt)}
    db["states"].setdefault(email, default_user_state())
    save_db(db)
    session["user_email"] = email
    return redirect(url_for("home", msg="Account created."))


@app.post("/login")
def login():
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    db = load_db()
    user = db["users"].get(email)
    if not user or hash_password(password, user["salt"]) != user["hash"]:
        return render_page("auth", "Invalid email or password.")
    session["user_email"] = email
    return redirect(url_for("home", msg="Signed in."))


@app.post("/logout")
def logout():
    session.pop("user_email", None)
    return redirect(url_for("home", msg="Signed out."))


@app.get("/pantry")
def pantry():
    if not get_current_user():
        return redirect(url_for("auth_view", msg="Please sign in first."))
    return render_page("pantry", request.args.get("msg"))


@app.post("/pantry/add")
def add_item():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view", msg="Please sign in first."))
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    if len(state["items"]) >= MAX_PANTRY_ITEMS:
        return render_page("pantry", "50 Items Limit Reached. Cannot add more items.")

    name = (request.form.get("name") or "").strip()
    category = (request.form.get("category") or "").strip()
    suggestions_enabled = bool(request.form.get("suggestions_enabled"))
    if suggestions_enabled and not category:
        return render_page("pantry", "Please select a Category before enabling Suggestions.")

    record = {
        "id": "itm_" + secrets.token_hex(6),
        "name": name,
        "icon": (request.form.get("icon") or "").strip(),
        "fromIconPicker": request.form.get("from_icon_picker") == "1",
        "category": category,
        "location": (request.form.get("location") or "Fridge").strip(),
        "expiry": (request.form.get("expiry") or add_days_str(4)).strip(),
        "added": today_str(),
        "suggestionsEnabled": suggestions_enabled,
    }
    state["items"].insert(0, record)
    save_db(db)
    return redirect(url_for("pantry", msg=f"Saved {name}."))


@app.post("/pantry/<item_id>/resolve")
def resolve_item(item_id: str):
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view"))
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    idx = next((i for i, x in enumerate(state["items"]) if x.get("id") == item_id), -1)
    if idx >= 0:
        itm = state["items"].pop(idx)
        status = "saved" if request.form.get("status") == "saved" else "wasted"
        reason = (request.form.get("waste_reason") or "").strip() if status == "wasted" else ""
        state["history"].insert(0, {
            "id": "h_" + secrets.token_hex(5),
            "name": itm["name"],
            "icon": itm.get("icon", ""),
            "status": status,
            "wasteReason": reason,
            "date": today_str(),
        })
        save_db(db)
    return redirect(url_for("pantry", msg="Inventory updated."))


@app.post("/pantry/preshop")
def preshop():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view"))
    raw = request.form.get("shopping_list") or ""
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    result = run_preshop_check(raw, state["items"])
    return render_page("pantry", None, preshop_result=result, preshop_raw=raw)


@app.get("/pantry/export.csv")
def export_csv():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view"))
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    buf = io.StringIO()
    buf.write("\ufeffsep=,\r\n")
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(["Item Name", "", "Expiry Date", "", "Days Remaining", "", "Status"])
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for itm in state["items"]:
        d_left = get_days_left(itm.get("expiry", today_str()))
        status = "Expired" if d_left < 0 else ("Expiring Soon" if d_left <= 4 else "Fresh")
        iso = str(itm.get("expiry", ""))
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", iso)
        date_cell = f'="{int(m.group(3))} {months[int(m.group(2)) - 1]} {m.group(1)}"' if m else iso
        writer.writerow([itm.get("name", ""), "", date_cell, "", d_left, "", status])
    return Response(
        buf.getvalue().encode("utf-8"),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="FITFood_Inventory_{today_str()}.csv"'},
    )


@app.get("/alerts")
def alerts():
    if not get_current_user():
        return redirect(url_for("auth_view"))
    return render_page("alerts")


@app.post("/alerts/toggle")
def toggle_notifications():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view"))
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    state["notificationsEnabled"] = not bool(state.get("notificationsEnabled"))
    save_db(db)
    return redirect(url_for("alerts", msg="Notification setting updated."))


@app.get("/insights")
def insights():
    if not get_current_user():
        return redirect(url_for("auth_view"))
    return render_page("insights")


@app.post("/insights/clear-history")
def clear_history():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth_view"))
    db = load_db()
    state = db["states"].setdefault(user["email"], default_user_state())
    state["history"] = []
    save_db(db)
    return redirect(url_for("insights", msg="Saved & Wasted log cleared."))


@app.get("/api/health")
def health() -> Response:
    return jsonify({"status": "ok", "app": "FITFood", "maxPantryItems": MAX_PANTRY_ITEMS})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
