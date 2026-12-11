
import os
import json
import re

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from agents.coach_agent import ask_coach
from agents.meal_planner import create_meal_plan
from database.user_profile import get_profile
from database.food_logger import log_food, get_daily_summary


load_dotenv()

model = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0,
)


SCOPE_PROMPT = """
You are a strict topic classifier for NutriMate.

Understand English, Urdu and Roman Urdu.

IN_SCOPE:
Food, nutrition, calories, macros, protein, meal planning,
recipes, cooking, food logging, dietary preferences,
allergies, hydration and nutrition-related follow-ups.
Greetings and thanks are also in scope.

OUT_OF_SCOPE:
Politics, coding, technology, unrelated general knowledge,
entertainment, history, weather and unrelated mathematics.

Classify the latest user message using conversation history.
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

        if isinstance(content, str) and role in (
            "user", "assistant", "human", "ai"
        ):
            recent_history.append({
                "role": role,
                "content": content
            })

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


FOOD_EXTRACTION_PROMPT = """
You extract food logging information for a nutrition tracking app.

Understand English, Urdu and Roman Urdu.

Determine whether the user is clearly saying that they ALREADY ate,
drank or consumed food.

Examples of consumption:
- I ate two boiled eggs.
- I had 100g rice.
- Maine 2 rotian khayi hain.
- Aaj chicken karahi khai.
- I drank 250 ml milk.

Not consumption:
- How many calories are in an egg?
- Give me an egg recipe.
- What should I eat today?
- I want to eat chicken tomorrow.
- How much protein does rice contain?

Return ONLY valid JSON in this exact structure:

{
  "is_consumption": false,
  "needs_clarification": false,
  "clarification_question": "",
  "items": [
    {
      "food_name": "egg",
      "quantity_grams": 100
    }
  ]
}

Rules:
1. Set is_consumption to true only for food already consumed.
2. Extract every consumed food item.
3. Convert quantities into grams.
4. Convert common units using reasonable estimates:
   - 1 large egg = 50g
   - 1 medium roti = 40g
   - 1 tablespoon = 15g
   - 1 teaspoon = 5g
   - 1 cup milk = 240g
5. If the quantity cannot reasonably be determined, set
   needs_clarification to true and provide a short question.
6. Do not invent food items or quantities.
7. If the message is not a consumption statement, return
   is_consumption false and an empty items list.
8. Do not treat recipe ingredients or suggested meals as consumed.
"""


def extract_food_log(message):
    try:
        result = model.invoke([
            SystemMessage(content=FOOD_EXTRACTION_PROMPT),
            HumanMessage(content=message),
        ])

        content = str(result.content).strip()

        # Remove Markdown code fences if the model adds them.
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)

        data = json.loads(content)

        if not isinstance(data, dict):
            return None

        if not data.get("is_consumption"):
            return None

        return data

    except Exception as error:
        print(f"Food extraction error: {error}")
        return None


SYSTEM_PROMPT = """
You are NutriMate, an AI Nutrition and Meal Prep Coach.

You have two specialist tools:

1. coach_tool:
   Use for nutrition questions, calorie calculations,
   macros and daily food intake.

2. meal_planner_tool:
   Use for recipes, cooking suggestions, meal plans
   and food substitutions.

IMPORTANT:
- Recipe and meal planning requests go to meal_planner_tool.
- Nutrition questions go to coach_tool.
- Food logging is handled separately by the application.
- Never claim food was logged unless the application confirms it.
- Respect saved preferences and allergies.
- Clearly label estimated nutrition values.

Stay focused on food and nutrition.
Do not diagnose medical conditions or prescribe treatments.
"""


def chat_with_coach(message, chat_history=None, user_id="demo"):

    history = list(chat_history or [])

    if not check_nutrition_scope(message, history):
        return (
            "I'm NutriMate, your AI Nutrition Coach 🌿\n\n"
            "I can help with meal planning, calories, protein, "
            "food tracking and nutrition guidance.\n\n"
            "Let's keep our conversation focused on food and nutrition!"
        )

    profile = get_profile(user_id)

    if profile:
        profile_context = (
            "Saved user profile:\n"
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
            "The user has no saved profile yet. "
            "Ask for preferences only when necessary."
        )

    # 1. Detect actual food consumption and extract items.
    food_data = extract_food_log(message)

    if food_data:

        if food_data.get("needs_clarification"):
            return (
                food_data.get("clarification_question")
                or "Please tell me the quantity you consumed."
            )

        items = food_data.get("items", [])

        if not items:
            return "Please tell me what food you consumed and its quantity."

        logged_items = []

        for item in items:
            food_name = item.get("food_name")
            quantity = item.get("quantity_grams")

            if (
                not food_name
                or not isinstance(quantity, (int, float))
                or quantity <= 0
            ):
                return (
                    "I couldn't determine the food quantity accurately. "
                    "Please clarify the amount you consumed."
                )

            nutrition = log_food(
                food_name,
                quantity,
                user_id=user_id
            )

            if nutrition is None:
                return (
                    f"I couldn't calculate the nutrition for "
                    f"{food_name}, so it was not logged."
                )

            logged_items.append(nutrition)

        summary = get_daily_summary(user_id)

        response = "Food logged successfully! 🌿\n\n"

        for item in logged_items:
            response += (
                f"**{item['food_name']}**\n"
                f"Calories: {item['calories']} kcal\n"
                f"Protein: {item['protein']} g\n"
                f"Carbs: {item['carbs']} g\n"
                f"Fat: {item['fat']} g\n\n"
            )

        response += (
            "**Today's total intake:**\n"
            f"Calories: {summary['calories']} kcal\n"
            f"Protein: {summary['protein']} g\n"
            f"Carbs: {summary['carbs']} g\n"
            f"Fat: {summary['fat']} g"
        )

        return response

    # 2. Detect meal-planning follow-ups.
    recent_messages = history[-6:]

    assistant_asked_meal_preferences = any(
        isinstance(item, dict)
        and item.get("role") in ("assistant", "ai")
        and any(
            phrase in str(item.get("content", "")).lower()
            for phrase in [
                "dietary preferences",
                "cuisine",
                "cooking time",
                "food allergies",
                "what ingredients",
                "meal preferences"
            ]
        )
        for item in recent_messages
    )

    # 3. Detect direct meal requests.
    current_message = message.lower().strip()

    meal_keywords = [
        "recipe", "recipes", "dinner", "breakfast",
        "lunch", "meal plan", "meal planning",
        "what should i eat", "what can i cook",
        "suggest a meal", "suggest a dish",
        "kya banaun", "khane mein kya",
        "pakistani style"
    ]

    is_direct_meal_request = any(
        keyword in current_message
        for keyword in meal_keywords
    )

    is_short_followup = (
        assistant_asked_meal_preferences
        and len(current_message.split()) <= 12
    )

    # 4. Route meal requests directly to the meal planner.
    if is_direct_meal_request or is_short_followup:

        contextual_request = (
            f"{profile_context}\n\n"
            f"Previous conversation: {recent_messages}\n\n"
            f"User's latest request: {message}\n\n"
            "Generate the actual requested meal or recipe. "
            "Include ingredients, quantities, instructions and "
            "estimated nutrition when a recipe is requested."
        )

        return create_meal_plan(contextual_request)

    # 5. Define specialist tools for other nutrition requests.
    @tool
    def coach_tool(request: str):
        """Handle nutrition questions, calculations and daily intake."""
        return ask_coach(
            request,
            chat_history=history,
            user_id=user_id,
        )

    @tool
    def meal_planner_tool(request: str):
        """Handle recipes, meal plans and cooking suggestions."""
        contextual_request = (
            f"{profile_context}\n\n"
            f"Conversation: {history[-8:]}\n\n"
            f"User request: {request}"
        )

        return create_meal_plan(contextual_request)

    # 6. Run the main conversational agent.
    agent = create_agent(
        model=model,
        tools=[coach_tool, meal_planner_tool],
        system_prompt=SYSTEM_PROMPT,
    )

    messages = [SystemMessage(content=profile_context)]
    messages.extend(history)
    messages.append({
        "role": "user",
        "content": message
    })

    response = agent.invoke({"messages": messages})

    return response["messages"][-1].content
