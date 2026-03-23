import json
import pickle
import random
import nltk
from nltk.stem import WordNetLemmatizer
from textblob import TextBlob
import os

lemmatizer = WordNetLemmatizer()

# ── Load assets ───────────────────────────────────────────────
BASE = os.path.dirname(__file__)

with open(os.path.join(BASE, 'ml/intents.json')) as f:
    INTENTS = json.load(f)

with open(os.path.join(BASE, 'ml/chatbot_model.pkl'), 'rb') as f:
    MODEL = pickle.load(f)

with open(os.path.join(BASE, 'ml/vectorizer.pkl'), 'rb') as f:
    VECTORIZER = pickle.load(f)

# ── Emotion Detection ─────────────────────────────────────────
def detect_emotion(text):
    analysis = TextBlob(text)
    polarity = analysis.sentiment.polarity

    angry_words = ['angry', 'furious', 'cheated', 'fraud', 'unfair', 'harassed', 'injustice']
    sad_words = ['sad', 'depressed', 'hopeless', 'helpless', 'scared', 'afraid', 'worried']
    confused_words = ['confused', 'dont know', "don't know", 'what to do', 'not sure', 'lost']

    lower = text.lower()
    if any(w in lower for w in angry_words) or polarity < -0.4:
        return 'angry'
    elif any(w in lower for w in sad_words) or (-0.4 <= polarity < -0.1):
        return 'sad'
    elif any(w in lower for w in confused_words):
        return 'confused'
    else:
        return 'neutral'

# ── Emotion Prefix ────────────────────────────────────────────
EMOTION_PREFIXES = {
    'angry':   "I understand you're feeling frustrated. Let me help you. ",
    'sad':     "I'm sorry you're going through this. You're not alone. ",
    'confused':"No worries, let me clarify this for you. ",
    'neutral': ""
}

# ── Preprocessing ─────────────────────────────────────────────
def preprocess(text):
    tokens = nltk.word_tokenize(text.lower())
    tokens = [lemmatizer.lemmatize(t) for t in tokens if t.isalpha()]
    return ' '.join(tokens)

# ── Predict Intent ────────────────────────────────────────────
def predict_intent(text):
    cleaned = preprocess(text)
    X = VECTORIZER.transform([cleaned])
    proba = MODEL.predict_proba(X)[0]
    confidence = max(proba)
    tag = MODEL.predict(X)[0]
    return tag, confidence

# ── Get Response ──────────────────────────────────────────────
def get_response(tag):
    for intent in INTENTS['intents']:
        if intent['tag'] == tag:
            return random.choice(intent['responses'])
    return "I'm not sure about that. Could you rephrase? Or I can connect you with a verified lawyer."

# ── Main Chat Function ────────────────────────────────────────
DISCLAIMER = "\n\n⚠️ *This is general legal information, not professional legal advice.*"

def chat(user_input):
    emotion = detect_emotion(user_input)
    tag, confidence = predict_intent(user_input)

    if confidence < 0.10:
        response = "I didn't quite understand that. Could you rephrase your legal question? Or I can connect you with a verified lawyer."
    else:
        response = get_response(tag)

    prefix = EMOTION_PREFIXES.get(emotion, "")
    final_response = prefix + response + DISCLAIMER

    return {
        "response": final_response,
        "intent": tag,
        "emotion": emotion,
        "confidence": round(confidence, 2)
    }