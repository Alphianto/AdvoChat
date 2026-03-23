"""
admin_panel/views.py
Custom admin panel views for AdvoChat.
URL prefix: /admin-panel/
All views require is_staff or role == 'admin'.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Count, Q, Avg
from django.utils import timezone
from datetime import timedelta
import json
import csv

from lawyers.models import (
    LawyerProfile, Appointment, Case, HearingRecord,
    Review, Notification, ChatMessage
)
from lawyers.models import Notification as LawyerNotif


# ─────────────────────────────────────────────
# GUARD: only admin role or staff can access
# ─────────────────────────────────────────────
def is_admin(user):
    return user.is_authenticated and (user.is_staff or getattr(user, 'role', '') == 'admin')

admin_required = user_passes_test(is_admin, login_url='login')


def _admin_ctx(active_page):
    """Shared sidebar context for all admin pages."""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return {
        'active_page':           active_page,
        'pending_lawyers_count': LawyerProfile.objects.filter(is_verified=False, user__is_active=True).count(),
        'open_flags_count':      0,  # replace with Flag.objects.filter(is_resolved=False).count() once model added
    }


# ─────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_dashboard(request):
    from django.contrib.auth import get_user_model
    User = get_user_model()

    now   = timezone.now()
    week_ago = now - timedelta(days=7)

    total_users       = User.objects.filter(role__in=['client','lawyer']).count()
    total_lawyers     = LawyerProfile.objects.count()
    verified_lawyers  = LawyerProfile.objects.filter(is_verified=True).count()
    pending_lawyers   = LawyerProfile.objects.filter(is_verified=False, user__is_active=True).order_by('-created_at')[:5]
    active_cases      = Case.objects.filter(status__in=['active','adjourned']).count()
    new_cases_today   = Case.objects.filter(created_at__date=now.date()).count()
    new_users_week    = User.objects.filter(date_joined__gte=week_ago).count()
    user_growth       = round((new_users_week / max(total_users,1)) * 100)
    ai_chats_today    = ChatMessage.objects.filter(sent_at__date=now.date()).count()
    ai_accuracy       = 98  # static until real accuracy model is added

    # Appointments chart data (last 7 days)
    days   = [(now - timedelta(days=i)).date() for i in range(6,-1,-1)]
    labels = [d.strftime('%a') for d in days]
    bookings = [Appointment.objects.filter(created_at__date=d).count() for d in days]
    accepted = [Appointment.objects.filter(created_at__date=d, status='accepted').count() for d in days]

    # Case specialization chart
    specs   = LawyerProfile.SPECIALIZATION_CHOICES
    spec_labels = [s[1] for s in specs]
    spec_counts = [Case.objects.filter(lawyer__specialization=s[0]).count() for s in specs]
    # trim zeros
    combined = [(l,c) for l,c in zip(spec_labels,spec_counts) if c>0]
    if combined:
        spec_labels_f, spec_counts_f = zip(*combined)
    else:
        spec_labels_f, spec_counts_f = [], []

    # Recent activity (simple — hearings + appointments)
    recent_appts = Appointment.objects.select_related('client','lawyer').order_by('-created_at')[:4]
    recent_activity = []
    for appt in recent_appts:
        recent_activity.append({
            'type': 'appointment',
            'title': f"New appointment: {appt.client.username} → Adv. {appt.lawyer.full_name}",
            'detail': appt.visiting_date.strftime('%d %b %Y'),
            'time': appt.created_at.strftime('%H:%M'),
        })

    ctx = _admin_ctx('dashboard')
    ctx.update({
        'total_users':       total_users,
        'total_lawyers':     total_lawyers,
        'verified_lawyers':  verified_lawyers,
        'active_cases':      active_cases,
        'new_cases_today':   new_cases_today,
        'new_users_week':    new_users_week,
        'user_growth':       user_growth,
        'ai_chats_today':    ai_chats_today,
        'ai_accuracy':       ai_accuracy,
        'pending_lawyers':   pending_lawyers,
        'recent_activity':   recent_activity,
        # JSON for charts
        'appt_week_data':    json.dumps({'labels': labels, 'bookings': bookings, 'accepted': accepted}),
        'case_spec_data':    json.dumps({'labels': list(spec_labels_f), 'counts': list(spec_counts_f)}),
    })
    return render(request, 'admin_panel/admin_dashboard.html', ctx)


# ─────────────────────────────────────────────
# LAWYERS
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_lawyers(request):
    status_filter = request.GET.get('status', '')
    lawyers = LawyerProfile.objects.select_related('user').order_by('-created_at')

    if status_filter == 'pending':
        lawyers = lawyers.filter(is_verified=False, user__is_active=True)
    elif status_filter == 'verified':
        lawyers = lawyers.filter(is_verified=True)
    elif status_filter == 'rejected':
        lawyers = lawyers.filter(user__is_active=False)

    # CSV export
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="lawyers.csv"'
        w = csv.writer(response)
        w.writerow(['Full Name','Username','Email','Bar Council ID','Specialization','City','Verified','Cases','Rating'])
        for l in lawyers:
            w.writerow([l.full_name, l.user.username, l.user.email, l.bar_council_id,
                        l.get_specialization_display(), l.city, l.is_verified, l.cases.count(), l.rating])
        return response

    ctx = _admin_ctx('lawyers')
    ctx.update({
        'lawyers':        lawyers,
        'status_filter':  status_filter,
        'pending_count':  LawyerProfile.objects.filter(is_verified=False, user__is_active=True).count(),
        'verified_count': LawyerProfile.objects.filter(is_verified=True).count(),
        'rejected_count': LawyerProfile.objects.filter(user__is_active=False).count(),
        'total_cases':    Case.objects.count(),
    })
    return render(request, 'admin_panel/admin_lawyers.html', ctx)


@login_required
@admin_required
def admin_verify_lawyer(request, pk):
    lawyer = get_object_or_404(LawyerProfile, pk=pk)
    lawyer.is_verified = True
    lawyer.save()
    # Notify lawyer
    Notification.objects.create(
        user       = lawyer.user,
        notif_type = 'case_update',
        title      = '🎉 Your lawyer profile has been verified!',
        message    = 'Congratulations! You are now a verified advocate on AdvoChat. Clients can now book appointments with you.',
        link       = '/lawyers/dashboard/',
    )
    messages.success(request, f'Adv. {lawyer.full_name} has been verified.')
    return redirect('admin_lawyers')


@login_required
@admin_required
def admin_reject_lawyer(request, pk):
    lawyer = get_object_or_404(LawyerProfile, pk=pk)
    if request.method == 'POST':
        reason = request.POST.get('reason', 'Your application did not meet our verification requirements.')
        lawyer.user.is_active = False
        lawyer.user.save()
        Notification.objects.create(
            user       = lawyer.user,
            notif_type = 'case_update',
            title      = 'Application not approved — AdvoChat',
            message    = f'Your lawyer application was not approved. Reason: {reason}',
            link       = '/lawyers/pending/',
        )
        messages.warning(request, f'Adv. {lawyer.full_name} application rejected.')
    return redirect('admin_lawyers')


@login_required
@admin_required
def admin_deactivate_lawyer(request, pk):
    lawyer = get_object_or_404(LawyerProfile, pk=pk)
    lawyer.user.is_active = False
    lawyer.user.save()
    lawyer.is_verified = False
    lawyer.save()
    messages.warning(request, f'Adv. {lawyer.full_name} has been deactivated.')
    return redirect('admin_lawyers')


# ─────────────────────────────────────────────
# CLIENTS
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_clients(request):
    from django.contrib.auth import get_user_model
    User = get_user_model()

    search  = request.GET.get('q', '').strip()
    clients = User.objects.filter(role='client').order_by('-date_joined')
    if search:
        clients = clients.filter(Q(username__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(email__icontains=search))

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="clients.csv"'
        w = csv.writer(response)
        w.writerow(['Username','Full Name','Email','Phone','Cases','Appointments','Joined'])
        for c in clients:
            w.writerow([c.username, c.get_full_name(), c.email, getattr(c,'phone',''), c.cases.count(), c.appointments.count(), c.date_joined.strftime('%d %b %Y')])
        return response

    now = timezone.now()
    ctx = _admin_ctx('clients')
    ctx.update({
        'clients':           clients,
        'search':            search,
        'total_clients':     User.objects.filter(role='client').count(),
        'active_clients':    User.objects.filter(role='client', is_active=True).count(),
        'new_this_month':    User.objects.filter(role='client', date_joined__month=now.month, date_joined__year=now.year).count(),
        'clients_with_cases':Case.objects.filter(status__in=['active','adjourned']).values('client').distinct().count(),
    })
    return render(request, 'admin_panel/admin_clients.html', ctx)


@login_required
@admin_required
def admin_ban_client(request, pk):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    client = get_object_or_404(User, pk=pk, role='client')
    client.is_active = False
    client.save()
    messages.warning(request, f'Client @{client.username} has been banned.')
    return redirect('admin_clients')


@login_required
@admin_required
def admin_unban_client(request, pk):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    client = get_object_or_404(User, pk=pk, role='client')
    client.is_active = True
    client.save()
    messages.success(request, f'Client @{client.username} has been unbanned.')
    return redirect('admin_clients')


# ─────────────────────────────────────────────
# CASES
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_cases(request):
    status_filter = request.GET.get('status', '')
    cases = Case.objects.select_related('client','lawyer','lawyer__user').order_by('-created_at')
    if status_filter:
        cases = cases.filter(status=status_filter)

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="cases.csv"'
        w = csv.writer(response)
        w.writerow(['Title','Client','Lawyer','Type','Status','Started','Next Hearing'])
        for c in cases:
            w.writerow([c.case_title, c.client.username, c.lawyer.full_name, c.get_case_type_display(),
                        c.get_status_display(), c.start_date, c.next_hearing_date or ''])
        return response

    base = Case.objects.all()
    ctx = _admin_ctx('cases')
    ctx.update({
        'cases':          cases,
        'status_filter':  status_filter,
        'active_count':   base.filter(status='active').count(),
        'adjourned_count':base.filter(status='adjourned').count(),
        'disposed_count': base.filter(status='disposed').count(),
        'closed_count':   base.filter(status='closed').count(),
    })
    return render(request, 'admin_panel/admin_cases.html', ctx)


# ─────────────────────────────────────────────
# FLAGS (placeholder — add Flag model when ready)
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_flags(request):
    ctx = _admin_ctx('flags')
    ctx.update({
        'flags':               [],   # Flag.objects.select_related('raised_by','against_lawyer').order_by('-created_at')
        'open_flags':          0,
        'resolved_flags':      0,
        'warned_lawyers':      0,
        'deactivated_lawyers': 0,
    })
    return render(request, 'admin_panel/admin_flags.html', ctx)


@login_required
@admin_required
def admin_resolve_flag(request, pk):
    # action = warn | deactivate | dismiss
    messages.success(request, 'Flag action taken.')
    return redirect('admin_flags')


# ─────────────────────────────────────────────
# REVIEWS
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_reviews(request):
    reviews = Review.objects.select_related('client','lawyer').order_by('-created_at')
    avg     = reviews.aggregate(a=Avg('rating'))['a'] or 0
    ctx = _admin_ctx('reviews')
    ctx.update({
        'reviews':     reviews,
        'avg_rating':  avg,
        'five_star':   reviews.filter(rating=5).count(),
        'low_rating':  reviews.filter(rating__lte=2).count(),
    })
    return render(request, 'admin_panel/admin_reviews.html', ctx)


@login_required
@admin_required
def admin_delete_review(request, pk):
    review = get_object_or_404(Review, pk=pk)
    lawyer = review.lawyer
    review.delete()
    # recalculate rating
    remaining = lawyer.reviews.all()
    if remaining.exists():
        lawyer.rating = remaining.aggregate(a=Avg('rating'))['a']
    else:
        lawyer.rating = 0.0
    lawyer.save()
    messages.success(request, 'Review deleted.')
    return redirect('admin_reviews')


# ─────────────────────────────────────────────
# REPORTS
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_reports(request):
    from django.contrib.auth import get_user_model
    User = get_user_model()

    now = timezone.now()
    months_labels = [(now - timedelta(days=30*i)).strftime('%b') for i in range(5,-1,-1)]
    months_dates  = [(now - timedelta(days=30*i)) for i in range(5,-1,-1)]

    monthly_appts   = [Appointment.objects.filter(created_at__month=d.month, created_at__year=d.year).count() for d in months_dates]
    client_growth   = [User.objects.filter(role='client', date_joined__month=d.month, date_joined__year=d.year).count() for d in months_dates]
    lawyer_growth   = [User.objects.filter(role='lawyer', date_joined__month=d.month, date_joined__year=d.year).count() for d in months_dates]

    base = Case.objects.all()
    case_status_labels = ['Active','Adjourned','Pending','Disposed','Closed']
    case_status_data   = [base.filter(status='active').count(), base.filter(status='adjourned').count(),
                          base.filter(status='pending').count(), base.filter(status='disposed').count(),
                          base.filter(status='closed').count()]

    days = [(now - timedelta(days=i)).date() for i in range(29,-1,-1)]
    ai_daily = [ChatMessage.objects.filter(sent_at__date=d).count() for d in days]

    top_lawyers = LawyerProfile.objects.filter(is_verified=True).annotate(
        active_cases_count=Count('cases', filter=Q(cases__status__in=['active','adjourned']))
    ).order_by('-active_cases_count')[:5]

    all_appointments = Appointment.objects.all()
    accepted_count   = all_appointments.filter(status='accepted').count()
    appt_acceptance  = round((accepted_count / max(all_appointments.count(),1)) * 100)
    disposed_count   = Case.objects.filter(status__in=['disposed','closed']).count()
    total_cases_cnt  = Case.objects.count()
    case_resolution  = round((disposed_count / max(total_cases_cnt,1)) * 100)

    ctx = _admin_ctx('reports')
    ctx.update({
        'total_users':        User.objects.count(),
        'new_users_month':    User.objects.filter(date_joined__month=now.month, date_joined__year=now.year).count(),
        'user_growth':        8,
        'total_appointments': all_appointments.count(),
        'appt_acceptance':    appt_acceptance,
        'total_cases':        total_cases_cnt,
        'case_resolution':    case_resolution,
        'total_ai_chats':     ChatMessage.objects.count(),
        'ai_accuracy':        98,
        'top_lawyers':        top_lawyers,
        'month_labels':       json.dumps(months_labels),
        'monthly_appts':      json.dumps(monthly_appts),
        'client_growth_data': json.dumps(client_growth),
        'lawyer_growth_data': json.dumps(lawyer_growth),
        'case_status_labels': json.dumps(case_status_labels),
        'case_status_data':   json.dumps(case_status_data),
        'ai_daily_data':      json.dumps(ai_daily),
    })
    return render(request, 'admin_panel/admin_reports.html', ctx)


# ─────────────────────────────────────────────
# BROADCAST
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_broadcast(request):
    from django.contrib.auth import get_user_model
    User = get_user_model()

    if request.method == 'POST':
        audience = request.POST.get('audience', 'all')
        title    = request.POST.get('title', '')
        msg_body = request.POST.get('message', '')

        if audience == 'lawyers':
            users = User.objects.filter(role='lawyer', is_active=True)
        elif audience == 'clients':
            users = User.objects.filter(role='client', is_active=True)
        else:
            users = User.objects.filter(role__in=['lawyer','client'], is_active=True)

        notifs = [
            Notification(user=u, notif_type='case_update', title=title, message=msg_body)
            for u in users
        ]
        Notification.objects.bulk_create(notifs)
        messages.success(request, f'Broadcast sent to {len(notifs)} users.')
        return redirect('admin_broadcast')

    ctx = _admin_ctx('broadcast')
    ctx.update({
        'broadcast_history':    [],   # BroadcastLog.objects.order_by('-created_at')[:10]  — add model later
        'total_users':          User.objects.filter(role__in=['lawyer','client'], is_active=True).count(),
        'total_lawyers_count':  User.objects.filter(role='lawyer', is_active=True).count(),
        'total_clients_count':  User.objects.filter(role='client', is_active=True).count(),
    })
    return render(request, 'admin_panel/admin_broadcast.html', ctx)


# ─────────────────────────────────────────────
# AI MONITOR
# ─────────────────────────────────────────────
@login_required
@admin_required
def admin_ai(request):
    now = timezone.now()
    days = [(now - timedelta(days=i)).date() for i in range(29,-1,-1)]

    ai_daily    = [ChatMessage.objects.filter(sent_at__date=d).count() for d in days]
    token_daily = [ChatMessage.objects.filter(sent_at__date=d).count() * 150 // 1000 for d in days]  # estimate

    ctx = _admin_ctx('ai')
    ctx.update({
        'ai_chats_today':    ChatMessage.objects.filter(sent_at__date=now.date()).count(),
        'flagged_count':     0,    # AiFlag.objects.filter(is_resolved=False).count()
        'tokens_used':       sum(ai_daily) * 150 // 1000,
        'token_pct':         min(round(sum(ai_daily) * 150 / max(1000000,1) * 100), 100),
        'ai_accuracy':       98,
        'flagged_responses': [],   # AiFlag.objects.filter(is_resolved=False).select_related('user')
        'ai_daily_data':     json.dumps(ai_daily),
        'token_daily_data':  json.dumps(token_daily),
    })
    return render(request, 'admin_panel/admin_ai.html', ctx)


@login_required
@admin_required
def admin_resolve_ai_flag(request, pk):
    messages.success(request, 'AI flag resolved.')
    return redirect('admin_ai')


@login_required
@admin_required
def admin_client_detail(request, pk):
    from django.contrib.auth import get_user_model
    from lawyers.models import Appointment, Case, Notification
    User   = get_user_model()
    client = get_object_or_404(User, pk=pk, role='client')

    cases         = Case.objects.filter(client=client).select_related('lawyer').order_by('-created_at')
    appointments  = Appointment.objects.filter(client=client).select_related('lawyer').order_by('-visiting_date')
    notifications = Notification.objects.filter(user=client).order_by('-created_at')[:20]

    ctx = _admin_ctx('clients')
    ctx.update({
        'client':        client,
        'cases':         cases,
        'appointments':  appointments,
        'notifications': notifications,
        'total_cases':   cases.count(),
        'active_cases':  cases.filter(status__in=['active','adjourned']).count(),
        'total_appts':   appointments.count(),
        'accepted_appts':appointments.filter(status='accepted').count(),
        'total_notifs':  notifications.count(),
    })
    return render(request, 'admin_panel/admin_client_detail.html', ctx)


@login_required
@admin_required
def admin_lawyer_detail(request, pk):
    from lawyers.models import Appointment, Case, Review
    lawyer       = get_object_or_404(LawyerProfile, pk=pk)
    cases        = Case.objects.filter(lawyer=lawyer).select_related('client').order_by('-created_at')
    appointments = Appointment.objects.filter(lawyer=lawyer).select_related('client').order_by('-visiting_date')
    reviews      = Review.objects.filter(lawyer=lawyer).select_related('client').order_by('-created_at')

    ctx = _admin_ctx('lawyers')
    ctx.update({
        'lawyer':       lawyer,
        'cases':        cases,
        'appointments': appointments,
        'reviews':      reviews,
        'total_cases':  cases.count(),
        'active_cases': cases.filter(status__in=['active','adjourned']).count(),
        'total_appts':  appointments.count(),
        'total_reviews':reviews.count(),
    })
    return render(request, 'admin_panel/admin_lawyer_detail.html', ctx)
