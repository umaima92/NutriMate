
from datetime import date

from tools.nutrition_calculator import calculate_nutrition
from database.db import get_connection, create_tables, ensure_user


def log_food(food_name, quantity_grams, user_id="demo"):
    create_tables()
    username = ensure_user(user_id)

    nutrition = calculate_nutrition(food_name, quantity_grams)

    if nutrition is None:
        return None

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO food_logs (
                user_id, food_name, quantity_grams, calories,
                protein, carbs, fat, log_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                nutrition["food_name"],
                quantity_grams,
                nutrition["calories"],
                nutrition["protein"],
                nutrition["carbs"],
                nutrition["fat"],
                date.today().isoformat(),
            )
        )

        connection.commit()

    finally:
        connection.close()

    return nutrition


def get_daily_summary(user_id="demo"):
    create_tables()
    username = ensure_user(user_id)

    connection = get_connection()

    try:
        result = connection.execute(
            """
            SELECT
                SUM(calories) AS total_calories,
                SUM(protein) AS total_protein,
                SUM(carbs) AS total_carbs,
                SUM(fat) AS total_fat
            FROM food_logs
            WHERE user_id = ? AND log_date = ?
            """,
            (username, date.today().isoformat())
        ).fetchone()

    finally:
        connection.close()

    return {
        "calories": round(result["total_calories"] or 0, 2),
        "protein": round(result["total_protein"] or 0, 2),
        "carbs": round(result["total_carbs"] or 0, 2),
        "fat": round(result["total_fat"] or 0, 2),
    }
