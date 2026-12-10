
from .nutrition_api import search_food

def calculate_nutrition(food_name, quantity_grams):
    """
    Calculate nutrition for a given food quantity.
    USDA nutrition values are provided per 100g.
    """

    if quantity_grams <= 0:
        raise ValueError("Quantity must be greater than zero.")

    food = search_food(food_name)

    if food is None:
        return None

    multiplier = quantity_grams / 100

    calories = food["calories_per_100g"]
    protein = food["protein_per_100g"]
    carbs = food["carbs_per_100g"]
    fat = food["fat_per_100g"]

    return {
        "food_name": food["food_name"],
        "quantity_grams": quantity_grams,
        "calories": round(calories * multiplier, 2) if calories is not None else None,
        "protein": round(protein * multiplier, 2) if protein is not None else None,
        "carbs": round(carbs * multiplier, 2) if carbs is not None else None,
        "fat": round(fat * multiplier, 2) if fat is not None else None
    }


if __name__ == "__main__":
    result = calculate_nutrition("egg", 50)
    print(result)
