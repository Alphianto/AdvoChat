from django.shortcuts import render

def home_view(request):
    unread_count = 0
    if request.user.is_authenticated:
        try:
            from lawyers.models import Notification
            unread_count = Notification.objects.filter(
                user=request.user, is_read=False
            ).count()
        except:
            unread_count = 0

    return render(request, 'home.html', {
        'unread_notifications_count': unread_count,
    })