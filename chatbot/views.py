import os
import cohere
from dotenv import load_dotenv
from django.http import JsonResponse
from django.shortcuts import render
import re

# Load .env
load_dotenv()
API_KEY = os.getenv("COHERE_API_KEY")  #paste your cohere api key in .env
co = cohere.Client(API_KEY)

# ---- Load dataset ----
qa_data = {}
DATASET_PATH = os.path.join(os.path.dirname(__file__), "dialogs.txt")

with open(DATASET_PATH, "r", encoding="utf-8") as f:
    for line in f:
        parts = line.strip().split("\t")
        if len(parts) == 2:
            question, answer = parts
            qa_data[question.lower()] = answer

# ---- Bot identity ----
BOT_NAME = "LUNA"
BOT_INTRO = f"My name is {BOT_NAME}, your personal AI assistant 🤖."

# ---- Memory (simple global, per-session use database/session later) ----
user_name_memory = {}

# ---- Fuzzy dataset matching ----
def find_best_match(user_message, qa_data):
    user_words = set(user_message.split())
    best_score = 0
    best_answer = None

    for question, answer in qa_data.items():
        q_words = set(question.split())
        score = len(user_words & q_words) / len(user_words) if user_words else 0
        if score > best_score:
            best_score = score
            best_answer = answer

    if best_score >= 0.5:
        return best_answer
    return None

# ---- Extract name ----
def extract_name(user_message):
    # Simple pattern for "ente peru nova" / "my name is nova"
    match = re.search(r"(ente peru|my name is|i am|i'm)\s+([a-zA-Z]+)", user_message)
    if match:
        return match.group(2).capitalize()
    return None

# ---- Views ----
def home(request):
    return render(request, "chatbot/home.html")

def chat_api(request):
    session_id = request.session.session_key or request.session.create()
    user_message = request.GET.get("message", "").lower().strip()

    if not user_message:
        return JsonResponse({"reply": "Please say something!"})

    # ✅ Detect and save name
    detected_name = extract_name(user_message)
    if detected_name:
        user_name_memory[session_id] = detected_name
        return JsonResponse({"reply": f"Nice to meet you, {detected_name}! 😊"})

    # ✅ Force identity
    if "your name" in user_message or "who are you" in user_message:
        return JsonResponse({"reply": BOT_INTRO})

    # 1️⃣ Dataset match
    answer = find_best_match(user_message, qa_data)
    if answer:
        # personalize if name is known
        if session_id in user_name_memory:
            answer = answer.replace("Sasi", user_name_memory[session_id])  
        return JsonResponse({"reply": answer})

    # 2️⃣ Otherwise fallback Cohere
    try:
        preamble = f"You are {BOT_NAME}, a helpful AI assistant. If the user has shared their name, use it."
        if session_id in user_name_memory:
            preamble += f" The user's name is {user_name_memory[session_id]}."
        response = co.chat(model="command-r-plus", message=user_message, preamble=preamble)
        bot_reply = response.text.strip()
    except Exception as e:
        bot_reply = f"⚠️ Error: {str(e)}"

    return JsonResponse({"reply": bot_reply})
