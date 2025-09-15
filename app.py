from flask import Flask, render_template, request, jsonify, session
import datetime
import os
import socket
import platform
import wikipedia
import requests
import json
import random
import os
import pyodbc
import sqlite3
import re
import pyodbc
import difflib
from bs4 import BeautifulSoup
from urllib.parse import quote_plus



# --- Flask app ---
app = Flask(__name__,
template_folder="template")
app.secret_key = os.urandom(24)  # session handling

# --- Smalltalk responses ---
smalltalk_responses = {
    "hello": ["Hi there 👋🏽", "Hello! How’s your day going?", "Hey! 🙂", "Yo! What’s up?", "Greetings 🌿", "Hi hi 😁"],
    "hii": ["Whats Up 😃", "Hello! How’s your day going? 😎", "Hey! 🙂"],
    "i am": ["That’s Great😃", "Really 😃"],
    "how are you": ["I’m doing great, thanks for asking! 💫", "All good here 😄", "Feeling awesome today 🚀"],
    "what is your name": ["I’m Mini jeto 🤎", "They call me Mini jeto 🌿"],
    "who are you": ["I'm jeto your onboarding process assistant 🙂", "I’m jeto 🪴 Nice to meet you"],
    "who created you": ["🥳 Hamilton Mwangi 🎊"],
    "who is your creator": ["🥳 Hamilton Mwangi 🎊"],
    "what can you do": ["Tell time ⏰, date 📅, search videos on YouTube 🎵, help with College Registration, 🌐Orientation and 🏥Emergency"],
    "thank you": ["Anytime 🤗", "You’re most welcome 💯", "No worries! 😎", "Happy to help 🌸", "Glad I could assist 😄"],
    "good morning": ["Morning 🌞", "Rise and shine ✨", "Top of the morning to you ☕", "Good vibes only today 😁"],
    "good night": ["Good night 🌙", "Sweet dreams ✨", "Sleep well 😴", "Catch you tomorrow 🌌"],
    "bye": ["See you later 👋🏽", "Take care 🌿", "Goodbye for now ✨", "Catch you soon 🚀"],
    "lol": ["😂", "🤣 You got me", "That’s funny 😅", "Haha, true one!"],
    "bored": ["Want me to tell you something random? 🤔", "We could play 20 questions 🎲", "How about a fun fact? 📚"],
    "fun fact": ["Did you know? Honey never spoils 🍯", "Octopuses have three hearts 🐙", "Bananas are berries, but strawberries aren’t 🍌🍓"],
    "weather": ["I’m not a weather app, but I bet it’s sunny somewhere 🌞", "Rain or shine, I’m here 🌧🌞"],
    "joke": [
        "Why don’t skeletons fight? They don’t have the guts 😂",
        "Parallel lines have so much in common… too bad they’ll never meet 😅",
        "Why did the computer go to the doctor? It caught a virus 🤖🤒"
    ]
}

# --- Simple preference profile ---
PROFILE_FILE = "user_profile.json"

def load_profile():
    try:
        with open(PROFILE_FILE, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"tone": "friendly", "depth": "detailed", "likes_emojis": True, "topics": {}}

def save_profile(profile):
    with open(PROFILE_FILE, "w") as f:
        json.dump(profile, f, indent=4)

def update_profile(user_input):
    profile = load_profile()
    ul = user_input.lower()
    if "analytical" in ul: profile["tone"] = "analytical"
    elif "friendly" in ul: profile["tone"] = "friendly"
    elif "playful" in ul: profile["tone"] = "playful"
    if "no emoji" in ul: profile["likes_emojis"] = False
    elif "use emoji" in ul: profile["likes_emojis"] = True
    save_profile(profile)

# --- Smalltalk (with fuzzy) ---
def get_smalltalk_response(user_message):
    m = user_message.lower().strip()
    if m in smalltalk_responses:
        return random.choice(smalltalk_responses[m])
    closest = difflib.get_close_matches(m, smalltalk_responses.keys(), n=1, cutoff=0.6)
    if closest:
        return random.choice(smalltalk_responses[closest[0]])
    return None

# --- Utility commands ---
def jeto_time(profile):
    now = datetime.datetime.now().strftime("%H:%M:%S")
    tone = profile.get("tone", "friendly")
    if tone == "friendly": return f"⏰ It’s {now}, hope you’re doing great 😄"
    if tone == "analytical": return f"System time: {now}"
    return f"Tick-tock ⏰—it’s {now} 😏"

def jeto_date(profile):
    today = datetime.datetime.now().strftime("%A, %d %B %Y")
    tone = profile.get("tone", "friendly")
    use_emojis = profile.get("likes_emojis", True)
    if tone == "playful": return f"📅 Drum roll… it’s {today}! 🎉" if use_emojis else f"It’s {today}!"
    if tone == "analytical": return f"Date: {today}"
    return f"📅 Today is {today}" if use_emojis else f"Today is {today}"

def jeto_system_info():
    user_name = None
    try:
        user_name = os.getlogin()
    except Exception:
        user_name = "unknown"
    return f"System: {platform.system()} {platform.release()} | User: {user_name}"

def jeto_open_file(user_input):
    # Windows-only helper scanning a Desktop path (adjust to your machine)
    triggers = ["open file", "launch file", "start file"]
    if any(t in user_input.lower() for t in triggers):
        filename = user_input
        for t in triggers: filename = filename.replace(t, "").strip()
        search_root = os.path.expanduser("~/Desktop")
        for root, _, files in os.walk(search_root):
            for f in files:
                if filename.lower() == f.lower():
                    try:
                        os.startfile(os.path.join(root, f))
                        return f"Opening {f}..."
                    except Exception:
                        return "Couldn’t open that file on this system."
        return "File not found!"
    return None

# --- Music / YouTube embed ---
def rava_play_song(song):
    if song:
        query = quote_plus(song)
        embed_url = f"https://www.youtube.com/embed?listType=search&list={query}&autoplay=1"
        return {
            "type": "video",
            "message": f"Playing '{song}' 🎵",
            "url": embed_url
        }
    return {"type": "text", "message": "Please tell me the name of the song to play."}
    
# --- Wikipedia / Google quick lookups ---
def rava_lookup(query, profile):
    responses = []

    # Google
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        url = f"https://www.google.com/search?q={quote_plus(query)}"
        response = requests.get(url, headers=headers, timeout=6)
        soup = BeautifulSoup(response.text, "html.parser")
        el = soup.find("div", class_="BNeawe")
        snippet = el.text.strip() if el else None
        if snippet:
            responses.append(format_lookup_response("google", query, snippet, profile))
    except Exception:
        responses.append("⚠ Google search failed.")

    # Wikipedia
    try:
        summary = wikipedia.summary(query, sentences=2, auto_suggest=True, redirect=True)
        responses.append(format_lookup_response("wikipedia", query, summary, profile))
    except wikipedia.DisambiguationError as e:
        options = ", ".join(e.options[:5])
        responses.append(f"Wikipedia has multiple entries for {query}: {options}")
    except wikipedia.PageError:
        responses.append(f"Wikipedia has no page for '{query}' 😅")
    except Exception:
        responses.append("⚠ Wikipedia lookup failed.")

    return "\n\n".join(responses)

search_state = {}

def rava_search_flow(user_message, user_id="4"):
    profile = load_profile()

    # Cancel flow
    if user_message.strip().lower() in ["cancel", "exit", "stop"]:
        search_state.pop(user_id, None)
        return "❌ Search cancelled."

    state = search_state.get(user_id, {"step": None})

    # Step 1: trigger
    if state["step"] is None:
        if user_message.lower() != "search":
            return None
        state["step"] = "query"
        search_state[user_id] = state
        return "🔎 What would you like me to search?"

    # Step 2: handle query
    if state["step"] == "query":
        query = user_message.strip()
        if not query:
            return "Please type something to search 🙂"
        # Do combined lookup
        result = rava_lookup(query, profile)
        search_state.pop(user_id, None)
        return result

def format_lookup_response(source, query, text, profile):
    """Format responses naturally depending on tone + source."""
    tone = profile.get("tone", "friendly")
    use_emojis = profile.get("likes_emojis", True)

    if source == "google":
        if tone == "playful":
            return f"🔎 Google says this about {query}: {text} 😏" if use_emojis else f"Google says: {text}"
        elif tone == "analytical":
            return f"📊 From Google search on '{query}': {text}"
        else:
            return f"I looked it up on Google: {text}" + (" 🌐" if use_emojis else "")

    elif source == "wikipedia":
        if tone == "playful":
            return f"✨ Fun fact about {query}: {text} 😉" if use_emojis else f"Fun fact about {query}: {text}"
        elif tone == "analytical":
            return f"📖 According to Wikipedia, here’s the summary on '{query}': {text}"
        else:
            return f"Here’s what I found on {query}: {text}" + (" 🌿" if use_emojis else "")

    return text

# --- Property flows (state machines) ---
registration_state = {}
verification_state = {}
tourism_state = {}


# --- Temporary registration state ---


registration_state = {}

# Validators
def is_valid_email(email):
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

def is_valid_phone(phone):
    return re.match(r"^\+?\d{7,15}$", phone)

def is_valid_date(date_str):
    return re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", date_str)

# Save to Access DB
def save_student_to_access(data):
    db_path = r"C:\GondriveX\Collection AI\jeto-AI\db\Students1.accdb"
    conn = pyodbc.connect(r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=' + db_path)
    cur = conn.cursor()

    # Create table if it doesn't exist
    try:
        cur.execute("""
            CREATE TABLE students (
                id AUTOINCREMENT PRIMARY KEY,
                full_name TEXT,
                dob TEXT,
                gender TEXT,
                nationality TEXT,
                phone TEXT,
                email TEXT,
                postal TEXT,
                emergency TEXT,
                education TEXT,
                subjects TEXT,
                medical TEXT,
                accommodation TEXT,
                sponsor TEXT
            )
        """)
        conn.commit()
    except:
        pass  # table exists

    cur.execute("""
        INSERT INTO students (
            full_name, dob, gender, nationality, phone, email, postal,
            emergency, education, subjects, medical, accommodation, sponsor
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data.get("full_name"),
        data.get("dob"),
        data.get("gender"),
        data.get("nationality"),
        data.get("phone"),
        data.get("email"),
        data.get("postal"),
        data.get("emergency"),
        data.get("education"),
        ", ".join(data.get("subjects", [])),
        data.get("medical"),
        data.get("accommodation"),
        data.get("sponsor")
    ))

    conn.commit()
    conn.close()


def jeto_student_intake_register(user_message, user_id="1"):
    if user_message.strip().lower() in ["cancel", "exit", "stop"]:
        registration_state.pop(user_id, None)
        return "❌ Student intake registration cancelled."

    state = registration_state.get(user_id, {"step": None, "data": {}})

    # --- Step 0: Command ---
    if state["step"] is None:
        if user_message.strip().lower() != "register student":
            return "Command not recognized. Try 'register student'"
        state["step"] = "full_name"
        registration_state[user_id] = state
        return "Enter Full Name (as per birth certificate):"

    # --- Full Name ---
    if state["step"] == "full_name":
        state["data"]["full_name"] = user_message.strip()
        state["step"] = "dob"
        registration_state[user_id] = state
        return "Enter Date of Birth (dd/mm/yyyy):"

    # --- Date of Birth ---
    if state["step"] == "dob":
        if not is_valid_date(user_message.strip()):
            return "Invalid date format! Use dd/mm/yyyy:"
        state["data"]["dob"] = user_message.strip()
        state["step"] = "gender"
        registration_state[user_id] = state
        return {"type": "button", "label": "Select Gender:", "options": ["Male", "Female"]}

    # --- Gender ---
    if state["step"] == "gender":
        if user_message.strip().capitalize() not in ["Male", "Female"]:
            return {"type": "button", "label": "Select Gender:", "options": ["Male", "Female"]}
        state["data"]["gender"] = user_message.strip().capitalize()
        state["step"] = "nationality"
        registration_state[user_id] = state
        return "Enter Nationality:"

    # --- Nationality ---
    if state["step"] == "nationality":
        state["data"]["nationality"] = user_message.strip()
        state["step"] = "phone"
        registration_state[user_id] = state
        return "Enter Phone Number (digits only, include country code if any):"

    # --- Phone ---
    if state["step"] == "phone":
        if not is_valid_phone(user_message.strip()):
            return "Invalid phone! Enter again:"
        state["data"]["phone"] = user_message.strip()
        state["step"] = "email"
        registration_state[user_id] = state
        return "Enter Email Address:"

    # --- Email ---
    if state["step"] == "email":
        if not is_valid_email(user_message.strip()):
            return "Invalid email! Enter again:"
        state["data"]["email"] = user_message.strip()
        state["step"] = "postal"
        registration_state[user_id] = state
        return "Enter Postal Address (Optional):"

    # --- Postal Address ---
    if state["step"] == "postal":
        state["data"]["postal"] = user_message.strip()
        state["step"] = "emergency"
        registration_state[user_id] = state
        return "Enter Emergency Contact (Name, Relation, Phone):"

    # --- Emergency Contact ---
    if state["step"] == "emergency":
        state["data"]["emergency"] = user_message.strip()
        state["step"] = "education"
        registration_state[user_id] = state
        return "Enter High School / Previous Education Details:"

    # --- Education ---
    if state["step"] == "education":
        state["data"]["education"] = user_message.strip()
        state["step"] = "subjects"
        registration_state[user_id] = state
        return {"type": "button", "label": "Select Subjects (pick one at a time):",
                "options": ["Math", "English", "Chemistry", "Geography", "History", "Biology", "CRE"]}

    # --- Subjects ---
    if state["step"] == "subjects":
        all_subjects = ["Math", "English", "Chemistry", "Geography", "History", "Biology", "CRE"]
        selected_subjects = state["data"].get("subjects", [])
        remaining_options = [s for s in all_subjects if s not in selected_subjects]

        if user_message.strip() not in remaining_options:
            return {"type": "button", "label": f"Select {len(remaining_options)} more subjects:", "options": remaining_options}

        state["data"].setdefault("subjects", []).append(user_message.strip())

        if len(state["data"]["subjects"]) < 6:
            registration_state[user_id] = state
            remaining = 6 - len(state["data"]["subjects"])
            remaining_options = [s for s in all_subjects if s not in state["data"]["subjects"]]
            return {"type": "button", "label": f"Select {remaining} more subjects:", "options": remaining_options}

        state["step"] = "medical"
        registration_state[user_id] = state
        return {"type": "button", "label": "Enter Medical Info (allergies/conditions):", "options": ["Yes", "No"]}

    # --- Medical Info ---
    if state["step"] == "medical":
        state["data"]["medical"] = user_message.strip()
        state["step"] = "accommodation"
        registration_state[user_id] = state
        return {"type": "button", "label": "Accommodation Preference:", "options": ["Yes", "No", "Special Request"]}

    # --- Accommodation ---
    if state["step"] == "accommodation":
        if user_message.strip() not in ["Yes", "No", "Special Request"]:
            return {"type": "button", "label": "Accommodation Preference:", "options": ["Yes", "No", "Special Request"]}
        state["data"]["accommodation"] = user_message.strip()
        state["step"] = "sponsor"
        registration_state[user_id] = state
        return {"type": "button", "label": "Select Sponsor / Payment Option:", "options": ["Self-sponsored", "Government", "Scholarship"]}

    # --- Sponsor / Payment ---
    # Sponsor / Payment
    if state["step"] == "sponsor":
        if user_message.strip() in ["Self-sponsored", "Government", "Scholarship"]:
            state["data"]["sponsor"] = user_message.strip()
            state["step"] = "done"  # move to final step
            registration_state[user_id] = state
            return {"type": "button", "message": "✅ Registration ready to send!", "options": ["Send ✅"]}

    # Handle Send button
    if user_message.strip() == "Send ✅" and state.get("step") == "done":
        data = state["data"]
        try:
            save_student_to_access(data)
        except Exception as e:
            return {"type": "text", "message": f"❌ Failed to save to DB: {e}"}

        registration_state.pop(user_id, None)  # clear flow

        # Build confirmation
        def add_line(lines, emoji, label, key):
            val = data.get(key)
            if not val:
                return
            if isinstance(val, list):
                val = ", ".join(val)
            lines.append(f"{emoji} {label}: {val}")

        lines = ["✅ Student registration complete!", ""]
        add_line(lines, "📛", "Full Name", "full_name")
        add_line(lines, "🎂", "Date of Birth", "dob")
        add_line(lines, "🚻", "Gender", "gender")
        add_line(lines, "🌍", "Nationality", "nationality")
        add_line(lines, "📞", "Phone", "phone")
        add_line(lines, "📧", "Email", "email")
        add_line(lines, "🏤", "Postal Address", "postal")
        add_line(lines, "🚨", "Emergency Contact", "emergency")
        add_line(lines, "🎓", "Education Level", "education")
        add_line(lines, "📘", "Subjects", "subjects")
        add_line(lines, "🏥", "Medical Condition", "medical")
        add_line(lines, "🏠", "Accommodation", "accommodation")
        add_line(lines, "💰", "Sponsor", "sponsor")

        return {"type": "text", "message": "\n".join(lines)}

import os, random

tourism_state = {}

def get_random_image(category):
    folder = f"static/tourism_images/{category.lower()}"
    if not os.path.exists(folder):
        return None
    files = [f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    if not files:
        return None
    return random.choice(files)


def jeto_tourism_recommendation(user_message, user_id="2"):
    if user_message.strip().lower() in ["cancel", "exit", "stop"]:
        tourism_state.pop(user_id, None)
        return "❌ Recommendation cancelled."

    state = tourism_state.get(user_id, {"step": None, "data": {}})

    # --- Step 0: Command ---
    if state["step"] is None:
        if user_message.strip().lower() != "recommend":
            return "Command not recognized. Try 'recommend'."

        state["step"] = "category"
        tourism_state[user_id] = state

        return {
            "type": "button",
            "label": "What type of experience are you looking for?",
            "options": ["Beach 🏖", "Wildlife 🦁", "Culture 🏛", "Adventure 🧗"]
        }

    # --- Step 1: Category Selection ---
    if state["step"] == "category":
        category = user_message.strip().split()[0].lower()
        state["data"]["category"] = category
        state["step"] = "recommendation"
        tourism_state[user_id] = state

        img = get_random_image(category)
        return {
            "type": "group",
            "content": [
                {
                    "type": "image",
                    "label": f"Here’s a {user_message} destination for you:",
                    "path": f"/static/tourism_images/{category}/{img}" if img else None
                },
                {
                    "type": "button",
                    "label": "✅ Done exploring?",
                    "options": ["Yes", "Show me more"]
                }
            ]
        }

    # --- Step 2: Ask for another recommendation ---
    if state["step"] == "recommendation":
        if user_message.strip().lower() in ["show me more", "another", "next"]:
            category = state["data"]["category"]
            img = get_random_image(category)
            return {
                "type": "group",
                "content": [
                    {
                        "type": "image",
                        "label": f"Another {category.capitalize()} spot you might like:",
                        "path": f"/static/tourism_images/{category}/{img}" if img else None
                    },
                    {
                        "type": "button",
                        "label": "✅ Done exploring?",
                        "options": ["Yes", "Show me more"]
                    }
                ]
            }

        if user_message.strip().lower() == "yes":
            tourism_state.pop(user_id, None)
            return "✨ Thank you for using the Tourism Guide! Safe travels 🌍"

    return "I didn’t understand that. Please try again."
    
# --- Main response router (when not in a flow) ---
def base_response(user_input):
    profile = load_profile()
    update_profile(user_input)

    # Smalltalk
    st = get_smalltalk_response(user_input)
    if st: return st

    ul = user_input.lower()

    # Utility commands
    if "time" in ul: return jeto_time(profile)
    if "date" in ul: return jeto_date(profile)
    if "system info" in ul: return jeto_system_info()
    if any(w in ul for w in ["open file", "launch file", "start file"]):
        return jeto_open_file(user_input)
    if ul.startswith("wiki"):
        return jeto_wikipedia_search(ul.replace("wiki", "", 1).strip(), profile)
    if ul.startswith("google"):
        return jeto_google_search(ul.replace("google", "", 1).strip(), profile)

    return "Hmm 🤔 I’m still learning. Try a command like 'time', 'date', 'register property', 'verify land', 'deed search', 'play'."

# --- Routes ---
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = (data.get("message") or "").strip()

    # --- Global cancel clears flows ---
    if user_message.lower() in ["cancel", "exit", "stop"]:
        registration_state.clear()
        verification_state.clear()
        tourism_state.clear()
        session["play_mode"] = False
        return jsonify({"type": "text", "message": "All clear 👍🏻"})

    # --- Initialize play mode ---
    if "play_mode" not in session:
        session["play_mode"] = False

    # --- Continue flows first ---
    if "1" in registration_state and registration_state["1"].get("step"):
        return jsonify({"type": "text", "message": jeto_student_intake_register(user_message, user_id="1")})
    if "2" in verification_state and verification_state["2"].get("step"):
        return jsonify({"type": "text", "message": jeto_verify_land(user_message, user_id="2")})
    if "3" in tourism_state and tourism_state["3"].get("step"):
        return jsonify({"type": "text", "message": jeto_tourism_recommendation(user_message, user_id="3")})
    if "4" in search_state and search_state["4"].get("step"):
        return jsonify({"type": "text", "message": rava_search_flow(user_message, user_id="4")})       

    # --- Start new flows ---
    if user_message.lower() == "register student":
        registration_state["1"] = {"step": None, "data": {}}
        return jsonify({"type": "text", "message": jeto_student_intake_register(user_message, user_id="1")})
    if user_message.lower() in ["verify land", "verify", "verification"]:
        verification_state["2"] = {"step": None, "data": {}}
        return jsonify({"type": "text", "message": jeto_verify_land(user_message, user_id="2")})
    if user_message.lower() == "recommend":
        tourism_state["3"] = {"step": None, "data": {}}
        return jsonify({"type": "text", "message": jeto_tourism_recommendation(user_message, user_id="3")})
    if user_message.lower() == "search":
        search_state["4"] = {"step": None}
        return jsonify({"type": "text", "message": rava_search_flow(user_message, user_id="4")})

    # --- Play mode trigger ---
    if user_message.lower() == "play":
        session["play_mode"] = True
        suggestions = ["Shape of You", "Blinding Lights", "Levitating", "Someone You Loved"]
        return jsonify({
            "type": "text",
            "message": f"🎵 Please tell me the name of the song to play. Here are some suggestions: {', '.join(suggestions)}"
        })

    # --- Play mode active (song) ---
    if session["play_mode"]:
        song = user_message
        session["play_mode"] = False
        return jsonify(rava_play_song(song))

    # --- Base response ---
    reply_text = base_response(user_message)
    if isinstance(reply_text, dict):
        return jsonify(reply_text)
    return jsonify({"type": "text", "message": reply_text})

if __name__ == "__main__":
    app.run(debug=True)