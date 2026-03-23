"""
chatbot/ai_engine.py
─────────────────────────────────────────────────────────────
100% local — uses the trained chatbot_model.pkl (Pipeline: TF-IDF + SVM)
and responses.pkl.  No external API, no internet required.

Architecture:
    User message
        ↓ preprocess()
        ↓ pipeline.predict_proba()     → confidence score
        ↓ if confidence ≥ THRESHOLD    → pick random response for that intent
        ↓ else                         → low-confidence fallback response
        ↓ detect_emotion()             → emotion label
        → return { response, intent, confidence, emotion }
"""

import os
import re
import pickle
import random
import logging
import nltk
from pathlib import Path

logger = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / 'ml' / 'chatbot_model.pkl'
RESP_PATH  = BASE_DIR / 'ml' / 'responses.pkl'
LE_PATH    = BASE_DIR / 'ml' / 'label_encoder.pkl'

# ── Confidence threshold ──────────────────────────────────────
# Below this, we return the fallback "I didn't understand" response.
CONFIDENCE_THRESHOLD = 0.35

# ── NLTK setup ────────────────────────────────────────────────
for pkg in ('punkt', 'wordnet', 'stopwords', 'omw-1.4', 'punkt_tab'):
    try:
        nltk.download(pkg, quiet=True)
    except Exception:
        pass

try:
    from nltk.stem   import WordNetLemmatizer
    from nltk.corpus import stopwords as _sw
    _lemmatizer = WordNetLemmatizer()
    _stop_words = set(_sw.words('english')) - {
        'not', 'no', 'nor', 'without', 'against', 'before', 'after',
        'how', 'what', 'when', 'where', 'who', 'which', 'my', 'me', 'i',
        'can', 'cannot', 'is', 'was', 'be', 'being', 'been', 'do', 'did',
        'right', 'rights', 'free', 'legal', 'court', 'law', 'case', 'help'
    }
    _nltk_ready = True
except Exception:
    _nltk_ready = False
    logger.warning('NLTK not fully available — using basic preprocessing')


# ── Lazy model loader ─────────────────────────────────────────
_model     = None
_responses = None
_le        = None


def _load_models():
    global _model, _responses, _le
    if _model is not None:
        return   # already loaded

    try:
        with open(MODEL_PATH, 'rb') as f:
            _model = pickle.load(f)
        logger.info('chatbot_model.pkl loaded successfully')
    except FileNotFoundError:
        logger.error('chatbot_model.pkl not found at %s — run train_model.py first.', MODEL_PATH)
        _model = None

    try:
        with open(RESP_PATH, 'rb') as f:
            _responses = pickle.load(f)
        logger.info('responses.pkl loaded successfully')
    except FileNotFoundError:
        logger.warning('responses.pkl not found — falling back to plain text responses')
        _responses = {}

    try:
        with open(LE_PATH, 'rb') as f:
            _le = pickle.load(f)
        logger.info('label_encoder.pkl loaded successfully')
    except FileNotFoundError:
        _le = None


# ── Text preprocessing (must mirror train_model.py) ──────────
def _preprocess(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z\s]', ' ', text)

    if _nltk_ready:
        tokens = nltk.word_tokenize(text)
        tokens = [
            _lemmatizer.lemmatize(t)
            for t in tokens
            if t.isalpha() and t not in _stop_words and len(t) > 1
        ]
    else:
        tokens = [t for t in text.split() if len(t) > 1]

    return ' '.join(tokens)


# ── Emotion detection (keyword-based, no model needed) ───────
_EMOTION_KEYWORDS = {
    'angry': [
        'angry', 'furious', 'cheated', 'scammed', 'fraud', 'unfair',
        'injustice', 'robbed', 'exploited', 'illegal', 'harassed',
        'torture', 'beating', 'abuse', 'ridiculous'
    ],
    'sad': [
        'sad', 'crying', 'helpless', 'hopeless', 'alone', 'afraid',
        'scared', 'violence', 'hurt', 'pain', 'suffering', 'desperate',
        'depression', 'lost', 'worried', 'broken'
    ],
    'confused': [
        'confused', 'unsure', 'unclear', 'not sure', 'what should',
        'what to do', 'please explain', 'help me understand',
        "i don't know", 'complicated'
    ],
}


def _detect_emotion(message: str) -> str:
    lower = message.lower()
    for emotion, keywords in _EMOTION_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            return emotion
    return 'neutral'


# ── Fallback responses ────────────────────────────────────────
_FALLBACK_RESPONSES = [
    "I'm not sure I understood that. Could you rephrase your legal question? "
    "I can help with topics like FIR, bail, divorce, consumer rights, property disputes, "
    "cyber crime, and labour law.",

    "I didn't quite catch that. Try asking about a specific legal topic — "
    "for example: 'How do I file an FIR?' or 'What are my bail rights?'",

    "That's outside my current knowledge. For specialised legal advice, "
    "please consult a qualified advocate via the 'Find a Lawyer' section.",
]

# ── Quick greeting shortcut ───────────────────────────────────
_GREETING_TRIGGERS = {
    'hi', 'hello', 'hey', 'namaste', 'hii', 'helo', 'yo', 'sup',
    'good morning', 'good evening', 'good afternoon', 'good day'
}


# ── Main entry point ──────────────────────────────────────────
def get_ai_response(message: str, user=None) -> dict:
    """
    Returns a dict:
        {
            'response':   str,
            'intent':     str,
            'emotion':    str,
            'confidence': float,
        }
    """
    _load_models()

    clean_msg = message.strip()
    emotion   = _detect_emotion(clean_msg)

    # ── Quick greeting shortcut ───────────────────────────────
    if clean_msg.lower() in _GREETING_TRIGGERS:
        return {
            'response':   random.choice(
                _responses.get('greeting', [
                    "Hello! I'm AdvoChat, your free AI legal assistant. How can I help you today?"
                ])
            ),
            'intent':     'greeting',
            'emotion':    emotion,
            'confidence': 1.0,
        }

    # ── Model prediction ──────────────────────────────────────
    if _model is None:
        return {
            'response':   random.choice(_FALLBACK_RESPONSES),
            'intent':     'unknown',
            'emotion':    emotion,
            'confidence': 0.0,
        }

    try:
        processed  = _preprocess(clean_msg)
        proba      = _model.predict_proba([processed])[0]
        pred_idx   = int(proba.argmax())
        confidence = float(proba[pred_idx])

        # Decode label
        if _le is not None:
            intent = _le.inverse_transform([pred_idx])[0]
        else:
            classes = getattr(_model, 'classes_', None)
            intent  = classes[pred_idx] if classes is not None else 'general'

        # ── Confidence gate ───────────────────────────────────
        if confidence < CONFIDENCE_THRESHOLD:
            return {
                'response':   random.choice(_FALLBACK_RESPONSES),
                'intent':     'unknown',
                'emotion':    emotion,
                'confidence': confidence,
            }

        # ── Pick a random response for variety ────────────────
        possible = _responses.get(intent)
        if not possible:
            return {
                'response':   random.choice(_FALLBACK_RESPONSES),
                'intent':     intent,
                'emotion':    emotion,
                'confidence': confidence,
            }

        return {
            'response':   random.choice(possible),
            'intent':     intent,
            'emotion':    emotion,
            'confidence': confidence,
        }

    except Exception as exc:
        logger.exception('Prediction error: %s', exc)
        return {
            'response':   random.choice(_FALLBACK_RESPONSES),
            'intent':     'error',
            'emotion':    emotion,
            'confidence': 0.0,
        }
