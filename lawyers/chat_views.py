# ─────────────────────────────────────────────────────────────
# ADD THESE TO lawyers/views.py
# Also add to lawyers/urls.py:
#   path('case/<int:case_pk>/chat/', views.chat_view, name='case_chat'),
#   path('case/<int:case_pk>/chat/send/', views.send_chat_message, name='send_chat_message'),
# ─────────────────────────────────────────────────────────────

import json
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import ChatMessage   # add ChatMessage to the existing import line


@login_required
def chat_view(request, case_pk):
    """
    WhatsApp-style chat between lawyer and client for a specific case.
    Works for both roles — template chosen based on role.
    """
    # Get case — ensure user is either the client or the lawyer
    from django.db.models import Q
    case = get_object_or_404(
        Case,
        pk=case_pk
    )

    # Access control
    if request.user != case.client and request.user != case.lawyer.user:
        messages.error(request, 'Access denied.')
        return redirect('home')

    # Mark unread messages as read
    ChatMessage.objects.filter(
        case=case,
        is_read=False
    ).exclude(sender=request.user).update(is_read=True)

    # Get all chat messages for this case
    chat_messages = ChatMessage.objects.filter(case=case).order_by('sent_at')

    # Determine the other party
    if request.user == case.client:
        other_user = case.lawyer.user
        other_name = f"Adv. {case.lawyer.full_name}"
        other_photo = case.lawyer.profile_photo
        template = 'lawyers/chat_client.html'
    else:
        other_user = case.client
        other_name = case.client.get_full_name() or case.client.username
        other_photo = getattr(case.client, 'profile_photo', None)
        template = 'lawyers/chat_lawyer.html'

    context = {
        'case':          case,
        'chat_messages': chat_messages,
        'other_user':    other_user,
        'other_name':    other_name,
        'other_photo':   other_photo,
        'is_closed':     case.status == 'closed',
    }
    return render(request, template, context)


@login_required
@require_POST
def send_chat_message(request, case_pk):
    """AJAX endpoint to send a chat message."""
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        return JsonResponse({'error': 'Access denied'}, status=403)

    content    = request.POST.get('content', '').strip()
    attachment = request.FILES.get('attachment')
    file_type  = 'text'

    if attachment:
        ext = attachment.name.lower().split('.')[-1]
        if ext in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
            file_type = 'image'
        elif ext in ('mp4', 'mov', 'avi', 'webm'):
            file_type = 'video'
        elif ext in ('mp3', 'ogg', 'wav', 'm4a', 'aac'):
            file_type = 'audio'
        else:
            file_type = 'image'  # fallback

    if not content and not attachment:
        return JsonResponse({'error': 'Empty message'}, status=400)

    msg = ChatMessage.objects.create(
        case       = case,
        sender     = request.user,
        content    = content,
        attachment = attachment,
        file_type  = file_type,
    )

    # Build response
    sender_photo = None
    if hasattr(request.user, 'profile_photo') and request.user.profile_photo:
        sender_photo = request.user.profile_photo.url
    elif request.user == case.lawyer.user and case.lawyer.profile_photo:
        sender_photo = case.lawyer.profile_photo.url

    return JsonResponse({
        'id':           msg.id,
        'content':      msg.content,
        'file_type':    msg.file_type,
        'attachment':   msg.attachment.url if msg.attachment else None,
        'sent_at':      msg.sent_at.strftime('%H:%M'),
        'sent_date':    msg.sent_at.strftime('%d %b %Y'),
        'sender_name':  request.user.get_full_name() or request.user.username,
        'sender_photo': sender_photo,
        'is_mine':      True,
    })


@login_required
def poll_chat_messages(request, case_pk):
    """Polling endpoint — returns new messages after a given ID."""
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        return JsonResponse({'error': 'Access denied'}, status=403)

    after_id = int(request.GET.get('after', 0))
    new_msgs  = ChatMessage.objects.filter(case=case, id__gt=after_id).order_by('sent_at')

    # Mark as read
    new_msgs.exclude(sender=request.user).update(is_read=True)

    result = []
    for msg in new_msgs:
        sender_photo = None
        if msg.sender == case.lawyer.user and case.lawyer.profile_photo:
            sender_photo = case.lawyer.profile_photo.url
        elif hasattr(msg.sender, 'profile_photo') and msg.sender.profile_photo:
            sender_photo = msg.sender.profile_photo.url

        result.append({
            'id':           msg.id,
            'content':      msg.content,
            'file_type':    msg.file_type,
            'attachment':   msg.attachment.url if msg.attachment else None,
            'sent_at':      msg.sent_at.strftime('%H:%M'),
            'sent_date':    msg.sent_at.strftime('%d %b %Y'),
            'sender_id':    msg.sender.id,
            'sender_name':  msg.sender.get_full_name() or msg.sender.username,
            'sender_photo': sender_photo,
            'is_mine':      msg.sender == request.user,
            'is_read':      msg.is_read,
        })

    return JsonResponse({'messages': result})
