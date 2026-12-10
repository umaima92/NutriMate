from database.db import get_connection, create_tables, ensure_user


def save_profile(
    goal=None,
    dietary_preference=None,
    allergies=None,
    disliked_foods=None,
    calorie_target=None,
    protein_target=None,
    user_id="demo",
):
    create_tables()
    username = ensure_user(user_id)

    connection = get_connection()
    connection.execute("""
        INSERT INTO user_profile (
            user_id, goal, dietary_preference, allergies,
            disliked_foods, calorie_target, protein_target
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            goal = COALESCE(excluded.goal, user_profile.goal),
            dietary_preference = COALESCE(
                excluded.dietary_preference, user_profile.dietary_preference
            ),
            allergies = COALESCE(excluded.allergies, user_profile.allergies),
            disliked_foods = COALESCE(
                excluded.disliked_foods, user_profile.disliked_foods
            ),
            calorie_target = COALESCE(
                excluded.calorie_target, user_profile.calorie_target
            ),
            protein_target = COALESCE(
                excluded.protein_target, user_profile.protein_target
            )
    """, (
        username, goal, dietary_preference, allergies,
        disliked_foods, calorie_target, protein_target
    ))

    connection.commit()
    connection.close()


def get_profile(user_id="demo"):
    create_tables()
    username = ensure_user(user_id)

    connection = get_connection()
    profile = connection.execute(
        "SELECT * FROM user_profile WHERE user_id = ?",
        (username,)
    ).fetchone()
    connection.close()

    return dict(profile) if profile else None


if __name__ == "__main__":
    save_profile(
        goal="Weight loss",
        dietary_preference="Pakistani",
        allergies=None,
        disliked_foods=None,
        calorie_target=1800,
        protein_target=100,
        user_id="demo",
    )
    print("Saved profile:")
    print(get_profile("demo"))
