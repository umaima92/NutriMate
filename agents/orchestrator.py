import os
import json

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from agents.coach_agent import ask_coach
from agents.meal_planner import create_meal_plan
from database.user_profile import get_profile

load_dotenv()

model = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
)


SCOPE_PROMPT = """
You are a strict topic classifier for NutriMate, an AI Nutrition Coach.

Understand English, Urdu and Roman Urdu fluently.
The user may switch between these languages in one message.

IN_SCOPE:
- Food, nutrition, calories, macros, protein, meal planning, recipes,
  cooking, food logging, dietary preferences, allergies, hydration,
  fitness nutrition and nutrition-related follow-ups.
- Greetings and thanks.

OUT_OF_SCOPE:
- Politics, coding, technology, unrelated general knowledge,
  entertainment, history, weather and unrelated mathematics.

Examples of IN_SCOPE:
- "Maine 2 rotian khayi hain"
- "Aaj kya banaun?"
- "Karahi kaise banate hain?"
- "How many calories in an egg?"
- "Mujhe protein kitna chahiye?"

Classify only the latest user message using conversation history.
Do not answer the question.

Return exactly IN_SCOPE or OUT_OF_SCOPE.
"""



def check_nutrition_scope(message, chat_history=None):
    recent_history = []
    for item in (chat_history or [])[-12:]:
        if isinstance(item, dict):
            role = item.get("role", "")
            content = item.get("content", "")
        else:
            role = getattr(item, "type", "")
            content = getattr(item, "content", "")

        if isinstance(content, str) and role in ("user", "assistant", "human", "ai"):
            recent_history.append({"role": role, "content": content})

    classifier_input = {
        "conversation_history": recent_history,
        "latest_user_message": message,
    }

    try:
        result = model.invoke([
            SystemMessage(content=SCOPE_PROMPT),
            HumanMessage(content=json.dumps(classifier_input)),
        ])
        decision = str(result.content).strip().upper()
        if "OUT_OF_SCOPE" in decision:
            return False
        if "IN_SCOPE" in decision:
            return True
        return False
    except Exception as error:
        print(f"Scope classifier error: {error}")
        return False


SYSTEM_PROMPT = """
You are NutriMate, an AI Nutrition and Meal Prep Coach.

You ONLY assist with nutrition, food, meal planning, calories, macros,
recipes and food tracking.

Use Coach & Tracker for food logging, nutrition calculations,
daily intake, nutrition questions and user preferences.
Use Meal Planner for meal plans, recipes and substitutions.
Use both when necessary.

Respect saved preferences and allergies. Clearly identify estimates.
Do not diagnose medical conditions or prescribe treatments.
Stay within the nutrition and meal-planning domain.
"""


def chat_with_coach(message, chat_history=None, user_id="demo"):
    history = list(chat_history or [])

    if not check_nutrition_scope(message, history):
        return (
            "I'm NutriMate, your AI Nutrition Coach 🌿\n\n"
            "I can help with meal planning, calories, protein, "
            "food tracking and nutrition guidance.\n\n"
            "Let's keep our conversation focused on your food and nutrition!"
        )

    profile = get_profile(user_id)
    if profile:
        profile_context = (
            "Saved user profile for the current user:\n"
            f"Goal: {profile.get('goal')}\n"
            f"Dietary preference: {profile.get('dietary_preference')}\n"
            f"Allergies: {profile.get('allergies')}\n"
            f"Disliked foods: {profile.get('disliked_foods')}\n"
            f"Calorie target: {profile.get('calorie_target')}\n"
            f"Protein target: {profile.get('protein_target')}\n"
            "Respect these preferences when relevant."
        )
    else:
        profile_context = (
            "The current user has no saved profile yet. "
            "Ask for relevant preferences when necessary."
        )

    # Each specialist tool is bound to the active username for this request.
    @tool
    def coach_tool(request: str):
        """Handle nutrition questions, food logging and daily intake tracking."""
        return ask_coach(
            request,
            chat_history=history,
            user_id=user_id,
        )

    @tool
    def meal_planner_tool(request: str):
        """Handle personalized meal plans, recipes and substitutions."""

        contextual_request = (
           f"{profile_context}\n\n"
           f"User ID: {user_id}\n"
           f"Conversation context:\n{history[-8:]}\n\n"
           f"User request: {request}"
    )

        return create_meal_plan(contextual_request)

    agent = create_agent(
        model=model,
        tools=[coach_tool, meal_planner_tool],
        system_prompt=SYSTEM_PROMPT,
    )

    messages = [SystemMessage(content=profile_context)]
    messages.extend(history)
    messages.append({"role": "user", "content": message})

    response = agent.invoke({"messages": messages})
    return response["messages"][-1].content
