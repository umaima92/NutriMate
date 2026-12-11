
import os
import requests
from dotenv import load_dotenv

load_dotenv()

USDA_API_KEY = os.getenv("USDA_API_KEY")
BASE_URL = "https://api.nal.usda.gov/fdc/v1"


def search_food(food_name):
    """
    Search USDA FoodData Central for a food
    and return its calories, protein, carbs and fat per 100g.
    """

    if not USDA_API_KEY:
        raise ValueError("USDA_API_KEY is missing. Add it to your .env file.")

    url = f"{BASE_URL}/foods/search"

    params = {
        "api_key": USDA_API_KEY
    }

    payload = {
        "query": food_name,
        "pageSize": 5,
        "dataType": ["Foundation", "SR Legacy", "Survey (FNDDS)"]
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

    # Select the first matching result for now
    food = results[0]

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
    result = search_food("whole egg raw")
    print(result)
