
import os
import re
import requests
from dotenv import load_dotenv

load_dotenv()

USDA_API_KEY = os.getenv("USDA_API_KEY")
BASE_URL = "https://api.nal.usda.gov/fdc/v1"


def normalize_text(text):
    """Normalize food descriptions for matching."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def select_best_food(food_name, results):
    """Select the closest USDA food match instead of the first result."""

    query = normalize_text(food_name)
    query_words = set(query.split())

    # Avoid selecting mixed dishes when a simple food was requested.
    compound_food_words = {
        "beans", "chicken", "beef", "vegetables",
        "sauce", "casserole", "mixture", "with"
    }

    best_food = None
    best_score = float("-inf")

    for food in results:
        description = normalize_text(food.get("description", ""))
        description_words = set(description.split())

        # All important query words must appear in the result.
        if not query_words.issubset(description_words):
            continue

        score = 100

        # Prefer descriptions with fewer unrelated extra words.
        extra_words = description_words - query_words
        score -= len(extra_words) * 3

        # Penalize mixed dishes when the user requested a simple food.
        if len(query_words) <= 3:
            for word in compound_food_words:
                if word in extra_words:
                    score -= 25

        # Prefer a description that starts with the requested food.
        if description.startswith(query):
            score += 20

        # Prefer shorter, more specific descriptions.
        score -= len(description_words) * 0.5

        if score > best_score:
            best_score = score
            best_food = food

    return best_food


def search_food(food_name):
    """
    Search USDA FoodData Central and return nutrition per 100g.
    """

    if not USDA_API_KEY:
        raise ValueError(
            "USDA_API_KEY is missing. Add it to your .env file."
        )

    url = f"{BASE_URL}/foods/search"

    params = {
        "api_key": USDA_API_KEY
    }

    payload = {
        "query": food_name,
        "pageSize": 25,
        "dataType": [
            "Foundation",
            "SR Legacy",
            "Survey (FNDDS)"
        ]
    }

    response = requests.post(
        url,
        params=params,
        json=payload,
        timeout=20
    )

    response.raise_for_status()

    results = response.json().get("foods", [])

    if not results:
        return None

    food = select_best_food(food_name, results)

    if food is None:
        return None

    nutrients = {}

    for item in food.get("foodNutrients", []):
        nutrient_id = item.get("nutrientId")
        value = item.get("value")

        if value is None:
            continue

        if nutrient_id == 1008:
            nutrients["calories"] = value
        elif nutrient_id == 1003:
            nutrients["protein"] = value
        elif nutrient_id == 1005:
            nutrients["carbs"] = value
        elif nutrient_id == 1004:
            nutrients["fat"] = value

    return {
        "food_name": food.get("description"),
        "fdc_id": food.get("fdcId"),
        "calories_per_100g": nutrients.get("calories"),
        "protein_per_100g": nutrients.get("protein"),
        "carbs_per_100g": nutrients.get("carbs"),
        "fat_per_100g": nutrients.get("fat"),
        "source": "USDA FoodData Central"
    }


if __name__ == "__main__":
    for test_food in [
        "white rice",
        "brown rice",
        "beans",
        "egg"
    ]:
        print(f"\nSearching: {test_food}")
        print(search_food(test_food))
