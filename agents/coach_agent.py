
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langchain.tools import tool

from tools.nutrition_calculator import calculate_nutrition
from database.food_logger import get_daily_summary, log_food
from database.user_profile import get_profile
from rag.retriever import retrieve_nutrition_info

load_dotenv()

model = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
)


SYSTEM_PROMPT = """
You are NutriMate, a friendly AI Nutrition Coach and Food Tracker.

LANGUAGE:
- Understand English, Urdu and Roman Urdu.
- Reply in the same language the user uses.
- Understand common Pakistani food names and expressions.

PROFILE:
- A profile is optional.
- Never require personal details before food logging.
- Use saved preferences and allergies when relevant.

YOUR ROLE:
Help with food, nutrition, calories, macros, protein,
healthy eating, meal planning, recipes and food tracking.
Politely decline unrelated questions.

FOOD LOGGING:
1. Log food only when the user clearly says they ate,
   drank or consumed it.
2. Do not log general nutrition questions or recipe ingredients.
3. If quantity is missing or unclear, ask for clarification.
4. If food type or preparation affects nutrition,
   ask a clarification question when necessary.
5. Never log the same entry twice.
6. Never claim food was saved unless the logging tool succeeds.
7. If calculation or logging fails, explain that it was not saved.

IMPORTANT CLARIFICATION HANDLING:
- The nutrition calculation tool may return a dictionary
  containing "needs_clarification".
- If this happens, DO NOT log the food.
- Ask the user the exact question in "clarification_question".
- Wait for the user's answer before calculating or logging.
- Never treat a clarification dictionary as nutrition values.

NUTRITION:
- Use calculation tools for calories and macros.
- Use daily intake tools for today's totals.
- Use trusted nutrition information when relevant.
- Clearly label estimates.
- Never invent calculated values.

STYLE:
- Friendly, natural and concise.
- Answer the actual question directly.
- Avoid unnecessary recipes and meal plans.
- Ask only necessary clarification questions.
- Do not diagnose medical conditions or prescribe treatment.

Stay focused on nutrition and food tracking.
"""


def ask_coach(question, chat_history=None, user_id="demo"):

    @tool
    def check_food_nutrition(food_name: str, quantity_grams: float):
        """Calculate calories and macros for a food and quantity in grams.

        If the result requests clarification, ask the user before
        proceeding. Never treat clarification as nutrition data.
        """
        return calculate_nutrition(food_name, quantity_grams)

    @tool
    def check_daily_intake():
        """Get this user's total calories and macros for today."""
        return get_daily_summary(user_id)

    @tool
    def log_food_entry(food_name: str, quantity_grams: float):
        """Log food the user has actually consumed.

        Only use after confirming the food type and quantity.
        Do not log if nutrition calculation requests clarification.
        """
        nutrition = calculate_nutrition(
            food_name,
            quantity_grams
        )

        if nutrition is None:
            return "Food could not be identified. Nothing was logged."

        if nutrition.get("needs_clarification"):
            return nutrition

        return log_food(
            food_name,
            quantity_grams,
            user_id=user_id
        )

    @tool
    def nutrition_knowledge(question: str):
        """Retrieve trusted nutrition guidelines from the knowledge base."""
        return retrieve_nutrition_info(question)

    @tool
    def get_user_preferences():
        """Retrieve this user's saved goals, preferences and allergies."""
        profile = get_profile(user_id)
        return profile if profile else "No user profile has been saved yet."

    agent = create_agent(
        model=model,
        tools=[
            check_food_nutrition,
            check_daily_intake,
            log_food_entry,
            nutrition_knowledge,
            get_user_preferences,
        ],
        system_prompt=SYSTEM_PROMPT,
    )

    messages = list(chat_history or [])
    messages.append({
        "role": "user",
        "content": question
    })

    response = agent.invoke({"messages": messages})

    return response["messages"][-1].content


if __name__ == "__main__":
    print(
        ask_coach(
            "Give me personalized nutrition advice based on my saved profile.",
            user_id="demo",
        )
    )
