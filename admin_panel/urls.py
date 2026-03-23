from django.urls import path
from . import views

urlpatterns = [

    # ── Dashboard ───────────────────────────────
    path('',                              views.admin_dashboard,        name='admin_dashboard'),

    # ── Lawyers ─────────────────────────────────
    path('lawyers/',                      views.admin_lawyers,          name='admin_lawyers'),
    path('lawyer/<int:pk>/verify/',       views.admin_verify_lawyer,    name='admin_verify_lawyer'),
    path('lawyer/<int:pk>/reject/',       views.admin_reject_lawyer,    name='admin_reject_lawyer'),
    path('lawyer/<int:pk>/deactivate/',   views.admin_deactivate_lawyer,name='admin_deactivate_lawyer'),

    # ── Clients ─────────────────────────────────
    path('clients/',                      views.admin_clients,          name='admin_clients'),
    path('client/<int:pk>/ban/',          views.admin_ban_client,       name='admin_ban_client'),
    path('client/<int:pk>/unban/',        views.admin_unban_client,     name='admin_unban_client'),

    # ── Cases ────────────────────────────────────
    path('cases/',                        views.admin_cases,            name='admin_cases'),

    # ── Flags ────────────────────────────────────
    path('flags/',                        views.admin_flags,            name='admin_flags'),
    path('flag/<int:pk>/resolve/',        views.admin_resolve_flag,     name='admin_resolve_flag'),

    # ── Reviews ──────────────────────────────────
    path('reviews/',                      views.admin_reviews,          name='admin_reviews'),
    path('review/<int:pk>/delete/',       views.admin_delete_review,    name='admin_delete_review'),

    # ── Reports ──────────────────────────────────
    path('reports/',                      views.admin_reports,          name='admin_reports'),

    # ── Broadcast ────────────────────────────────
    path('broadcast/',                    views.admin_broadcast,        name='admin_broadcast'),

    # ── AI Monitor ───────────────────────────────
    path('ai/',                           views.admin_ai,               name='admin_ai'),
    path('ai/flag/<int:pk>/resolve/',     views.admin_resolve_ai_flag,  name='admin_resolve_ai_flag'),
    path('client/<int:pk>/', views.admin_client_detail, name='admin_client_detail'),
    path('lawyer/<int:pk>/', views.admin_lawyer_detail, name='admin_lawyer_detail'),
]
