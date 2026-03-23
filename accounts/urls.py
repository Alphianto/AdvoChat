from django.urls import path
from . import views

urlpatterns = [
    path('register/',                         views.register_view,              name='register'),
    path('login/',                            views.login_view,                 name='login'),
    path('logout/',                           views.logout_view,                name='logout'),
    path('profile/',                          views.client_profile_view,        name='client_profile'),
    path('profile/edit/',                     views.client_edit_profile_view,   name='client_edit_profile'),

    # Notifications
    path('notifications/',                    views.client_notifications_view,  name='client_notifications'),
    path('notifications/mark-read/',          views.mark_notifications_read,    name='mark_notifications_read'),

    # Client appointments (dedicated page)
    path('appointments/',                     views.client_appointments_view,   name='client_appointments'),
]
