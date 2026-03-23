"""
train_model.py — AdvoChat Improved Model Training
──────────────────────────────────────────────────
Upgrades over v1:
  • LinearSVC (consistently outperforms LogisticRegression on short text)
  • CalibratedClassifierCV for probability / confidence scores
  • TF-IDF with bigrams (1,2) — catches "cheque bounce", "mutual consent" etc.
  • Sublinear TF scaling — reduces dominance of high-frequency terms
  • Stratified K-Fold cross-validation (5-fold) — proper evaluation
  • Augmentation: random synonym swaps to expand training data
  • Saves model, vectorizer, and a label → responses mapping
  
Run:
    python train_model.py

Output files (place in chatbot/ app folder):
    chatbot_model.pkl
    vectorizer.pkl
    responses.pkl
    label_encoder.pkl   (optional, for inspection)
"""

import json
import pickle
import random
import re
import numpy as np
import nltk

from nltk.stem             import WordNetLemmatizer
from nltk.corpus           import stopwords, wordnet
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm           import LinearSVC
from sklearn.calibration   import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics       import classification_report
from sklearn.pipeline      import Pipeline

# ── NLTK downloads ────────────────────────────────────────────
for pkg in ('punkt', 'wordnet', 'stopwords', 'omw-1.4', 'punkt_tab'):
    try:
        nltk.download(pkg, quiet=True)
    except Exception:
        pass

lemmatizer = WordNetLemmatizer()
STOP_WORDS  = set(stopwords.words('english')) - {
    # Keep these — they matter in legal context
    'not', 'no', 'nor', 'without', 'against', 'before', 'after',
    'how', 'what', 'when', 'where', 'who', 'which', 'my', 'me', 'i',
    'can', 'cannot', 'is', 'was', 'be', 'being', 'been', 'do', 'did',
    'right', 'rights', 'free', 'legal', 'court', 'law', 'case', 'help'
}

# ── Text preprocessing ────────────────────────────────────────
def preprocess(text: str) -> str:
    """Lowercase → strip punctuation → lemmatize → remove stopwords"""
    text   = text.lower()
    text   = re.sub(r'[^a-z\s]', ' ', text)   # keep only letters + spaces
    tokens = nltk.word_tokenize(text)
    tokens = [lemmatizer.lemmatize(t) for t in tokens
              if t.isalpha() and t not in STOP_WORDS and len(t) > 1]
    return ' '.join(tokens)


# ── Synonym augmentation ──────────────────────────────────────
def get_synonyms(word: str) -> list:
    syns = set()
    for synset in wordnet.synsets(word):
        for lemma in synset.lemmas():
            name = lemma.name().replace('_', ' ')
            if name.lower() != word.lower():
                syns.add(name.lower())
    return list(syns)


def augment_sentence(sentence: str, n_aug: int = 1) -> list:
    """Generate n_aug new sentences by replacing 1 random word with a synonym."""
    results = []
    tokens  = sentence.split()
    if not tokens:
        return results
    for _ in range(n_aug):
        idx      = random.randint(0, len(tokens) - 1)
        word     = tokens[idx]
        synonyms = get_synonyms(word)
        if synonyms:
            new_tokens    = tokens[:]
            new_tokens[idx] = random.choice(synonyms)
            results.append(' '.join(new_tokens))
    return results


# ── Load intents ──────────────────────────────────────────────
with open('intents.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

corpus       = []    # processed text
labels       = []    # intent tags
responses_map = {}   # tag → list of responses

for intent in data['intents']:
    tag = intent['tag']
    responses_map[tag] = intent['responses']

    for pattern in intent['patterns']:
        processed = preprocess(pattern)
        if processed.strip():
            corpus.append(processed)
            labels.append(tag)

            # Augment: add 1 synonym-swapped variant per pattern
            for aug in augment_sentence(processed, n_aug=1):
                if aug.strip() and aug != processed:
                    corpus.append(aug)
                    labels.append(tag)

print(f"✅ Training samples after augmentation: {len(corpus)}")
print(f"✅ Unique intents: {len(set(labels))}")
for tag in sorted(set(labels)):
    count = labels.count(tag)
    print(f"   {tag:25s}: {count:3d} samples")

# ── Label encoding ────────────────────────────────────────────
le = LabelEncoder()
y  = le.fit_transform(labels)

# ── Pipeline: TF-IDF → LinearSVC → Calibrated ─────────────────
#
# Why LinearSVC over LogisticRegression for this task?
# • Typically 3–5% higher accuracy on short-text classification
# • Handles high-dimensional sparse features (TF-IDF) very efficiently
# • CalibratedClassifierCV wraps it to give probability scores (confidence)
#
# TF-IDF with (1,2) n-grams:
# • Captures "cheque bounce", "legal aid", "mutual consent", etc. as single features
# • sublinear_tf=True dampens the effect of very frequent terms
# ─────────────────────────────────────────────────────────────

pipeline = Pipeline([
    ('tfidf', TfidfVectorizer(
        ngram_range   = (1, 2),
        max_features  = 5000,
        sublinear_tf  = True,
        min_df        = 1,
        analyzer      = 'word',
    )),
    ('svm', CalibratedClassifierCV(
        LinearSVC(
            C         = 1.0,
            max_iter  = 1000,
            dual      = 'auto',
        ),
        cv = 3,
        method = 'sigmoid',
    )),
])

# ── Cross-validation evaluation ────────────────────────────────
print("\n⏳ Running 5-fold cross-validation …")
cv_scores = cross_val_score(pipeline, corpus, y, cv=StratifiedKFold(n_splits=5), scoring='accuracy')
print(f"✅ CV Accuracy: {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")
print(f"   Per-fold scores: {[f'{s:.3f}' for s in cv_scores]}")

# ── Final training on full dataset ────────────────────────────
print("\n⏳ Training on full dataset …")
pipeline.fit(corpus, y)

# ── Quick sanity check ────────────────────────────────────────
test_queries = [
    "how to file FIR",
    "anticipatory bail",
    "mutual consent divorce",
    "consumer complaint product",
    "cheque bounced",
    "hello",
    "thank you",
    "RTI application",
    "free legal help",
    "police arrested me",
]

print("\n🔍 Sanity check — predictions on unseen queries:")
print(f"{'Query':<40} {'Predicted':<25} {'Confidence':>12}")
print("─" * 80)
for q in test_queries:
    processed = preprocess(q)
    proba     = pipeline.predict_proba([processed])[0]
    pred_idx  = proba.argmax()
    intent    = le.inverse_transform([pred_idx])[0]
    conf      = proba[pred_idx]
    flag      = "⚠️ LOW" if conf < 0.50 else "✅"
    print(f"{q:<40} {intent:<25} {conf:>10.1%}  {flag}")

# ── Extract fitted vectorizer for inspection ──────────────────
fitted_vectorizer = pipeline.named_steps['tfidf']
print(f"\n📊 Vectorizer vocabulary size: {len(fitted_vectorizer.vocabulary_)}")

# ── Save artefacts ────────────────────────────────────────────
with open('chatbot_model.pkl',  'wb') as f:
    pickle.dump(pipeline, f, protocol=pickle.HIGHEST_PROTOCOL)

with open('vectorizer.pkl', 'wb') as f:
    pickle.dump(fitted_vectorizer, f, protocol=pickle.HIGHEST_PROTOCOL)

with open('responses.pkl', 'wb') as f:
    pickle.dump(responses_map, f, protocol=pickle.HIGHEST_PROTOCOL)

with open('label_encoder.pkl', 'wb') as f:
    pickle.dump(le, f, protocol=pickle.HIGHEST_PROTOCOL)

print("\n✅ Saved: chatbot_model.pkl, vectorizer.pkl, responses.pkl, label_encoder.pkl")
print("📌 Place all 4 files in your chatbot/ Django app folder.")
