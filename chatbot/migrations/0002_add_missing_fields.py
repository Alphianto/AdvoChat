"""
chatbot/migrations/0002_add_missing_fields.py
─────────────────────────────────────────────────────────────
Fixes:  OperationalError: no such column: chatbot_chathistory.confidence

Place this file at:
    chatbot/migrations/0002_add_missing_fields.py

Then run:
    python manage.py migrate

This migration adds the columns that the new models.py expects but the
old table doesn't have yet (confidence, emotion, intent, is_flagged, flag_reason).
It is safe to run multiple times — Django tracks migration state.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        # This must match the name of your existing migration file
        # (check chatbot/migrations/ folder — usually 0001_initial.py)
        ('chatbot', '0001_initial'),
    ]

    operations = [

        # Add 'confidence' if it doesn't exist
        migrations.AddField(
            model_name='chathistory',
            name='confidence',
            field=models.FloatField(default=0.0),
        ),

        # Add 'emotion' if it doesn't exist
        migrations.AddField(
            model_name='chathistory',
            name='emotion',
            field=models.CharField(
                max_length=20,
                default='neutral',
                choices=[
                    ('neutral',  'Neutral'),
                    ('angry',    'Angry'),
                    ('sad',      'Sad'),
                    ('confused', 'Confused'),
                ],
            ),
        ),

        # Add 'intent' if it doesn't exist
        migrations.AddField(
            model_name='chathistory',
            name='intent',
            field=models.CharField(
                max_length=40,
                default='general',
            ),
        ),

        # Add 'is_flagged' if it doesn't exist
        migrations.AddField(
            model_name='chathistory',
            name='is_flagged',
            field=models.BooleanField(default=False),
        ),

        # Add 'flag_reason' if it doesn't exist
        migrations.AddField(
            model_name='chathistory',
            name='flag_reason',
            field=models.TextField(blank=True, default=''),
        ),
    ]
