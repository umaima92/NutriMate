import base64
import inspect
import time
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from agents.orchestrator import chat_with_coach
from database.db import create_tables, get_connection, ensure_user
import extra_streamlit_components as stx
from database.user_profile import get_profile, save_profile
from database.food_logger import get_daily_summary
from tools.voice import transcribe_audio, text_to_speech


# ==================================================
# BRAND  (change the name here, it updates everywhere)
# ==================================================

BRAND = "NutriMate"
TAGLINE = "Your friendly food buddy"

# Mascot: a happy apple with a leaf. Plain SVG, no image files needed.
MASCOT = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<circle cx='32' cy='32' r='32' fill='#E3F4EA'/>"
    "<path d='M32 20C23 14 11 21 12 37c1 13 11 19 20 15 9 4 19-2 20-15 1-16-11-23-20-17z' fill='#EF7B5F'/>"
    "<ellipse cx='19' cy='30' rx='3' ry='5' fill='#fff' opacity='.35' transform='rotate(18 19 30)'/>"
    "<path d='M32 20c0-4 1-7 3-9' stroke='#17352B' stroke-width='2.2' stroke-linecap='round' fill='none'/>"
    "<path d='M34 17c0-8 7-11 14-10-1 8-6 12-14 10z' fill='#2E8B57'/>"
    "<circle cx='25' cy='36' r='3.2' fill='#17352B'/><circle cx='39' cy='36' r='3.2' fill='#17352B'/>"
    "<circle cx='26' cy='35' r='1' fill='#fff'/><circle cx='40' cy='35' r='1' fill='#fff'/>"
    "<ellipse cx='19' cy='43' rx='4' ry='2.6' fill='#F9B3A0'/><ellipse cx='45' cy='43' rx='4' ry='2.6' fill='#F9B3A0'/>"
    "<path d='M27 43q5 6 10 0' stroke='#17352B' stroke-width='2.4' stroke-linecap='round' fill='none'/>"
    "</svg>"
)


MASCOT_B64 = base64.b64encode(MASCOT.encode()).decode()


def mascot_img(size: int) -> str:
    return (
        f"<img src='data:image/svg+xml;base64,{MASCOT_B64}' "
        f"width='{size}' height='{size}' style='display:block'/>"
    )


# ==================================================
# PAGE SETUP
# ==================================================

st.set_page_config(
    page_title=f"{BRAND} · AI Nutrition Coach",
    page_icon="🍎",
    layout="centered",
    initial_sidebar_state="expanded",
)

create_tables()

NATIVE_MIC = "accept_audio" in inspect.signature(st.chat_input).parameters


# ==================================================
# DESIGN
# ==================================================

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700;800&display=swap');

:root {
    --pine: #17352B;  --pine-2: #1F4538;
    --leaf: #2E8B57;  --mint: #6FCF97;
    --saffron: #F2B84B;  --coral: #EF7B5F;
    --paper: #F4F7F2;  --ink: #1B2620;  --muted: #6B7A72;  --line: #E1E6DF;
}

html, body, .stApp, button, input, textarea, p, span, label { font-family: 'Figtree', sans-serif; }
.stApp, [data-testid="stBottom"] > div { background: var(--paper); }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { visibility: hidden; }
.block-container { max-width: 780px; padding-top: 1.4rem; padding-bottom: 8rem; }
h1 { font-weight: 800 !important; letter-spacing: -0.025em; color: var(--ink); line-height: 1.12 !important; }

/* ---------- SIDEBAR ---------- */
section[data-testid="stSidebar"], section[data-testid="stSidebar"] > div:first-child { background: var(--pine); }
section[data-testid="stSidebar"] * { color: #E6EFE9; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.12); }

.brand { display: flex; align-items: center; gap: .7rem; margin: .2rem 0 1.2rem; }
.brand-logo { width: 46px; height: 46px; border-radius: 14px; overflow: hidden; flex: none; }
.brand-name { font-size: 1.2rem; font-weight: 800; letter-spacing: -0.01em; line-height: 1.1; }
.brand-sub { font-size: .76rem; color: #A9BEB2 !important; }

.ring-wrap { display: flex; flex-direction: column; align-items: center; margin: .3rem 0; }
.ring-note { font-size: .85rem; color: #A9BEB2 !important; margin-top: .2rem; }
.stats { display: flex; gap: .5rem; margin: 1.1rem 0 .4rem; }
.stat { flex: 1; background: var(--pine-2); border-radius: 12px; padding: .65rem .3rem; text-align: center; }
.stat b { display: block; font-size: 1.05rem; }
.stat span { font-size: .72rem; color: #A9BEB2 !important; }
.dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: .3rem; }
.bar { height: 6px; border-radius: 6px; background: rgba(255,255,255,.12); margin: .8rem 0 .25rem; }
.bar > div { height: 100%; border-radius: 6px; background: var(--mint); }
.bar-label { font-size: .75rem; color: #A9BEB2 !important; }
.fine { font-size: .72rem; color: #8DA396 !important; line-height: 1.4; margin-top: 1rem; }

section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
    background: transparent; border: 1px solid rgba(255,255,255,.18); border-radius: 10px;
    min-height: auto; padding: .5rem .8rem; justify-content: flex-start; box-shadow: none;
}
section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
    background: rgba(255,255,255,.07); border-color: var(--mint);
}

/* ---------- FOOD LOG CLEAR CONFIRMATION ---------- */
.clear-log-confirm {
    background: #E8F0E9;
    border: 1px solid #C8D9CE;
    border-radius: 12px;
    padding: .8rem .9rem;
    margin: .65rem 0 .55rem;
}
.clear-log-title {
    color: #234438 !important;
    font-size: .9rem;
    font-weight: 700;
    margin-bottom: .25rem;
}
.clear-log-copy {
    color: #526B5E !important;
    font-size: .8rem;
    line-height: 1.45;
}

/* ---------- WELCOME ---------- */
.hero { display: flex; align-items: center; gap: 1rem; margin: 1.5rem 0 1.2rem; }
.hero-face { width: 92px; height: 92px; flex: none; border-radius: 50%;
             box-shadow: 0 10px 30px rgba(46,139,87,.25); animation: bob 3.2s ease-in-out infinite; }
.hero-bubble { background: #fff; border: 1px solid var(--line); border-radius: 18px 18px 18px 4px;
               padding: .8rem 1.1rem; font-weight: 600; color: var(--ink);
               box-shadow: 0 4px 16px rgba(23,53,43,.07); }
@keyframes bob { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }

/* top bar once chatting */
.topbar { display: flex; align-items: center; gap: .75rem; padding: .2rem 0 1rem; }
.topbar-face { width: 42px; height: 42px; border-radius: 50%; overflow: hidden; }
.topbar b { font-size: 1.05rem; font-weight: 800; color: var(--ink); display: block; line-height: 1.1; }
.topbar span { font-size: .8rem; color: var(--muted); }
.live { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--mint);
        margin-right: .35rem; box-shadow: 0 0 0 3px rgba(111,207,151,.3); }

/* round speaker button */
[class*="st-key-speak_"] button {
    min-height: 0 !important; width: 36px; height: 36px; padding: 0 !important;
    border-radius: 50% !important; justify-content: center !important;
    background: #EEF4EF !important; border: none !important; box-shadow: none !important;
    color: var(--leaf) !important;
}
[class*="st-key-speak_"] button:hover { background: #DDEBE1 !important; transform: none !important; }

div[data-testid="stPopover"] > button { border-radius: 999px; padding: .4rem 1rem; border: 1px solid var(--line); background: #fff; }

/* ---------- CHAT ---------- */
[data-testid="stChatMessage"] {
    background: #fff; border: 1px solid var(--line); border-radius: 20px 20px 20px 6px;
    padding: 1.1rem 1.3rem; margin-bottom: 1rem; box-shadow: 0 4px 18px rgba(23,53,43,.06);
}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { line-height: 1.6; }

/* mascot avatar */
[data-testid="stChatMessageAvatarCustom"], [data-testid="stChatMessageAvatarImage"],
[data-testid="stChatMessage"] img {
    width: 42px !important; height: 42px !important; border-radius: 50% !important;
    background: transparent !important;
}

/* your messages: solid green bubble on the right, no avatar */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: var(--leaf); border: none; border-radius: 20px 20px 6px 20px;
    width: fit-content; max-width: 80%; margin-left: auto; padding: .75rem 1.3rem;
    box-shadow: 0 6px 18px rgba(46,139,87,.28);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) * { color: #fff; }
[data-testid="stChatMessageAvatarUser"] { display: none !important; }

/* input pill */
[data-testid="stChatInput"] {
    border-radius: 999px; background: #fff; border: 1px solid var(--line);
    box-shadow: 0 8px 28px rgba(23,53,43,.12);
}
[data-testid="stChatInput"] > div, [data-testid="stChatInput"] textarea { background: #fff !important; }
[data-testid="stChatInput"]:focus-within { border-color: var(--leaf); }

/* profile calculator */
div[data-testid="stExpander"] { border: 1px solid var(--line); border-radius: 12px; background: #F8FAF7; }
</style>
""",
    unsafe_allow_html=True,
)


# ==================================================
# STATE AND CONSTANTS
# ==================================================

for key, default in {
    "messages": [],
    "audio": {},
    "autoplay": None,
    "calculated_calories": None,
    "calculated_protein": None,
    "maintenance_calories": None,
}.items():
    st.session_state.setdefault(key, default)

# --------------------------------------------------
# AUTOMATIC BROWSER IDENTITY
# A persistent browser cookie reconnects returning visitors to their profile.
# It is a convenience identifier, not secure authentication.
# --------------------------------------------------
cookie_manager = stx.CookieManager(key="nutrimate_identity_cookie")
COOKIE_NAME = "nutrimate_browser_id"

browser_id = cookie_manager.get(COOKIE_NAME)

# Keep the generated ID in this Streamlit session while the browser component
# finishes writing the cookie on the client side.
if not browser_id:
    browser_id = st.session_state.get("pending_browser_id")

if not browser_id:
    browser_id = str(uuid.uuid4())
    st.session_state.pending_browser_id = browser_id
    cookie_manager.set(
        COOKIE_NAME, browser_id, max_age=60 * 60 * 24 * 365,
        path="/", same_site="lax", secure=False,
    )

try:
    browser_id = str(uuid.UUID(str(browser_id)))
except (ValueError, TypeError, AttributeError):
    browser_id = str(uuid.uuid4())
    st.session_state.pending_browser_id = browser_id
    cookie_manager.set(
        COOKIE_NAME, browser_id, max_age=60 * 60 * 24 * 365,
       path="/", same_site="lax", secure=False,
    )

user_id = ensure_user(browser_id)
st.session_state.user_id = user_id

GOALS = ["Weight loss", "Weight gain", "Muscle building", "Healthy eating", "Maintenance"]

SUGGESTIONS = [
    (":material/restaurant_menu:", "Plan my meals for today"),
    (":material/target:", "Set my daily calorie & macro goals"),
    (":material/fitness_center:", "Suggest a high-protein dinner"),
    (":material/analytics:", "Review my nutrition so far today"),
]


ACTIVITY_LEVELS = [
    "Sedentary (little or no exercise)",
    "Lightly active (1-3 days/week)",
    "Moderately active (3-5 days/week)",
    "Very active (6-7 days/week)",
    "Extra active (intense exercise/physical job)",
]
ACTIVITY_FACTORS = dict(zip(ACTIVITY_LEVELS, [1.2, 1.375, 1.55, 1.725, 1.9]))

# ==================================================
# HELPERS
# ==================================================

def greeting():
    hour = datetime.now().hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"




def ask_coach(message):

    try:
        return chat_with_coach(
            message,
            chat_history=st.session_state.messages,
            user_id=user_id,
        )

    except Exception as error:
        return (
            "Sorry, I couldn't process that. "
            f"Please try again.\n\n`{error}`"
        )


def typewriter(text):
    """Reveal the reply word by word so it feels alive."""
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.012)


def calculate_nutrition_targets(sex, age, weight, height, activity, goal):
    """Mifflin-St Jeor BMR, activity multiplier, then goal adjustment."""
    bmr = 10 * weight + 6.25 * height - 5 * age + (5 if sex == "Male" else -161)
    maintenance = bmr * ACTIVITY_FACTORS[activity]

    calorie_adjust = {"Weight loss": 0.85, "Weight gain": 1.10, "Muscle building": 1.05,
                      "Healthy eating": 1.0, "Maintenance": 1.0}
    protein_per_kg = {"Weight loss": 1.6, "Weight gain": 1.6, "Muscle building": 1.8,
                      "Healthy eating": 1.2, "Maintenance": 1.2}

    return {
        "bmr": round(bmr),
        "maintenance_calories": round(maintenance),
        "calories": round(maintenance * calorie_adjust[goal] / 50) * 50,
        "protein": round(weight * protein_per_kg[goal]),
    }


def calorie_ring(eaten, target):
    radius = 52
    circumference = 2 * 3.14159 * radius
    pct = min(eaten / target, 1.0) if target else 0
    over = bool(target) and eaten > target
    color = "#F2B84B" if over else "#6FCF97"
    offset = circumference * (1 - pct)
    sub = f"of {target:,.0f} kcal" if target else "kcal today"

    svg = (
        "<svg width='160' height='160' viewBox='0 0 130 130'>"
        f"<circle cx='65' cy='65' r='{radius}' fill='none' stroke='rgba(255,255,255,.12)' stroke-width='10'/>"
        f"<circle cx='65' cy='65' r='{radius}' fill='none' stroke='{color}' stroke-width='10' "
        f"stroke-linecap='round' stroke-dasharray='{circumference:.1f}' stroke-dashoffset='{offset:.1f}' "
        "transform='rotate(-90 65 65)'/>"
        f"<text x='65' y='64' text-anchor='middle' font-size='26' font-weight='700' fill='#fff'>{eaten:,.0f}</text>"
        f"<text x='65' y='82' text-anchor='middle' font-size='9.5' fill='#A9BEB2'>{sub}</text>"
        "</svg>"
    )

    if target:
        left = target - eaten
        note = f"{left:,.0f} kcal left" if left >= 0 else f"{-left:,.0f} kcal over"
    else:
        note = "Set a target in your profile"

    return f"<div class='ring-wrap'>{svg}<div class='ring-note'>{note}</div></div>"


def speak_button(index, text):
    """Round speaker under a reply. Audio is generated only when clicked."""
    if st.button(":material/volume_up:", key=f"speak_{index}", help="Listen to this reply"):
        try:
            with st.spinner("Preparing audio..."):
                st.session_state.audio[index] = Path(text_to_speech(text)).read_bytes()
                st.session_state.autoplay = index
        except Exception as error:
            st.error(f"Couldn't generate audio: {error}")

    data = st.session_state.audio.get(index)
    if data:
        play = st.session_state.autoplay == index
        try:
            st.audio(data, format="audio/mp3", autoplay=play)
        except TypeError:
            st.audio(data, format="audio/mp3")
        if play:
            st.session_state.autoplay = None


# ==================================================
# PROFILE DIALOG
# ==================================================

@st.dialog("Your profile")
def profile_dialog(user_id):
    profile = get_profile(user_id) or {}
    st.caption("Your nutrition preferences and daily targets.")

    saved_goal = profile.get("goal")
    goal = st.selectbox(
        "Your goal", GOALS,
        index=GOALS.index(saved_goal) if saved_goal in GOALS else None,
        placeholder="Choose your goal", key="profile_goal",
    )
    dietary_preference = st.text_input(
        "Diet style", value=profile.get("dietary_preference") or "",
        placeholder="e.g. Pakistani, vegetarian", key="profile_diet",
    )
    allergies = st.text_input(
        "Allergies", value=profile.get("allergies") or "",
        placeholder="e.g. peanuts, lactose", key="profile_allergies",
    )
    disliked_foods = st.text_input(
        "Foods you avoid", value=profile.get("disliked_foods") or "",
        placeholder="e.g. oats", key="profile_disliked",
    )

    st.divider()
    st.markdown("### Your daily nutrition targets")
    st.caption("Already know your targets? Enter them below. Not sure? Let us calculate them for you.")

    with st.expander("✨ Not sure about your daily needs?"):
        st.caption("Answer a few questions to estimate your daily calorie and protein needs.")

        sex = st.selectbox("Sex used for the calorie equation", ["Female", "Male"], key="calc_sex")
        age = st.number_input("Age (years)", min_value=18, max_value=100, value=25, key="calc_age")
        weight = st.number_input("Current weight (kg)", min_value=25.0, max_value=300.0,
                                 value=60.0, step=0.5, key="calc_weight")
        height = st.number_input("Height (cm)", min_value=100.0, max_value=250.0,
                                 value=165.0, step=0.5, key="calc_height")
        activity = st.selectbox("Activity level", ACTIVITY_LEVELS, key="calc_activity")

        if st.button("Calculate my daily needs", type="primary", use_container_width=True):
            if not goal:
                st.warning("Please select your nutrition goal first.")
            else:
                results = calculate_nutrition_targets(sex, age, weight, height, activity, goal)
                st.session_state["maintenance_calories"] = results["maintenance_calories"]
                st.session_state["calculated_calories"] = results["calories"]
                st.session_state["calculated_protein"] = results["protein"]
                st.session_state["final_calorie_target"] = results["calories"]
                st.session_state["final_protein_target"] = results["protein"]
                # fragment rerun keeps the dialog open (a full rerun would close it)
                st.rerun(scope="fragment")

    calc_cal = st.session_state.get("calculated_calories")
    calc_pro = st.session_state.get("calculated_protein")
    maintenance = st.session_state.get("maintenance_calories")

    if calc_cal is not None and calc_pro is not None:
        st.success("Your estimated nutrition targets are ready!")

        c1, c2 = st.columns(2)
        c1.metric(
            "Maintenance calories",
            f"{maintenance:,} kcal" if maintenance is not None else "—"
        )
        c2.metric("Your daily calorie target", f"{calc_cal:,} kcal")

        st.metric("Estimated daily protein", f"{calc_pro} g")

        st.caption(
            "Maintenance calories are the estimated calories needed "
            "to maintain your current weight. Your daily target is "
            "adjusted according to your selected goal."
        )
        st.caption("You can edit your targets below before saving.")

    st.session_state.setdefault("final_calorie_target", int(profile.get("calorie_target") or 0))
    st.session_state.setdefault("final_protein_target", int(profile.get("protein_target") or 0))

    c1, c2 = st.columns(2)
    calorie_target = c1.number_input("Daily calories (kcal)", min_value=0, max_value=10000,
                                     step=50, key="final_calorie_target")
    protein_target = c2.number_input("Daily protein (g)", min_value=0, max_value=500,
                                     step=5, key="final_protein_target")
    st.caption("Leave targets at 0 if you don't want to set them.")

    if st.button("Save my profile", type="primary", use_container_width=True):
        if not goal:
            st.warning("Please select your goal.")
        else:
            save_profile(
                goal=goal,
                dietary_preference=dietary_preference or None,
                allergies=allergies or None,
                disliked_foods=disliked_foods or None,
                calorie_target=calorie_target or None,
                protein_target=protein_target or None,
                user_id=user_id,
            )
            for k in (
                "calculated_calories",
                "calculated_protein",
                "maintenance_calories",
                "final_calorie_target",
                "final_protein_target"
            ):
                st.session_state.pop(k, None)
            st.rerun()


# ==================================================
# SIDEBAR
# ==================================================

profile = get_profile(user_id) or {}
summary = get_daily_summary(user_id) or {}

cal = float(summary.get("calories", 0) or 0)
protein = float(summary.get("protein", 0) or 0)
carbs = float(summary.get("carbs", 0) or 0)
fat = float(summary.get("fat", 0) or 0)
cal_target = profile.get("calorie_target")
protein_target = profile.get("protein_target")

with st.sidebar:
    st.markdown(
        f"<div class='brand'><div class='brand-logo'>{mascot_img(46)}</div>"
        f"<div><div class='brand-name'>{BRAND}</div>"
        f"<div class='brand-sub'>{datetime.now():%A, %d %B}</div></div></div>",
        unsafe_allow_html=True,
    )

    st.markdown(calorie_ring(cal, cal_target), unsafe_allow_html=True)

    st.markdown(
        "<div class='stats'>"
        f"<div class='stat'><b>{protein:.0f} g</b><span><i class='dot' style='background:#6FCF97'></i>Protein</span></div>"
        f"<div class='stat'><b>{carbs:.0f} g</b><span><i class='dot' style='background:#F2B84B'></i>Carbs</span></div>"
        f"<div class='stat'><b>{fat:.0f} g</b><span><i class='dot' style='background:#EF7B5F'></i>Fat</span></div>"
        "</div>",
        unsafe_allow_html=True,
    )

    if protein_target:
        pct = min(protein / protein_target, 1.0) * 100
        st.markdown(
            f"<div class='bar'><div style='width:{pct:.0f}%'></div></div>"
            f"<div class='bar-label'>Protein goal: {protein:.0f} of {protein_target:.0f} g</div>",
            unsafe_allow_html=True,
        )

    st.write("")
    st.divider()

    if st.button(":material/tune:  Edit profile", use_container_width=True):
        profile_dialog(user_id)
    if st.button(":material/delete:  Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.audio = {}
        st.rerun()

    if st.button(":material/delete_sweep:  Clear today's food log", use_container_width=True):
        st.session_state.confirm_clear_food_log = True

    if st.session_state.get("confirm_clear_food_log", False):
        st.markdown(
            """
            <div class="clear-log-confirm">
                <div class="clear-log-title">Clear today's food log?</div>
                <div class="clear-log-copy">
                    This will permanently delete all food entries logged today.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        confirm_col, cancel_col = st.columns(2)

        if confirm_col.button("Yes, clear", type="primary", use_container_width=True):
            connection = get_connection()
            connection.execute(
                """
                DELETE FROM food_logs
                WHERE user_id = ? AND log_date = date('now', 'localtime')
                """,
                (user_id,),
            )
            connection.commit()
            connection.close()

            st.session_state.confirm_clear_food_log = False
            st.success("Today's food log has been cleared!")
            st.rerun()

        if cancel_col.button("Cancel", use_container_width=True):
            st.session_state.confirm_clear_food_log = False
            st.rerun()

    st.markdown(
        "<div class='fine'>Values are estimates, especially for homemade dishes. "
        "General guidance, not medical advice.</div>",
        unsafe_allow_html=True,
    )


# ==================================================
# MAIN
# ==================================================

pending = None
has_chat = bool(st.session_state.messages)

# Older Streamlit: voice recorder in a pill at the top right
if not NATIVE_MIC:
    _, voice_col = st.columns([5, 1.3])
    with voice_col.popover(":material/mic: Voice", use_container_width=True):
        audio = st.audio_input("Record your question")
        if audio and st.button("Send voice message", type="primary"):
            try:
                with st.spinner("Listening..."):
                    pending = transcribe_audio(audio)
            except Exception as error:
                st.error(f"Couldn't read that recording: {error}")

if not has_chat:
    st.markdown(
        f"<h1>{greeting()}.<br>What are we eating today?</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div class='hero'><div class='hero-face'>{mascot_img(92)}</div>"
        f"<div class='hero-bubble'>Hi, I'm {BRAND}! your AI nutrition coach! Ready to make healthy eating simple? Tell me your goals or ask me anything about your meals to get started.</div></div>",
        unsafe_allow_html=True,
    )
    st.write("")

    cols = st.columns(2)
    for i, (icon, text) in enumerate(SUGGESTIONS):
        if cols[i % 2].button(
            f"{icon}  {text}", key=f"suggestion_{i}", use_container_width=True
        ):
            pending = text

else:
    st.markdown(
        f"<div class='topbar'><div class='topbar-face'>{mascot_img(42)}</div>"
        f"<div><b>{BRAND}</b><span><i class='live'></i>Online · {TAGLINE}</span></div></div>",
        unsafe_allow_html=True,
    )

    last = len(st.session_state.messages) - 1
    for i, msg in enumerate(st.session_state.messages):
        if msg["role"] == "assistant":
            with st.chat_message("assistant", avatar=MASCOT):
                st.markdown(msg["content"])
                speak_button(i, msg["content"])
        else:
            with st.chat_message("user"):
                st.markdown(msg["content"])


placeholder = "Ask a question, log a meal, or plan your day..."
if NATIVE_MIC:
    value = st.chat_input(placeholder, accept_audio=True)
    typed = None
    if value:
        typed = value.text or None
        if not typed and value.audio:
            try:
                with st.spinner("Listening..."):
                    typed = transcribe_audio(value.audio)
            except Exception as error:
                st.error(f"Couldn't read that recording: {error}")
else:
    typed = st.chat_input(placeholder)

prompt = typed or pending

if prompt and prompt.strip():
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar=MASCOT):
        with st.spinner(f"{BRAND} is thinking..."):
            reply = ask_coach(prompt)
        st.write_stream(typewriter(reply))

    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.rerun()
