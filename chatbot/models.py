from django.db   import models
from django.conf import settings


class ChatHistory(models.Model):

    INTENT_CHOICES = [
        ('fir',               'FIR / Police'),
        ('bail',              'Bail'),
        ('divorce',           'Divorce'),
        ('consumer',          'Consumer Rights'),
        ('property',          'Property'),
        ('domestic_violence', 'Domestic Violence'),
        ('cyber',             'Cyber Crime'),
        ('labour',            'Labour Law'),
        ('general',           'General'),
    ]

    EMOTION_CHOICES = [
        ('neutral',  'Neutral'),
        ('angry',    'Angry'),
        ('sad',      'Sad'),
        ('confused', 'Confused'),
    ]

    user         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete = models.CASCADE,
        related_name = 'chat_history',
    )
    user_message = models.TextField()
    bot_response = models.TextField()
    intent       = models.CharField(max_length=40, choices=INTENT_CHOICES, default='general')
    emotion      = models.CharField(max_length=20, choices=EMOTION_CHOICES, default='neutral')
    confidence   = models.FloatField(default=0.0)
    is_flagged   = models.BooleanField(default=False)
    flag_reason  = models.TextField(blank=True)
    timestamp    = models.DateTimeField(null=True, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name        = 'Chat History'
        verbose_name_plural = 'Chat History'

    def __str__(self):
        return f'{self.user.username} | {self.intent} | {self.created_at:%Y-%m-%d %H:%M}'
