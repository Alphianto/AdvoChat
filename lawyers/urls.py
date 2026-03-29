from django.urls import path
from . import views

urlpatterns = [

    # ── Public ──────────────────────────────────────────────────
    path('',                                    views.lawyer_list,              name='lawyer_list'),
    path('<int:pk>/',                           views.lawyer_profile_public,    name='lawyer_profile_public'),

    # ── Lawyer Registration ─────────────────────────────────────
    path('register/',                           views.lawyer_register_view,     name='lawyer_register'),
    path('pending/',                            views.lawyer_pending_view,      name='lawyer_pending'),

    # ── Lawyer Dashboard ────────────────────────────────────────
    path('dashboard/',                          views.lawyer_dashboard,         name='lawyer_dashboard'),

    # ── Lawyer Appointments ─────────────────────────────────────
    path('appointments/',                       views.lawyer_appointments_view, name='lawyer_appointments'),
    path('appointment/<int:pk>/accept/',        views.accept_appointment,       name='accept_appointment'),
    path('appointment/<int:pk>/reject/',        views.reject_appointment,       name='reject_appointment'),

    # ── Lawyer Cases ────────────────────────────────────────────
    path('cases/',                              views.lawyer_all_cases,         name='lawyer_all_cases'),
    path('case/<int:pk>/',                      views.lawyer_case_detail,       name='lawyer_case_detail'),
    path('case/<int:case_pk>/hearing/add/',     views.add_hearing,              name='add_hearing'),
    path('case/<int:case_pk>/note/add/',        views.add_case_note,            name='add_case_note'),
    path('case/<int:case_pk>/vakalatnama/',     views.generate_vakalatnama,     name='generate_vakalatnama'),

    # ── Lawyer Profile ──────────────────────────────────────────
    path('profile/',                            views.lawyer_profile_own,       name='lawyer_profile_own'),
    path('profile/edit/',                       views.lawyer_edit_profile,      name='lawyer_edit_profile'),

    # ── Client Profile (viewed by lawyer) ───────────────────────
    path('client/<int:client_pk>/profile/',     views.view_client_profile,      name='view_client_profile'),

    # ── Client ──────────────────────────────────────────────────
    path('book/<int:lawyer_pk>/',               views.book_appointment,         name='book_appointment'),
    path('client/dashboard/',                   views.client_dashboard,         name='client_dashboard'),
    path('client/case/<int:pk>/',               views.client_case_detail,       name='client_case_detail'),
    path('client/cases/',                       views.client_cases_view,        name='client_cases'),
    path('client/case/<int:case_pk>/vaka/',     views.acknowledge_vakalatnama,  name='acknowledge_vakalatnama'),
    path('review/<int:lawyer_pk>/',             views.submit_review,            name='submit_review'),

    # ── Messages / Notifications ────────────────────────────────
    path('inbox/',                              views.inbox,                    name='inbox'),
    path('case/<int:case_pk>/message/',         views.send_message,             name='send_message'),

    # ── Chat ────────────────────────────────────────────────────
    path('case/<int:case_pk>/chat/',            views.chat_view,                name='case_chat'),
    path('case/<int:case_pk>/chat/send/',       views.send_chat_message,        name='send_chat_message'),
    path('case/<int:case_pk>/chat/poll/',       views.poll_chat_messages,       name='poll_chat_messages'),
    path('case/<int:case_pk>/vakalatnama/lawyer-sign/', views.lawyer_sign_vakalatnama, name='lawyer_sign_vakalatnama'),
    path('client/case/<int:case_pk>/rate/', views.rate_lawyer, name='rate_lawyer'),
    path('reviews/', views.lawyer_reviews, name='lawyer_reviews'),
]
