from django.db import models
from django.conf import settings

# ─────────────────────────────────────────────
# 1. LAWYER PROFILE
# ─────────────────────────────────────────────
class LawyerProfile(models.Model):

    SPECIALIZATION_CHOICES = [
        ('criminal',   'Criminal Law'),
        ('civil',      'Civil Law'),
        ('family',     'Family / Divorce Law'),
        ('property',   'Property Law'),
        ('consumer',   'Consumer Law'),
        ('corporate',  'Corporate Law'),
        ('labour',     'Labour Law'),
        ('cyber',      'Cyber Law'),
        ('tax',        'Tax Law'),
        ('other',      'Other'),
    ]

    user              = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='lawyer_profile')
    first_name        = models.CharField(max_length=50)
    last_name         = models.CharField(max_length=50)
    bar_council_id    = models.CharField(max_length=30, unique=True)
    specialization    = models.CharField(max_length=20, choices=SPECIALIZATION_CHOICES)
    experience_years  = models.PositiveIntegerField(default=0)
    city              = models.CharField(max_length=50)
    state             = models.CharField(max_length=50)
    languages         = models.CharField(max_length=100, help_text='e.g. English, Malayalam, Hindi')
    consultation_fee  = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    about             = models.TextField(blank=True)
    profile_photo     = models.ImageField(upload_to='lawyer_photos/', blank=True, null=True)
    is_verified       = models.BooleanField(default=False)
    is_available      = models.BooleanField(default=True)
    rating            = models.FloatField(default=0.0)
    created_at        = models.DateTimeField(auto_now_add=True)

    @property                                                 # ← add this
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return f"{self.full_name} ({self.get_specialization_display()})"


# ─────────────────────────────────────────────
# 2. APPOINTMENT
# ─────────────────────────────────────────────
class Appointment(models.Model):
        
    CASE_CATEGORY_CHOICES = [
        ('new',      'New Case / First Consultation'),
        ('existing', 'Existing / Already Filed Case'),
    ]

    STATUS_CHOICES = [
        ('pending',   'Pending'),
        ('accepted',  'Accepted'),
        ('rejected',  'Rejected'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    client            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appointments')
    lawyer            = models.ForeignKey(LawyerProfile, on_delete=models.CASCADE, related_name='appointments')
    visiting_date     = models.DateField()
    visiting_time     = models.TimeField(blank=True, null=True)
    reason            = models.TextField(help_text='Brief reason for appointment')
    status            = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    lawyer_remarks    = models.TextField(blank=True, help_text='Lawyer note on accept/reject')
    case_category  = models.CharField(max_length=10, choices=CASE_CATEGORY_CHOICES, default='new', blank=True)
    case_type      = models.CharField(max_length=20, choices=LawyerProfile.SPECIALIZATION_CHOICES, blank=True)
    court_name     = models.CharField(max_length=150, blank=True, help_text='Court where case is filed')
    case_number    = models.CharField(max_length=50,  blank=True, help_text='Court-assigned case number')
    fir_number     = models.CharField(max_length=50,  blank=True, help_text='FIR number for criminal cases')
    documents      = models.FileField(upload_to='appointment_docs/', blank=True, null=True)
    created_at        = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Appt: {self.client} → {self.lawyer.full_name} on {self.visiting_date} [{self.status}]"


# ─────────────────────────────────────────────
# 3. CASE  (created automatically when appointment is accepted)
# ─────────────────────────────────────────────
class Case(models.Model):

    CASE_TYPE_CHOICES = [
        ('criminal',  'Criminal'),
        ('civil',     'Civil'),
        ('family',    'Family / Divorce'),
        ('property',  'Property'),
        ('consumer',  'Consumer'),
        ('corporate', 'Corporate'),
        ('labour',    'Labour'),
        ('cyber',     'Cyber'),
        ('tax',       'Tax'),
        ('other',     'Other'),
    ]

    STATUS_CHOICES = [
        ('active',    'Active'),
        ('adjourned', 'Adjourned'),
        ('pending',   'Pending Judgment'),
        ('disposed',  'Disposed'),
        ('closed',    'Closed'),
    ]

    appointment       = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='case')
    client            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cases')
    lawyer            = models.ForeignKey(LawyerProfile, on_delete=models.CASCADE, related_name='cases')
    case_number       = models.CharField(max_length=50, blank=True, help_text='Court-assigned case number')
    case_type         = models.CharField(max_length=20, choices=CASE_TYPE_CHOICES)
    case_title        = models.CharField(max_length=200)
    court_name        = models.CharField(max_length=150, blank=True)
    status            = models.CharField(max_length=15, choices=STATUS_CHOICES, default='active')
    start_date        = models.DateField(help_text='Visiting / case start date')
    next_hearing_date = models.DateField(blank=True, null=True)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Case: {self.case_title} | {self.client} ↔ {self.lawyer.full_name} [{self.status}]"


# ─────────────────────────────────────────────
# 4. HEARING RECORD  (one entry per court date)
# ─────────────────────────────────────────────
class HearingRecord(models.Model):

    case              = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='hearings')
    hearing_date      = models.DateField()
    case_report       = models.TextField(help_text='What happened in court today')
    next_hearing_date = models.DateField(blank=True, null=True)
    documents_needed  = models.TextField(blank=True, help_text='Documents client must bring for next hearing')
    court_fee         = models.DecimalField(max_digits=8, decimal_places=2, default=0, help_text='Court stamp / filing fee for this hearing')
    lawyer_fee        = models.DecimalField(max_digits=8, decimal_places=2, default=0, help_text='Lawyer professional fee for this hearing')
    fee_notes         = models.CharField(max_length=255, blank=True, help_text='Any extra fee notes')
    added_by          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='hearing_records')
    created_at        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-hearing_date']

    def __str__(self):
        return f"Hearing on {self.hearing_date} | Case: {self.case.case_title}"

    def total_fee(self):
        return self.court_fee + self.lawyer_fee


# ─────────────────────────────────────────────
# 5. CASE NOTE  (private lawyer notes, client cannot see)
# ─────────────────────────────────────────────
class CaseNote(models.Model):

    case              = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='notes')
    added_by          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    content           = models.TextField()
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note on {self.case.case_title} [{self.created_at.date()}]"


# ─────────────────────────────────────────────
# 6. VAKALATNAMA  (client authorization to lawyer)
# ─────────────────────────────────────────────
class Vakalatnama(models.Model):

    case              = models.OneToOneField(Case, on_delete=models.CASCADE, related_name='vakalatnama')
    client_name       = models.CharField(max_length=100)
    client_address    = models.TextField()
    lawyer_name       = models.CharField(max_length=100)
    court_name        = models.CharField(max_length=150)
    powers_granted    = models.TextField(default='To appear, plead, and act on my behalf in all proceedings related to the above case.')
    client_signature  = models.CharField(max_length=100, blank=True, help_text='Client full name as digital signature')
    signed_date       = models.DateField(blank=True, null=True)
    is_acknowledged   = models.BooleanField(default=False, help_text='Client acknowledged the vakalatnama')
    created_at        = models.DateTimeField(auto_now_add=True)
    lawyer_signature   = models.CharField(max_length=200, blank=True)
    lawyer_signed_date = models.DateField(null=True, blank=True)
    is_lawyer_signed   = models.BooleanField(default=False)

    def __str__(self):
        return f"Vakalatnama | {self.case.case_title}"


# ─────────────────────────────────────────────
# 7. REVIEW  (client reviews lawyer after case)
# ─────────────────────────────────────────────
class Review(models.Model):

    RATING_CHOICES = [(i, str(i)) for i in range(1, 6)]

    client            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews_given')
    lawyer            = models.ForeignKey(LawyerProfile, on_delete=models.CASCADE, related_name='reviews')
    case              = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='reviews', null=True, blank=True)
    rating            = models.IntegerField(choices=RATING_CHOICES)
    comment           = models.TextField(blank=True)
    created_at        = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('client', 'lawyer')   # one review per client per lawyer

    def __str__(self):
        return f"Review: {self.client} → {self.lawyer.full_name} ({self.rating}★)"


# ─────────────────────────────────────────────
# 8. MESSAGE  (client ↔ lawyer direct messaging)
# ─────────────────────────────────────────────
class Message(models.Model):

    sender            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    receiver          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages')
    case              = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    content           = models.TextField()
    is_read           = models.BooleanField(default=False)
    sent_at           = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sent_at']

    def __str__(self):
        return f"Msg: {self.sender} → {self.receiver} [{self.sent_at.strftime('%d %b %Y %H:%M')}]"

class ChatMessage(models.Model):
    FILE_TYPE_CHOICES = [
        ('text',  'Text'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
    ]

    case       = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='chats')
    sender     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_chats')
    content    = models.TextField(blank=True)
    attachment = models.FileField(upload_to='chat_files/', blank=True, null=True)
    file_type  = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES, default='text')
    sent_at    = models.DateTimeField(auto_now_add=True)
    is_read    = models.BooleanField(default=False)

    class Meta:
        ordering = ['sent_at']

    def __str__(self):
        return f"{self.sender.username} → Case {self.case.id} at {self.sent_at:%H:%M}"

    @property
    def is_image(self):
        return self.file_type == 'image'

    @property
    def is_video(self):
        return self.file_type == 'video'

    @property
    def is_audio(self):
        return self.file_type == 'audio'

class Notification(models.Model):
    """
    Stores in-app notifications for clients.
    Auto-created by:
      • accept_appointment view  → 'appointment_accepted'
      • reject_appointment view  → 'appointment_rejected'
      • send_chat_message view   → 'new_chat' (sent to client only)
      • add_hearing view         → 'hearing_update'
    """
    TYPE_CHOICES = [
        ('appointment_accepted', 'Appointment Accepted'),
        ('appointment_rejected', 'Appointment Rejected'),
        ('new_chat',             'New Chat Message'),
        ('hearing_update',       'Hearing Updated'),
        ('case_update',          'Case Updated'),
    ]

    user       = models.ForeignKey(
                     settings.AUTH_USER_MODEL,
                     on_delete=models.CASCADE,
                     related_name='notifications'
                 )
    notif_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title      = models.CharField(max_length=200)
    message    = models.TextField(blank=True)
    link       = models.CharField(max_length=300, blank=True, help_text='URL to redirect on click')
    is_read    = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.notif_type}] {self.user.username}: {self.title}"


# ─────────────────────────────────────────────────────────────────────────────
# HELPER — import and call this wherever you need to fire a notification
# ─────────────────────────────────────────────────────────────────────────────
# Example usage inside a view:
#
#   from lawyers.models import Notification
#
#   Notification.objects.create(
#       user       = appointment.client,
#       notif_type = 'appointment_accepted',
#       title      = f'Your appointment with Adv. {appointment.lawyer.full_name} was accepted!',
#       link       = f'/lawyers/client/case/{case.pk}/',
#   )
# ─────────────────────────────────────────────────────────────────────────────
