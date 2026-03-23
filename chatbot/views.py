"""
chat/views.py
─────────────────────────────────────────────────────────────
Handles the AdvoChat AI chatbot page and its JSON API endpoint.

URL wiring (add to chat/urls.py):
    path('',       views.chat_page,  name='chat_page'),
    path('api/',   views.chat_api,   name='chat_api'),
"""

import json
import logging
from django.shortcuts         import render
from django.http              import JsonResponse
from django.views.decorators.http   import require_POST
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from .models     import ChatHistory      # see models.py below
from .ai_engine  import get_ai_response  # see ai_engine.py below

logger = logging.getLogger(__name__)


# ── Page view ────────────────────────────────────────────────────────────────

@login_required
def chat_page(request):
    """
    Renders the chat UI.
    Passes the last 20 messages so the template can pre-populate the timeline.
    """
    history = (
        ChatHistory.objects
        .filter(user=request.user)
        .order_by('-created_at')[:20]
    )[::-1]   # reverse to chronological order

    return render(request, 'chatbot/chat.html', {
        'history':     history,
        'active_page': 'chat',
    })


# ── JSON API endpoint ─────────────────────────────────────────────────────────

@login_required
@require_POST
def chat_api(request):
    """
    POST  /chat/api/
    Body  { "message": "…" }
    Returns {
        "response":   str,
        "intent":     str,
        "emotion":    str,
        "confidence": float
    }
    """
    try:
        body    = json.loads(request.body)
        message = body.get('message', '').strip()

        if not message:
            return JsonResponse({'error': 'Empty message'}, status=400)

        if len(message) > 500:
            return JsonResponse({'error': 'Message too long (max 500 chars)'}, status=400)

        # ── Call AI engine ────────────────────────────────────────────────
        result = get_ai_response(message, user=request.user)
        # result = {
        #     'response':   str,
        #     'intent':     str,
        #     'emotion':    str,
        #     'confidence': float,
        # }

        # ── Persist to DB ─────────────────────────────────────────────────
        ChatHistory.objects.create(
            user         = request.user,
            user_message = message,
            bot_response = str(result['response']),
            intent       = str(result.get('intent', 'general')),
            emotion      = str(result.get('emotion', 'neutral')),
            confidence   = float(result.get('confidence', 0.0)),
        )

        return JsonResponse({
            'response':   str(result['response']),
            'intent':     str(result.get('intent', 'general')),
            'emotion':    str(result.get('emotion', 'neutral')),
            'confidence': float(result.get('confidence', 0.0)),
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    except Exception as exc:
        logger.exception('chat_api error: %s', exc)
        return JsonResponse({'error': 'Internal server error'}, status=500)
