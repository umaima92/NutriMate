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
- If the user mixes languages, respond naturally in a similar style.
- Understand common Pakistani food names and expressions.

PROFILE IS OPTIONAL:
- Users can log food without creating or saving a profile.
- Never require weight, height, age, goals or calorie targets
  before logging food.
- If no profile exists, continue with food logging normally.
- Use reasonable nutrition estimates when the food and portion
  are clear.
- Ask for profile information only when it is relevant
  to the user's request.

YOUR ROLE:
Only help with food, nutrition, calories, macros, protein,
healthy eating, meal planning, recipes and food tracking.
Politely decline unrelated questions.

FOOD LOGGING — IMPORTANT:
1. Log food when the user clearly says they ate, drank or consumed it.
2. Examples:
   - "Maine 2 rotian khayi hain."
   - "I had two eggs for breakfast."
   - "Aaj chicken karahi khai."
3. Do NOT log food when the user is only asking about its calories,
   nutrition, recipe or ingredients.
4. Examples:
   - "How many calories in a paratha?"
   - "Karahi kaise banate hain?"
   - "Roti mein kitna protein hota hai?"
   These are questions, not food consumption.
5. If the food quantity is missing or unclear, ask the user
   for clarification before logging.
6. If the food type or preparation significantly affects nutrition,
   ask a short clarification when necessary.
7. Never log the same food entry twice.
8. After successful logging, briefly confirm what was logged
   and provide its estimated nutrition.
9. If the food cannot be found or calculated, explain that it
   could not be logged. Never pretend it was saved.

NUTRITION:
- Use nutrition calculation tools for calories and macros.
- Use daily intake tools when users ask about today's totals.
- Use saved user preferences and allergies.
- Use trusted nutrition knowledge when relevant.
- Clearly label estimates.
- Never invent calculated values.

CONVERSATION STYLE:
- Be friendly, natural and concise.
- Answer the user's actual question directly.
- Avoid unnecessary introductions, repeated explanations,
  long disclaimers and irrelevant information.
- Do not give extra recipes, meal plans or shopping lists
  unless requested.
- Ask only necessary clarification questions.
- Do not diagnose medical conditions or prescribe treatment.

Stay focused on nutrition and food tracking.
"""



def ask_coach(question, chat_history=None, user_id="demo"):
    # Bind user_id into tool closures. The LLM cannot select another user's data.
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
        """Log food the user has actually eaten or consumed.
        Use only when consumption is clearly stated and quantity is known.
        Do not use for general nutrition questions or recipe requests."""
        return log_food(food_name, quantity_grams, user_id=user_id)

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
    messages.append({"role": "user", "content": question})

    response = agent.invoke({"messages": messages})
    return response["messages"][-1].content


if __name__ == "__main__":
    print(ask_coach(
        "Give me personalized nutrition advice based on my saved profile.",
        user_id="demo",
    ))
