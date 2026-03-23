from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('client', 'Client'),
        ('lawyer', 'Lawyer'),
        ('admin',  'Admin'),
    ]
    role          = models.CharField(max_length=10, choices=ROLE_CHOICES, default='client')
    phone         = models.CharField(max_length=15, blank=True)
    address       = models.TextField(blank=True, help_text='Full address of the client')
    profile_photo = models.ImageField(upload_to='client_photos/', blank=True, null=True)

    def is_lawyer(self):
        return self.role == 'lawyer'

    def is_admin_user(self):
        return self.role == 'admin'

    def get_display_name(self):
        return self.get_full_name() or self.username
