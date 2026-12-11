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
from tools.nutrition_calculator import calculate_nutrition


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
- Food, nutrition, calories, macros, protein, meal planning,
  recipes, cooking, food logging, dietary preferences,
  allergies, hydration and nutrition-related follow-ups.
- Greetings and thanks.

OUT_OF_SCOPE:
- Politics, coding, technology, unrelated general knowledge,
  entertainment, history, weather and unrelated mathematics.

Classify the latest message using conversation history.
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
        print(f"Scope decision: {decision!r}")   # temporary, remove later

        if "OUT_OF_SCOPE" in decision:
            return False

        # IN_SCOPE, or an empty/unclear answer: don't block the user
        return True

    except Exception as error:
        print(f"Scope classifier error: {error}")
        return True   # if the check itself fails, let the main agent answer


SYSTEM_PROMPT = """
You are NutriMate, an AI Nutrition and Meal Prep Coach.

SPECIALIST TOOLS:

1. coach_tool:
   - Nutrition questions
   - Calories and macros
   - Food logging
   - Daily food intake

2. meal_planner_tool:
   - Recipes
   - Breakfast, lunch and dinner suggestions
   - Daily and weekly meal plans
   - Cooking instructions
   - Ingredient substitutions

ROUTING:
- Recipe requests must use meal_planner_tool.
- Meal planning requests must use meal_planner_tool.
- Nutrition questions must use coach_tool.
- Food logging requests must use coach_tool.
- Food logging clarification answers must use coach_tool
  unless the application has already handled the clarification.
- Never invent successful food logging confirmations.

PERSONALIZATION:
Respect saved preferences, goals and allergies.
Clearly label estimated nutrition values.

Stay focused on nutrition and food.
Do not diagnose medical conditions or prescribe treatments.
"""


def get_message(item):

    if isinstance(item, dict):
        return (
            item.get("role", ""),
            str(item.get("content", ""))
        )

    return (
        getattr(item, "type", ""),
        str(getattr(item, "content", ""))
    )


def extract_quantity_grams(text):
    """Extract a clearly stated gram or kilogram quantity."""

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(kg|kgs|kilograms?|g|gm|gms|grams?)\b",
        text.lower()
    )

    if not match:
        return None

    quantity = float(match.group(1))
    unit = match.group(2)

    if unit in ("kg", "kgs", "kilogram", "kilograms"):
        quantity *= 1000

    return quantity


# ==================================================
# BEAN CLARIFICATION  (fixed)
# ==================================================

BEAN_QUESTION_PHRASES = [
    "which type of beans",
    "what type of beans",
    "which beans do you mean",
]

CONSUMPTION_PHRASES = [
    "i ate", "i had", "i consumed",
    "maine khaya", "maine khayi",
    "khaya hai", "khayi hain",
]

# Full names: safe to match anywhere in a message
BEAN_NAMES = {
    "kidney beans": ["kidney beans", "kidney bean", "rajma"],
    "black beans": ["black beans", "black bean"],
    "chickpeas": ["chickpeas", "chickpea", "chana", "chole"],
    "pinto beans": ["pinto beans", "pinto bean"],
    "navy beans": ["navy beans", "navy bean"],
    "white beans": ["white beans", "white bean"],
    "mung beans": ["mung beans", "moong beans", "moong", "mung"],
    "soybeans": ["soybeans", "soybean", "soya beans"],
}

# Short answers such as "kidney" or "black": only used when replying
# to the bean question, so "black pepper" elsewhere is never mistaken.
BEAN_SHORT = {
    "kidney beans": ["kidney"],
    "black beans": ["black"],
    "pinto beans": ["pinto"],
    "navy beans": ["navy"],
    "soybeans": ["soy", "soya"],
}


def get_bean_type(message, allow_short=False):
    """Identify the bean type provided by the user."""

    text = re.sub(r"[^a-z\s]", " ", message.lower())

    tables = [BEAN_NAMES] + ([BEAN_SHORT] if allow_short else [])

    for table in tables:
        for food_name, variations in table.items():
            for variation in variations:
                if re.search(rf"\b{re.escape(variation)}\b", text):
                    return food_name

    return None


def find_pending_bean_clarification(history):
    """
    Return the original "I ate ... beans" message, but ONLY when the
    assistant's most recent message was the bean question. Once the
    user moves on to something else, the clarification expires.
    """

    if len(history) < 2:
        return None

    last_role, last_content = get_message(history[-1])

    if last_role not in ("assistant", "ai"):
        return None

    if not any(p in last_content.lower() for p in BEAN_QUESTION_PHRASES):
        return None

    for previous in reversed(history[:-1]):

        role, content = get_message(previous)

        if role in ("user", "human"):

            text = content.lower()

            if "bean" in text and any(p in text for p in CONSUMPTION_PHRASES):
                return content

            return None

    return None


def handle_bean_clarification(message, history, user_id):
    """Complete a pending bean clarification and log the food once."""

    original_message = find_pending_bean_clarification(history)

    if not original_message:
        return None

    bean_type = get_bean_type(message, allow_short=True)

    # Not an answer to the question: let the normal flow handle the message.
    if not bean_type:
        return None

    quantity = extract_quantity_grams(original_message)

    if quantity is None:
        return f"Got it, {bean_type}. How many grams did you consume?"

    nutrition = calculate_nutrition(bean_type, quantity)

    if nutrition is None:
        return (
            f"I couldn't find reliable nutrition information "
            f"for {bean_type}. Nothing was logged."
        )

    if nutrition.get("needs_clarification"):
        return nutrition.get(
            "clarification_question",
            "Please clarify the food type."
        )

    saved_food = log_food(
        bean_type,
        quantity,
        user_id=user_id
    )

    if saved_food is None:
        return "Food could not be logged. Please try again."

    summary = get_daily_summary(user_id)

    return (
        f"Food logged successfully! 🌿\n\n"
        f"**{saved_food['food_name']}**\n"
        f"Quantity: {quantity} g\n"
        f"Calories: {saved_food['calories']} kcal\n"
        f"Protein: {saved_food['protein']} g\n"
        f"Carbs: {saved_food['carbs']} g\n"
        f"Fat: {saved_food['fat']} g\n\n"
        f"**Today's total intake:**\n"
        f"Calories: {summary['calories']} kcal\n"
        f"Protein: {summary['protein']} g\n"
        f"Carbs: {summary['carbs']} g\n"
        f"Fat: {summary['fat']} g"
    )


# ==================================================
# MAIN ENTRY POINT
# ==================================================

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

    # 1. Handle an answer to a pending bean clarification.
    clarification_response = handle_bean_clarification(
        message,
        history,
        user_id
    )

    if clarification_response is not None:
        return clarification_response

    # Detect generic beans before sending the request to the coach.
    current_text = message.lower().strip()

    generic_bean_words = {"bean", "beans"}

    is_generic_bean = (
        bool(set(current_text.split()) & generic_bean_words)
        and get_bean_type(current_text) is None
    )

    consumption_phrases = [
        "i ate", "i had", "i consumed",
        "i drank", "maine khaya", "maine khayi",
        "maine piya", "aaj khaya", "khaya hai",
        "khayi hain"
    ]

    is_consumption = any(
        phrase in current_text
        for phrase in consumption_phrases
    )

    if is_generic_bean and is_consumption:
        quantity = extract_quantity_grams(message)

        if quantity is None:
            return "How many grams of beans did you consume?"

        return (
            "Which type of beans did you eat? "
            "Kidney beans, black beans, chickpeas, or another type?"
        )

    recent_text = " ".join(
        get_message(item)[1]
        for item in history[-6:]
    ).lower()

    current_message = message.lower().strip()

    # 2. Identify meal-planning requests.
    meal_keywords = [
        "recipe", "recipes", "dinner", "breakfast",
        "lunch", "meal plan", "meal planning",
        "what should i eat", "what can i cook",
        "suggest a meal", "suggest a dish",
        "kya banaun", "khane mein kya",
        "pakistani style"
    ]

    # Do not route consumption statements to the meal planner.
    consumption_phrases = [
        "i ate", "i had", "i consumed",
        "i drank", "maine khaya",
        "maine khayi", "maine piya",
        "aaj khaya", "khaya hai", "khayi hain"
    ]

    is_consumption = any(
        phrase in current_message
        for phrase in consumption_phrases
    )

    pending_meal_request = any(
        phrase in recent_text
        for phrase in [
            "recipe", "dinner", "meal plan",
            "what to cook", "what can i cook"
        ]
    )

    is_meal_request = (
        not is_consumption
        and (
            any(
                keyword in current_message
                for keyword in meal_keywords
            )
            or (
                pending_meal_request
                and len(current_message.split()) < 15
            )
        )
    )

    # 3. Route meal requests directly to the meal planner.
    if is_meal_request:

        contextual_request = (
            f"{profile_context}\n\n"
            f"Previous conversation: {history[-6:]}\n\n"
            f"User's latest request: {message}\n\n"
            "Generate the actual requested meal or recipe. "
            "Include ingredients, quantities and instructions "
            "when a recipe is requested."
        )

        return create_meal_plan(contextual_request)

    # 4. Define specialist tools.
    @tool
    def coach_tool(request: str):
        """Handle nutrition questions, food logging and daily intake."""

        return ask_coach(
            request,
            chat_history=history,
            user_id=user_id
        )

    @tool
    def meal_planner_tool(request: str):
        """Handle recipes, meal plans and cooking suggestions."""

        contextual_request = (
            f"{profile_context}\n\n"
            f"User ID: {user_id}\n"
            f"Conversation context: {history[-8:]}\n\n"
            f"User request: {request}"
        )

        return create_meal_plan(contextual_request)

    # 5. Run the main conversational agent.
    agent = create_agent(
        model=model,
        tools=[coach_tool, meal_planner_tool],
        system_prompt=SYSTEM_PROMPT
    )

    messages = [SystemMessage(content=profile_context)]
    messages.extend(history)
    messages.append({
        "role": "user",
        "content": message
    })

    response = agent.invoke({"messages": messages})

    return response["messages"][-1].content
