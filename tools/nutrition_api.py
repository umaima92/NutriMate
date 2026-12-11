
import os
import re
import requests
from dotenv import load_dotenv

load_dotenv()

USDA_API_KEY = os.getenv("USDA_API_KEY")
BASE_URL = "https://api.nal.usda.gov/fdc/v1"


def normalize_food_name(name):
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9\s]", " ", name)
    return " ".join(name.split())


def search_food(food_name):
    """
    Search USDA FoodData Central.
    Ask for clarification when a food name is ambiguous.
    """

    if not USDA_API_KEY:
        raise ValueError("USDA_API_KEY is missing.")

    query = normalize_food_name(food_name)

    # Generic beans are ambiguous.
    bean_names = {
        "bean", "beans", "mixed beans"
    }

    if query in bean_names:
        return {
            "needs_clarification": True,
            "clarification_question": (
                "Which type of beans do you mean? "
                "Kidney beans, black beans, chickpeas, "
                "or another type?"
            )
        }

    # Specific search terms for common foods.
    search_queries = {
        "white rice": "long grain white rice cooked",
        "plain white rice": "long grain white rice cooked",
        "cooked white rice": "long grain white rice cooked",
        "raw rice": "long grain white rice uncooked",
        "uncooked rice": "long grain white rice uncooked",
        "whole egg": "egg whole raw",
        "egg": "egg whole raw",
        "boiled egg": "egg whole boiled",
        "hard boiled egg": "egg whole boiled",
        "kidney beans": "beans kidney cooked",
        "black beans": "beans black cooked",
        "chickpeas": "chickpeas cooked"
    }

    search_query = search_queries.get(query, query)

    url = f"{BASE_URL}/foods/search"

    params = {
        "api_key": USDA_API_KEY
    }

    payload = {
        "query": search_query,
        "pageSize": 50,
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

    # Match requested food and preparation.
    best_food = None
    best_score = float("-inf")

    excluded_terms = {
        "puffed", "glutinous", "sticky", "dried",
        "powder", "flour", "benedict", "casserole"
    }

    query_words = set(search_query.split())

    for food in results:

        description = normalize_food_name(
            food.get("description", "")
        )

        words = set(description.split())

        score = len(query_words.intersection(words)) * 20

        # Penalize missing search terms.
        score -= len(query_words - words) * 25

        # Penalize unwanted food forms.
        for term in excluded_terms:
            if term in words and term not in query_words:
                score -= 50

        nutrients = {
            item.get("nutrientId"): item.get("value")
            for item in food.get("foodNutrients", [])
        }

        # Calories are required.
        if nutrients.get(1008) is None:
            continue

        if score > best_score:
            best_score = score
            best_food = food

    if best_food is None or best_score < 0:
        return None

    nutrients = {}

    for item in best_food.get("foodNutrients", []):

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
        "food_name": best_food.get("description"),
        "fdc_id": best_food.get("fdcId"),
        "calories_per_100g": nutrients.get("calories"),
        "protein_per_100g": nutrients.get("protein"),
        "carbs_per_100g": nutrients.get("carbs"),
        "fat_per_100g": nutrients.get("fat"),
        "source": "USDA FoodData Central"
    }


if __name__ == "__main__":

    test_foods = [
        "white rice",
        "raw rice",
        "whole egg",
        "boiled egg",
        "beans",
        "kidney beans"
    ]

    for name in test_foods:
        print(f"\nSearching: {name}")
        print(search_food(name))
