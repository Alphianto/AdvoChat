"""
accounts/context_processors.py
Injects notification data into every template for both clients and lawyers.
Registered in settings.py → TEMPLATES[0]['OPTIONS']['context_processors']
"""
 
def notifications_processor(request):
    if not request.user.is_authenticated:
        return {}
 
    try:
        from lawyers.models import Notification
 
        role = getattr(request.user, 'role', None)
 
        if role == 'client':
            qs = Notification.objects.filter(user=request.user)
            return {
                'notif_count':          qs.filter(is_read=False).count(),
                'recent_notifications': qs[:6],
            }
 
        elif role == 'lawyer':
            qs = Notification.objects.filter(user=request.user)
            return {
                'lawyer_notif_count':          qs.filter(is_read=False).count(),
                'lawyer_recent_notifications': qs[:6],
            }
 
    except Exception:
        pass
 
    return {
        'notif_count':                0,
        'recent_notifications':       [],
        'lawyer_notif_count':         0,
        'lawyer_recent_notifications': [],
    }
 
