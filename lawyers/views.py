from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import (
    LawyerProfile, Appointment, Case, HearingRecord,
    CaseNote, Vakalatnama, Review, Message, ChatMessage, Notification
)


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def is_lawyer(user):
    return user.is_authenticated and user.role == 'lawyer'


def is_client(user):
    return user.is_authenticated and user.role == 'client'


def _lawyer_sidebar_ctx(lawyer):
    """Context vars required by _lawyer_sidebar.html include."""
    return {
        'lawyer':        lawyer,
        'pending_count': Appointment.objects.filter(
                             lawyer=lawyer, status='pending'
                         ).count(),
        'active_count':  Case.objects.filter(
                             lawyer=lawyer,
                             status__in=['active', 'adjourned', 'pending']
                         ).count(),
    }


# ─────────────────────────────────────────────────────────────
# PUBLIC: Lawyer List
# ─────────────────────────────────────────────────────────────
def lawyer_list(request):
    specialization = request.GET.get('specialization', '')
    city           = request.GET.get('city', '')

    lawyers = LawyerProfile.objects.filter(is_verified=True, is_available=True)
    if specialization:
        lawyers = lawyers.filter(specialization=specialization)
    if city:
        lawyers = lawyers.filter(city__icontains=city)

    recommended = []
    last_topic  = request.session.get('last_legal_topic', '')
    if last_topic:
        recommended = LawyerProfile.objects.filter(
            is_verified=True, specialization=last_topic
        )[:3]

    return render(request, 'lawyers/lawyer_list.html', {
        'lawyers':         lawyers,
        'recommended':     recommended,
        'last_topic':      last_topic,
        'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
    })


# ─────────────────────────────────────────────────────────────
# PUBLIC: Lawyer Public Profile
# ─────────────────────────────────────────────────────────────
def lawyer_profile_public(request, pk):
    lawyer    = get_object_or_404(LawyerProfile, pk=pk, is_verified=True)
    reviews   = lawyer.reviews.all().order_by('-created_at')
    languages = [lang.strip() for lang in lawyer.languages.split(',')] if lawyer.languages else []
    return render(request, 'lawyers/lawyer_profile_public.html', {
        'lawyer':    lawyer,
        'reviews':   reviews,
        'is_owner':  False,
        'languages': languages,
    })


# ─────────────────────────────────────────────────────────────
# PUBLIC: Client Profile — viewed by lawyer
# ─────────────────────────────────────────────────────────────
@login_required
def view_client_profile(request, client_pk):
    if not is_lawyer(request.user):
        messages.error(request, 'Access denied.')
        return redirect('home')

    from django.contrib.auth import get_user_model
    User   = get_user_model()
    client = get_object_or_404(User, pk=client_pk, role='client')
    lawyer = get_object_or_404(LawyerProfile, user=request.user)

    shared_cases = Case.objects.filter(
        lawyer=lawyer, client=client
    ).order_by('-created_at')

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'client':       client,
        'shared_cases': shared_cases,
        'active_page':  'cases',
    })
    return render(request, 'lawyers/client_profile_view.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Register
# ─────────────────────────────────────────────────────────────
def lawyer_register_view(request):
    from django.contrib.auth import get_user_model
    User = get_user_model()

    if request.user.is_authenticated and request.user.role == 'lawyer':
        return redirect('lawyer_dashboard')

    if request.method == 'POST':
        username       = request.POST.get('username', '').strip()
        email          = request.POST.get('email', '').strip()
        password1      = request.POST.get('password1', '')
        password2      = request.POST.get('password2', '')
        first_name     = request.POST.get('first_name', '').strip()
        last_name      = request.POST.get('last_name', '').strip()
        bar_council_id = request.POST.get('bar_council_id', '').strip()

        if password1 != password2:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'lawyers/lawyer_register.html', {
                'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
                'data': request.POST,
            })

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return render(request, 'lawyers/lawyer_register.html', {
                'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
                'data': request.POST,
            })

        if LawyerProfile.objects.filter(bar_council_id=bar_council_id).exists():
            messages.error(request, 'Bar Council ID already registered.')
            return render(request, 'lawyers/lawyer_register.html', {
                'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
                'data': request.POST,
            })

        try:
            user = User.objects.create_user(
                username=username, email=email, password=password1,
                role='lawyer', first_name=first_name, last_name=last_name,
            )
            phone = request.POST.get('phone', '').strip()
            if phone:
                user.phone = phone
                user.save()

            LawyerProfile.objects.create(
                user             = user,
                first_name       = first_name,
                last_name        = last_name,
                bar_council_id   = bar_council_id,
                specialization   = request.POST.get('specialization'),
                experience_years = int(request.POST.get('experience_years', 0)),
                city             = request.POST.get('city', '').strip(),
                state            = request.POST.get('state', '').strip(),
                languages        = request.POST.get('languages', '').strip(),
                consultation_fee = request.POST.get('consultation_fee', 0),
                about            = request.POST.get('about', '').strip(),
                profile_photo    = request.FILES.get('profile_photo'),
            )
            login(request, user)
            return redirect('lawyer_pending')

        except Exception as e:
            messages.error(request, f'Registration failed: {e}')

    return render(request, 'lawyers/lawyer_register.html', {
        'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
    })


def lawyer_pending_view(request):
    return render(request, 'lawyers/lawyer_pending.html')


# ─────────────────────────────────────────────────────────────
# LAWYER: Dashboard
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_dashboard(request):
    if not is_lawyer(request.user):
        messages.error(request, 'Access denied.')
        return redirect('home')

    lawyer = get_object_or_404(LawyerProfile, user=request.user)
    if not lawyer.is_verified:
        return redirect('lawyer_pending')

    pending_appointments = Appointment.objects.filter(
        lawyer=lawyer, status='pending'
    ).order_by('visiting_date')

    active_cases = Case.objects.filter(
        lawyer=lawyer
    ).exclude(status='closed').order_by('-created_at')

    unread_messages = Message.objects.filter(
        receiver=request.user, is_read=False
    ).order_by('-sent_at')[:5]

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'pending_appointments': pending_appointments,
        'active_cases':         active_cases,
        'unread_messages':      unread_messages,
        'message_count':        unread_messages.count(),
        'active_page':          'dashboard',
    })
    return render(request, 'lawyers/lawyer_dashboard.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Accept Appointment → auto-create Case
# ─────────────────────────────────────────────────────────────
@login_required
def accept_appointment(request, pk):
    lawyer  = get_object_or_404(LawyerProfile, user=request.user)
    appt    = get_object_or_404(Appointment, pk=pk, lawyer=lawyer)
 
    if request.method == 'POST':
        action          = request.POST.get('action')
        lawyer_remarks  = request.POST.get('lawyer_remarks', '').strip()
        revised_fee     = request.POST.get('revised_fee', '').strip()
        gen_vaka        = request.POST.get('generate_vakalatnama') == '1'
 
        if action == 'accept':
            appt.status = 'accepted'
            appt.lawyer_remarks = lawyer_remarks
            appt.save()
 
            # Use client-provided court info for existing cases
            court_name  = appt.court_name  if appt.case_category == 'existing' else ''
            case_number = appt.case_number if appt.case_category == 'existing' else ''
 
            # Create the Case
            case = Case.objects.create(
                appointment       = appt,
                client            = appt.client,
                lawyer            = lawyer,
                case_type         = appt.case_type or lawyer.specialization,
                case_title        = f"{appt.client.get_full_name() or appt.client.username} — Case",
                court_name        = court_name,
                case_number       = case_number,
                status            = 'active',
                start_date        = appt.visiting_date,
            )
 
            # Apply revised fee if provided
            if revised_fee:
                try:
                    case.consultation_fee_override = float(revised_fee)
                except ValueError:
                    pass
 
            # Auto-generate Vakalatnama for court cases
            if gen_vaka and appt.case_type in ['criminal', 'civil', 'family', 'property']:
                Vakalatnama.objects.get_or_create(
                    case=case,
                    defaults={
                        'client_name':    appt.client.get_full_name() or appt.client.username,
                        'client_address': '',
                        'lawyer_name':    lawyer.full_name,
                        'court_name':     court_name or '[Court TBD]',
                        'powers_granted': 'To appear, plead, and act on my behalf in all proceedings related to the above case.',
                    }
                )
 
            # Notify client
            fee_msg = f" The consultation fee has been revised to ₹{revised_fee}." if revised_fee else ""
            Message.objects.create(
                sender   = request.user,
                receiver = appt.client,
                case     = case,
                content  = f"Your appointment has been accepted!{fee_msg} {lawyer_remarks}".strip(),
            )
            messages.success(request, 'Appointment accepted and case created.')
 
        elif action == 'reject':
            appt.status = 'rejected'
            appt.lawyer_remarks = lawyer_remarks
            appt.save()
 
            Message.objects.create(
                sender   = request.user,
                receiver = appt.client,
                content  = f"Your appointment request was declined. {lawyer_remarks}".strip(),
            )
            messages.info(request, 'Appointment declined.')
 
        return redirect('lawyer_dashboard')
 
    return render(request, 'lawyers/accept_appointment.html', {'appointment': appt})


# ─────────────────────────────────────────────────────────────
# LAWYER: Reject Appointment
# ─────────────────────────────────────────────────────────────
@login_required
def reject_appointment(request, pk):
    # Redirect to accept page — rejection is now handled there
    return redirect('accept_appointment', pk=pk)


# ─────────────────────────────────────────────────────────────
# LAWYER: Case Detail
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_case_detail(request, pk):
    if request.user.is_staff or getattr(request.user, 'role', '') == 'admin':
        case = get_object_or_404(Case, pk=pk)
        lawyer = case.lawyer
    else:
        lawyer = get_object_or_404(LawyerProfile, user=request.user)
        case   = get_object_or_404(Case, pk=pk, lawyer=lawyer)
    hearings = case.hearings.all()
    notes    = case.notes.all()
    vaka     = getattr(case, 'vakalatnama', None)

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'case':        case,
        'hearings':    hearings,
        'notes':       notes,
        'vaka':        vaka,
        'active_page': 'cases',
    })
    return render(request, 'lawyers/lawyer_case_detail.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Add Hearing Record
# ─────────────────────────────────────────────────────────────
@login_required
def add_hearing(request, case_pk):
    lawyer = get_object_or_404(LawyerProfile, user=request.user)
    case   = get_object_or_404(Case, pk=case_pk, lawyer=lawyer)

    if request.method == 'POST':
        next_date = request.POST.get('next_hearing_date') or None
        HearingRecord.objects.create(
            case              = case,
            hearing_date      = request.POST.get('hearing_date'),
            case_report       = request.POST.get('case_report'),
            next_hearing_date = next_date,
            documents_needed  = request.POST.get('documents_needed', ''),
            court_fee         = request.POST.get('court_fee', 0),
            lawyer_fee        = request.POST.get('lawyer_fee', 0),
            fee_notes         = request.POST.get('fee_notes', ''),
            added_by          = request.user,
        )
        if next_date:
            case.next_hearing_date = next_date
        case.status = request.POST.get('case_status', case.status)
        case.save()

        Notification.objects.create(
            user       = case.client,
            notif_type = 'hearing_update',
            title      = f'Hearing update for: {case.case_title}',
            message    = f'New hearing record added. Next hearing: {next_date or "TBD"}',
            link       = f'/lawyers/client/case/{case.pk}/',
        )

        messages.success(request, 'Hearing record added.')
        new_status = request.POST.get('case_status', case.status)
        if new_status in ['closed', 'disposed']:
            return redirect('rate_lawyer', case_pk=case.pk)  # ← new
        return redirect('lawyer_case_detail', pk=case.pk)

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'case':           case,
        'status_choices': Case.STATUS_CHOICES,
        'today':          timezone.now().date(),
        'active_page':    'cases',
    })
    return render(request, 'lawyers/add_hearing.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Add Case Note (private)
# ─────────────────────────────────────────────────────────────
@login_required
def add_case_note(request, case_pk):
    lawyer = get_object_or_404(LawyerProfile, user=request.user)
    case   = get_object_or_404(Case, pk=case_pk, lawyer=lawyer)
    if request.method == 'POST':
        CaseNote.objects.create(
            case=case, added_by=request.user,
            content=request.POST.get('content'),
        )
        messages.success(request, 'Note added.')
    return redirect('lawyer_case_detail', pk=case.pk)


# ─────────────────────────────────────────────────────────────
# LAWYER: Generate Vakalatnama
# ─────────────────────────────────────────────────────────────
@login_required
def generate_vakalatnama(request, case_pk):
    lawyer = get_object_or_404(LawyerProfile, user=request.user)
    case   = get_object_or_404(Case, pk=case_pk, lawyer=lawyer)

    vaka, _ = Vakalatnama.objects.get_or_create(
        case=case,
        defaults={
            'client_name':    case.client.get_full_name() or case.client.username,
            'client_address': getattr(case.client, 'address', '') or '',
            'lawyer_name':    lawyer.full_name,
            'court_name':     case.court_name,
        }
    )

    if request.method == 'POST':
        vaka.client_name    = request.POST.get('client_name', vaka.client_name)
        vaka.client_address = request.POST.get('client_address', '')
        vaka.court_name     = request.POST.get('court_name', vaka.court_name)
        vaka.powers_granted = request.POST.get('powers_granted', vaka.powers_granted)
        vaka.save()
        messages.success(request, 'Vakalatnama saved.')
        return redirect('lawyer_case_detail', pk=case.pk)

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({'case': case, 'vaka': vaka, 'active_page': 'cases'})
    return render(request, 'lawyers/vakalatnama_form.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Own Profile
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_profile_own(request):
    lawyer    = get_object_or_404(LawyerProfile, user=request.user)
    reviews   = lawyer.reviews.all().order_by('-created_at')
    languages = [lang.strip() for lang in lawyer.languages.split(',')] if lawyer.languages else []
    return render(request, 'lawyers/lawyer_profile_public.html', {
        'lawyer':    lawyer,
        'reviews':   reviews,
        'is_owner':  True,
        'languages': languages,
    })


# ─────────────────────────────────────────────────────────────
# LAWYER: Edit Profile
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_edit_profile(request):
    lawyer = get_object_or_404(LawyerProfile, user=request.user)

    if request.method == 'POST':
        lawyer.first_name       = request.POST.get('first_name', lawyer.first_name).strip()
        lawyer.last_name        = request.POST.get('last_name',  lawyer.last_name).strip()
        lawyer.specialization   = request.POST.get('specialization', lawyer.specialization)
        lawyer.experience_years = int(request.POST.get('experience_years', lawyer.experience_years))
        lawyer.city             = request.POST.get('city', lawyer.city)
        lawyer.state            = request.POST.get('state', lawyer.state)
        lawyer.languages        = request.POST.get('languages', lawyer.languages)
        lawyer.consultation_fee = request.POST.get('consultation_fee', lawyer.consultation_fee)
        lawyer.about            = request.POST.get('about', lawyer.about)
        lawyer.is_available     = request.POST.get('is_available') == 'on'
        if request.FILES.get('profile_photo'):
            lawyer.profile_photo = request.FILES['profile_photo']
        lawyer.save()

        request.user.first_name = lawyer.first_name
        request.user.last_name  = lawyer.last_name
        request.user.save()

        messages.success(request, 'Profile updated successfully.')
        return redirect('lawyer_profile_own')

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'specializations': LawyerProfile.SPECIALIZATION_CHOICES,
        'active_page':     'edit_profile',
    })
    return render(request, 'lawyers/lawyer_edit_profile.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: All Cases
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_all_cases(request):
    if not is_lawyer(request.user):
        return redirect('home')

    lawyer        = get_object_or_404(LawyerProfile, user=request.user)
    status_filter = request.GET.get('status', '')
    all_cases     = Case.objects.filter(lawyer=lawyer).order_by('-created_at')

    if status_filter:
        all_cases = all_cases.filter(status=status_filter)

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'all_cases':      all_cases,
        'status_filter':  status_filter,
        'status_choices': Case.STATUS_CHOICES,
        'disposed_count': Case.objects.filter(lawyer=lawyer, status='disposed').count(),
        'closed_count':   Case.objects.filter(lawyer=lawyer, status='closed').count(),
        'message_count':  Message.objects.filter(receiver=request.user, is_read=False).count(),
        'active_page':    'cases',
    })
    return render(request, 'lawyers/lawyer_all_cases.html', ctx)


# ─────────────────────────────────────────────────────────────
# LAWYER: Appointments Page
# ─────────────────────────────────────────────────────────────
@login_required
def lawyer_appointments_view(request):
    if not is_lawyer(request.user):
        return redirect('home')

    lawyer        = get_object_or_404(LawyerProfile, user=request.user)
    status_filter = request.GET.get('status', 'all')

    all_appts = Appointment.objects.filter(
        lawyer=lawyer
    ).select_related('client').order_by('-visiting_date', '-visiting_time')

    stats = {
        'total':     all_appts.count(),
        'pending':   all_appts.filter(status='pending').count(),
        'accepted':  all_appts.filter(status='accepted').count(),
        'rejected':  all_appts.filter(status='rejected').count(),
        'completed': all_appts.filter(status='completed').count(),
        'cancelled': all_appts.filter(status='cancelled').count(),
    }

    appointments = all_appts if status_filter == 'all' else all_appts.filter(status=status_filter)

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'appointments':  appointments,
        'stats':         stats,
        'status_filter': status_filter,
        'message_count': Message.objects.filter(receiver=request.user, is_read=False).count(),
        'active_page':   'appointments',
    })
    return render(request, 'lawyers/lawyer_appointments.html', ctx)


# ─────────────────────────────────────────────────────────────
# CLIENT: Book Appointment
# ─────────────────────────────────────────────────────────────
@login_required
def book_appointment(request, lawyer_pk):
    lawyer = get_object_or_404(LawyerProfile, pk=lawyer_pk, is_verified=True)
 
    if request.method == 'POST':
        visiting_date  = request.POST.get('visiting_date')
        visiting_time  = request.POST.get('visiting_time') or None
        reason         = request.POST.get('reason', '').strip()
        case_category  = request.POST.get('case_category', 'new')
        case_type      = request.POST.get('case_type', '')
        court_name     = request.POST.get('court_name', '').strip()
        case_number    = request.POST.get('case_number', '').strip()
        fir_number     = request.POST.get('fir_number', '').strip()
        documents      = request.FILES.get('documents')
 
        if not visiting_date or not reason:
            messages.error(request, 'Please fill in all required fields.')
            return render(request, 'lawyers/book_appointment.html', {'lawyer': lawyer})
 
        appt = Appointment.objects.create(
            client        = request.user,
            lawyer        = lawyer,
            visiting_date = visiting_date,
            visiting_time = visiting_time,
            reason        = reason,
            case_category = case_category,
            case_type     = case_type,
            court_name    = court_name,
            case_number   = case_number,
            fir_number    = fir_number,
        )
        if documents:
            appt.documents = documents
            appt.save()
 
        # Notify lawyer via Message
        Message.objects.create(
            sender   = request.user,
            receiver = lawyer.user,
            content  = f"New appointment request from {request.user.get_full_name() or request.user.username} for {visiting_date}. Case: {case_type or 'Not specified'}.",
        )
 
        messages.success(request, 'Appointment request submitted! The lawyer will review and respond soon.')
        return redirect('client_dashboard')
 
    return render(request, 'lawyers/book_appointment.html', {'lawyer': lawyer})


# ─────────────────────────────────────────────────────────────
# CLIENT: Dashboard
# ─────────────────────────────────────────────────────────────
@login_required
def client_dashboard(request):
    if not is_client(request.user):
        messages.error(request, 'Access denied.')
        return redirect('home')

    appointments = Appointment.objects.filter(client=request.user).order_by('-created_at')
    cases        = Case.objects.filter(client=request.user).order_by('-created_at')
    last_topic   = request.session.get('last_legal_topic', '')
    recommended  = LawyerProfile.objects.filter(
        is_verified=True, specialization=last_topic
    )[:3] if last_topic else []

    return render(request, 'lawyers/client_dashboard.html', {
        'appointments': appointments,
        'cases':        cases,
        'recommended':  recommended,
        'last_topic':   last_topic,
        'active_page':  'dashboard',
    })


# ─────────────────────────────────────────────────────────────
# CLIENT: Case Detail
# ─────────────────────────────────────────────────────────────
@login_required
def client_case_detail(request, pk):
    case     = get_object_or_404(Case, pk=pk, client=request.user)
    hearings = case.hearings.all()
    vaka     = getattr(case, 'vakalatnama', None)
    latest   = hearings.first()
    return render(request, 'lawyers/client_case_detail.html', {
        'case': case, 'hearings': hearings, 'latest': latest, 'vaka': vaka,
        'active_page': 'cases',
    })


# ─────────────────────────────────────────────────────────────
# CLIENT: Cases List
# ─────────────────────────────────────────────────────────────
@login_required
def client_cases_view(request):
    if not is_client(request.user):
        return redirect('home')

    status_filter = request.GET.get('status', '')
    base_qs       = Case.objects.filter(client=request.user)
    cases         = base_qs.order_by('-created_at')
    if status_filter:
        cases = cases.filter(status=status_filter)

    stats = {
        'total':    base_qs.count(),
        'active':   base_qs.filter(status='active').count(),
        'adjourned':base_qs.filter(status='adjourned').count(),
        'pending':  base_qs.filter(status='pending').count(),
        'disposed': base_qs.filter(status='disposed').count(),
        'closed':   base_qs.filter(status='closed').count(),
    }

    return render(request, 'lawyers/client_cases.html', {
        'cases':          cases,
        'stats':          stats,
        'status_filter':  status_filter,
        'status_choices': Case.STATUS_CHOICES,
        'active_page':    'cases',
    })


# ─────────────────────────────────────────────────────────────
# CLIENT: Acknowledge Vakalatnama
# ─────────────────────────────────────────────────────────────
@login_required
def acknowledge_vakalatnama(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk, client=request.user)
    vaka = get_object_or_404(Vakalatnama, case=case)

    if request.method == 'POST':
        vaka.client_signature = request.POST.get('client_signature', '')
        vaka.signed_date      = timezone.now().date()
        vaka.is_acknowledged  = True
        vaka.save()
        messages.success(request, 'Vakalatnama acknowledged successfully.')
        return redirect('client_case_detail', pk=case.pk)

    return render(request, 'lawyers/acknowledge_vakalatnama.html', {'case': case, 'vaka': vaka})


# ─────────────────────────────────────────────────────────────
# LAWYER: Inbox / Notifications
# ─────────────────────────────────────────────────────────────
@login_required
def inbox(request):
    if not is_lawyer(request.user):
        return redirect('home')

    lawyer = get_object_or_404(LawyerProfile, user=request.user)

    # Mark all unread as read when inbox is opened
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    Message.objects.filter(receiver=request.user, is_read=False).update(is_read=True)

    # Active cases with upcoming hearings
    active_cases = Case.objects.filter(
        lawyer=lawyer
    ).exclude(status='closed').order_by('next_hearing_date')

    # Pending appointment requests
    pending_appointments = Appointment.objects.filter(
        lawyer=lawyer, status='pending'
    ).order_by('created_at')

    # Recent reviews (last 30 days) — uses timedelta
    recent_reviews = Review.objects.filter(
        lawyer=lawyer,
        created_at__gte=timezone.now() - timedelta(days=30)
    ).order_by('-created_at')[:5]

    # All notifications for type-filter tabs
    type_filter       = request.GET.get('type', 'all')
    all_notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')

    type_map = {
        'accepted': 'appointment_accepted',
        'rejected': 'appointment_rejected',
        'chat':     'new_chat',
        'hearing':  'hearing_update',
    }

    if type_filter != 'all' and type_filter in type_map:
        filtered_notifications = all_notifications.filter(notif_type=type_map[type_filter])
    else:
        filtered_notifications = all_notifications

    # unread_count is always 0 now (we just marked them read) — capture BEFORE marking above
    # Actually re-calculate from the fetched set before update runs
    unread_count = 0  # Already marked read above; badge is shown from context processor

    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'active_cases':           active_cases,
        'pending_appointments':   pending_appointments,
        'recent_reviews':         recent_reviews,
        'lawyer_notifications':   all_notifications,
        'filtered_notifications': filtered_notifications,
        'type_filter':            type_filter,
        'unread_count':           unread_count,
        'active_page':            'notifications',
    })
    return render(request, 'lawyers/inbox.html', ctx)


@login_required
def send_message(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        messages.error(request, 'Access denied.')
        return redirect('home')

    if request.method == 'POST':
        receiver = case.lawyer.user if request.user == case.client else case.client
        Message.objects.create(
            sender=request.user, receiver=receiver,
            case=case, content=request.POST.get('content'),
        )
        messages.success(request, 'Message sent.')
        if request.user == case.client:
            return redirect('client_case_detail', pk=case.pk)
        return redirect('lawyer_case_detail', pk=case.pk)

    return redirect('home')


# ─────────────────────────────────────────────────────────────
# CHAT: WhatsApp-style
# ─────────────────────────────────────────────────────────────
@login_required
def chat_view(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        messages.error(request, 'Access denied.')
        return redirect('home')

    ChatMessage.objects.filter(
        case=case, is_read=False
    ).exclude(sender=request.user).update(is_read=True)

    chat_messages = ChatMessage.objects.filter(case=case).order_by('sent_at')

    if request.user == case.client:
        other_user  = case.lawyer.user
        other_name  = f'Adv. {case.lawyer.full_name}'
        other_photo = case.lawyer.profile_photo
        template    = 'lawyers/chat_client.html'
    else:
        other_user  = case.client
        other_name  = case.client.get_full_name() or case.client.username
        other_photo = getattr(case.client, 'profile_photo', None)
        template    = 'lawyers/chat_lawyer.html'

    return render(request, template, {
        'case':          case,
        'chat_messages': chat_messages,
        'other_user':    other_user,
        'other_name':    other_name,
        'other_photo':   other_photo,
        'is_closed':     case.status == 'closed',
    })


@login_required
@require_POST
def send_chat_message(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        return JsonResponse({'error': 'Access denied'}, status=403)

    content    = request.POST.get('content', '').strip()
    attachment = request.FILES.get('attachment')
    file_type  = 'text'

    if attachment:
        ext = attachment.name.lower().rsplit('.', 1)[-1]
        if ext in {'jpg', 'jpeg', 'png', 'gif', 'webp'}:
            file_type = 'image'
        elif ext in {'mp4', 'mov', 'avi', 'webm'}:
            file_type = 'video'
        elif ext in {'mp3', 'ogg', 'wav', 'm4a', 'aac'}:
            file_type = 'audio'
        else:
            file_type = 'image'

    if not content and not attachment:
        return JsonResponse({'error': 'Empty message'}, status=400)

    msg = ChatMessage.objects.create(
        case=case, sender=request.user,
        content=content, attachment=attachment, file_type=file_type,
    )

    sender_display = request.user.get_full_name() or request.user.username
    notif_message  = content[:100] if content else '📎 Sent an attachment'

    if request.user == case.client:
        Notification.objects.create(
            user       = case.lawyer.user,
            notif_type = 'new_chat',
            title      = f'{sender_display} sent you a message',
            message    = notif_message,
            link       = f'/lawyers/case/{case.pk}/chat/',
        )
    else:
        Notification.objects.create(
            user       = case.client,
            notif_type = 'new_chat',
            title      = f'Adv. {case.lawyer.full_name} sent you a message',
            message    = notif_message,
            link       = f'/lawyers/client/case/{case.pk}/',
        )

    sender_photo = None
    if request.user == case.lawyer.user and case.lawyer.profile_photo:
        sender_photo = case.lawyer.profile_photo.url
    elif hasattr(request.user, 'profile_photo') and request.user.profile_photo:
        sender_photo = request.user.profile_photo.url

    return JsonResponse({
        'id':           msg.id,
        'content':      msg.content,
        'file_type':    msg.file_type,
        'attachment':   msg.attachment.url if msg.attachment else None,
        'sent_at':      msg.sent_at.strftime('%H:%M'),
        'sent_date':    msg.sent_at.strftime('%d %b %Y'),
        'sender_name':  sender_display,
        'sender_photo': sender_photo,
        'is_mine':      True,
    })


@login_required
def poll_chat_messages(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk)

    if request.user != case.client and request.user != case.lawyer.user:
        return JsonResponse({'error': 'Access denied'}, status=403)

    after_id = int(request.GET.get('after', 0))
    new_msgs = ChatMessage.objects.filter(case=case, id__gt=after_id).order_by('sent_at')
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

# ─────────────────────────────────────────────────────────────
# Vakalatnama
# ─────────────────────────────────────────────────────────────

@login_required
def lawyer_sign_vakalatnama(request, case_pk):
    lawyer = get_object_or_404(LawyerProfile, user=request.user)
    case   = get_object_or_404(Case, pk=case_pk, lawyer=lawyer)
    vaka   = get_object_or_404(Vakalatnama, case=case)

    if request.method == 'POST' and vaka.is_acknowledged and not vaka.is_lawyer_signed:
        vaka.lawyer_signature   = request.POST.get('lawyer_signature', '').strip()
        vaka.lawyer_signed_date = timezone.now().date()
        vaka.is_lawyer_signed   = True
        vaka.save()
        Notification.objects.create(
            user       = case.client,
            notif_type = 'case_update',
            title      = f'Vakalatnama fully executed — {case.case_title}',
            message    = f'Adv. {lawyer.full_name} has countersigned. The document is now legally valid.',
            link       = f'/lawyers/client/case/{case.pk}/',
        )
        messages.success(request, 'Vakalatnama countersigned successfully.')
    return redirect('lawyer_case_detail', pk=case.pk)

# ─────────────────────────────────────────────────────────────
# CLIENT: Submit Review
# ─────────────────────────────────────────────────────────────

@login_required
def rate_lawyer(request, case_pk):
    """Show the review/rating page for a closed or settled case."""
    if not is_client(request.user):
        return redirect('home')
 
    case = get_object_or_404(Case, pk=case_pk, client=request.user)
 
    # Only allow rating when case is closed/disposed (not active)
    RATEABLE = ['closed', 'disposed']
    if case.status not in RATEABLE:
        messages.warning(request, "You can only rate a lawyer after the case is closed.")
        return redirect('client_case_detail', pk=case_pk)
 
    existing = Review.objects.filter(client=request.user, lawyer=case.lawyer).first()
 
    return render(request, 'lawyers/rate_lawyer.html', {
        'case':            case,
        'already_reviewed': existing is not None,
        'review':          existing,
        # Pass a list of ints so template can {% for i in review_stars %}★{% endfor %}
        'review_stars':    list(range(existing.rating)) if existing else [],
        'active_page':     'cases',
    })


@login_required
def submit_review(request, lawyer_pk):
    lawyer = get_object_or_404(LawyerProfile, pk=lawyer_pk)
 
    if request.method == 'POST':
        rating  = int(request.POST.get('rating', 5))
        comment = request.POST.get('comment', '').strip()
        case_pk = request.POST.get('case_pk')
 
        Review.objects.update_or_create(
            client=request.user, lawyer=lawyer,
            defaults={
                'rating':  rating,
                'comment': comment,
                # Optional: store case FK if your Review model has case field
                # 'case': Case.objects.filter(pk=case_pk).first(),
            }
        )
 
        # Recalculate lawyer average rating
        reviews = lawyer.reviews.all()
        count   = reviews.count()
        if count > 0:
            lawyer.rating = sum(r.rating for r in reviews) / count
            lawyer.save()
 
        messages.success(request, 'Review submitted — thank you!')
 
        # Redirect back so the JS success modal can fire (or fallback to case detail)
        if case_pk:
            return redirect('rate_lawyer', case_pk=case_pk)
        return redirect('client_cases')
 
    return redirect('lawyer_profile_public', pk=lawyer_pk)


# ── PART A: lawyer_reviews VIEW ───────────────────────────────
# Paste this as a NEW function in lawyers/views.py
 
from datetime import timedelta   # already imported in your file
from django.utils import timezone  # already imported
 
@login_required
def lawyer_reviews(request):
    """Lawyer sees all their received reviews with stats."""
    if not is_lawyer(request.user):
        return redirect('home')
 
    lawyer = get_object_or_404(LawyerProfile, user=request.user)
 
    # All reviews for this lawyer, newest first
    all_reviews = lawyer.reviews.all().order_by('-created_at')
 
    # Filter by star rating
    stars_filter = request.GET.get('stars', 'all')
    if stars_filter == '5':
        reviews = all_reviews.filter(rating=5)
    elif stars_filter == '4':
        reviews = all_reviews.filter(rating=4)
    elif stars_filter == '3':
        reviews = all_reviews.filter(rating=3)
    elif stars_filter == 'low':
        reviews = all_reviews.filter(rating__lte=2)
    else:
        reviews = all_reviews
 
    # ── Stats ──────────────────────────────────────────────────
    total_reviews = all_reviews.count()
    avg_rating    = lawyer.rating or 0          # already stored on model
    avg_rating_int = int(round(avg_rating))
 
    # Reviews this calendar month
    now = timezone.now()
    recent_count = all_reviews.filter(
        created_at__year=now.year,
        created_at__month=now.month,
    ).count()
 
    # Per-star breakdown for the bar chart (5 → 1, descending)
    star_breakdown = []
    for s in range(5, 0, -1):
        cnt = all_reviews.filter(rating=s).count()
        pct = int((cnt / total_reviews * 100)) if total_reviews else 0
        star_breakdown.append({'stars': s, 'count': cnt, 'pct': pct})
 
    # Add helper ranges to each review object so the template can render stars
    # (safer than adding model methods — works without touching models.py)
    for r in reviews:
        r.star_range       = range(r.rating)
        r.empty_star_range = range(5 - r.rating)
 
    ctx = _lawyer_sidebar_ctx(lawyer)
    ctx.update({
        'reviews':       reviews,
        'stars_filter':  stars_filter,
        'total_reviews': total_reviews,
        'avg_rating':    avg_rating,
        'avg_rating_int':avg_rating_int,
        'recent_count':  recent_count,
        'star_breakdown':star_breakdown,
        'five_range':    range(5),     # for the big star display
        'active_page':   'reviews',
    })
    return render(request, 'lawyers/lawyer_reviews.html', ctx)
 