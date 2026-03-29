from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .forms import RegisterForm
 
 
# ─── Auth ──────────────────────────────────────────────────────────────────
 
def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role       = 'client'
            user.first_name = form.cleaned_data.get('first_name', '').strip()
            user.last_name  = form.cleaned_data.get('last_name',  '').strip()
            user.save()
            login(request, user)
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})
 
 
def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if user.role == 'lawyer':
                return redirect('lawyer_dashboard')
            elif user.role in ('client', 'user'):
                return redirect('client_dashboard')
            elif user.role == 'admin' or user.is_staff:
                return redirect('admin_dashboard')
            else:
                return redirect('home')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {'form': form})
 
 
def logout_view(request):
    logout(request)
    return redirect('home')
 
 
def profile_view(request):
    return redirect('client_profile')
 
 
# ─── Profile ───────────────────────────────────────────────────────────────
 
@login_required
def client_profile_view(request):
    return render(request, 'accounts/client_profile.html', {
        'active_page': 'profile',
    })
 
 
@login_required
def client_edit_profile_view(request):
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name  = request.POST.get('last_name',  user.last_name).strip()
        user.email      = request.POST.get('email',      user.email).strip()
 
        if hasattr(user, 'phone'):
            user.phone = request.POST.get('phone', '').strip()
        if hasattr(user, 'address'):
            user.address = request.POST.get('address', '').strip()
        if request.FILES.get('profile_photo') and hasattr(user, 'profile_photo'):
            user.profile_photo = request.FILES['profile_photo']
 
        user.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('client_profile')
 
    return render(request, 'accounts/client_edit_profile.html', {
        'active_page': 'edit_profile',
    })
 
 
# ─── Notifications ─────────────────────────────────────────────────────────
 
@login_required
def client_notifications_view(request):
    from lawyers.models import Notification
 
    notif_qs = Notification.objects.filter(user=request.user)
 
    # Apply type filter if provided via GET
    type_filter = request.GET.get('type', '')
    if type_filter:
        notif_qs = notif_qs.filter(notif_type=type_filter)
 
    # Mark ALL as read when the page is opened
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
 
    return render(request, 'lawyers/client_notifications.html', {
        # ↑ lives in lawyers/templates/lawyers/ — no change to TEMPLATES setting needed
        'active_page':   'notifications',
        'notifications': notif_qs,
    })
 
 
@login_required
@require_POST
def mark_notifications_read(request):
    """AJAX endpoint — mark all unread notifications as read."""
    try:
        from lawyers.models import Notification
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return JsonResponse({'status': 'ok'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'detail': str(e)}, status=500)
 
 
# ─── Client Appointments ───────────────────────────────────────────────────
 
@login_required
def client_appointments_view(request):
    from lawyers.models import Appointment
 
    appointments  = Appointment.objects.filter(
        client=request.user
    ).select_related('lawyer').order_by('-created_at')
 
    status_filter = request.GET.get('status', '')
    if status_filter:
        appointments = appointments.filter(status=status_filter)
 
    return render(request, 'lawyers/client_appointments.html', {
        # ↑ lives in lawyers/templates/lawyers/
        'active_page':    'appointments',
        'appointments':   appointments,
        'status_filter':  status_filter,
        'status_choices': ['pending', 'accepted', 'rejected', 'completed', 'cancelled'],
    })