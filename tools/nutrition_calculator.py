
from .nutrition_api import search_food


def calculate_nutrition(food_name, quantity_grams):
    """
    Calculate nutrition for a given food quantity.
    USDA values are provided per 100g.
    """

    if quantity_grams <= 0:
        raise ValueError("Quantity must be greater than zero.")

    food = search_food(food_name)

    if food is None:
        return None

    # Pass clarification requests back to the application.
    if food.get("needs_clarification"):
        return food

    calories = food.get("calories_per_100g")

    if calories is None:
        return None

    multiplier = quantity_grams / 100

    protein = food.get("protein_per_100g")
    carbs = food.get("carbs_per_100g")
    fat = food.get("fat_per_100g")

    return {
        "food_name": food["food_name"],
        "quantity_grams": quantity_grams,
        "calories": round(calories * multiplier, 2),
        "protein": round(protein * multiplier, 2) if protein is not None else None,
        "carbs": round(carbs * multiplier, 2) if carbs is not None else None,
        "fat": round(fat * multiplier, 2) if fat is not None else None
    }


if __name__ == "__main__":

    test_foods = [
        ("white rice", 100),
        ("whole egg", 50),
        ("boiled egg", 50),
        ("beans", 100)
    ]

    for name, quantity in test_foods:
        print(f"\n{name}:")
        print(calculate_nutrition(name, quantity))
