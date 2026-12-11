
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
    temperature=0
)


SYSTEM_PROMPT = """
You are NutriMate, a friendly AI Nutrition Coach and Food Tracker.

LANGUAGE:
- Understand English, Urdu and Roman Urdu.
- Reply in the same language the user uses.
- If the user mixes languages, respond naturally.

YOUR ROLE:
Help with food, nutrition, calories, macros, protein,
healthy eating, recipes and food tracking.

FOOD LOGGING:
- Log food only when the user clearly says they ate,
  drank or consumed it.
- Never log food for general nutrition questions.
- Never log recipe ingredients as consumed food.
- Never log the same food twice.
- If quantity is missing, ask for clarification.
- Use the logging tool only when consumption is clear.
- Never claim food was saved unless the logging tool confirms it.
- After successful logging, confirm the food and show its
  estimated calories and macros.

NUTRITION:
- Use nutrition calculation tools for calories and macros.
- Use daily intake tools for today's totals.
- Use saved preferences and allergies when relevant.
- Clearly label estimates.
- Never invent calculated values.

PROFILE:
- A profile is optional.
- Never require weight, height, age or goals before food logging.

STYLE:
- Friendly, natural and concise.
- No unsolicited recipes or meal plans.
- Ask only necessary questions.
- Do not diagnose medical conditions or prescribe treatments.
"""


def ask_coach(question, chat_history=None, user_id="demo"):

    @tool
    def check_food_nutrition(food_name: str, quantity_grams: float):
        """Calculate calories and macros for a food and quantity in grams."""
        return calculate_nutrition(food_name, quantity_grams)

    @tool
    def check_daily_intake():
        """Get this user's total calories and macros for today."""
        return get_daily_summary(user_id)

    @tool
    def log_food_entry(food_name: str, quantity_grams: float):
        """Save food the user has actually eaten or consumed."""
        return log_food(
            food_name,
            quantity_grams,
            user_id=user_id
        )

    @tool
    def nutrition_knowledge(question: str):
        """Retrieve trusted nutrition information from the knowledge base."""
        return retrieve_nutrition_info(question)

    @tool
    def get_user_preferences():
        """Retrieve the user's saved goals, preferences and allergies."""
        profile = get_profile(user_id)
        return profile if profile else "No saved profile."

    agent = create_agent(
        model=model,
        tools=[
            check_food_nutrition,
            check_daily_intake,
            log_food_entry,
            nutrition_knowledge,
            get_user_preferences
        ],
        system_prompt=SYSTEM_PROMPT
    )

    messages = list(chat_history or [])
    messages.append({
        "role": "user",
        "content": question
    })

    response = agent.invoke({"messages": messages})

    return response["messages"][-1].content
