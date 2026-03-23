from django.contrib import admin
from .models import LawyerProfile, Appointment, Case, HearingRecord, CaseNote, Vakalatnama, Review, Message


@admin.register(LawyerProfile)
class LawyerProfileAdmin(admin.ModelAdmin):
    list_display  = ('full_name', 'bar_council_id', 'specialization', 'city', 'state', 'is_verified', 'is_available', 'rating')
    list_filter   = ('is_verified', 'specialization', 'state')
    search_fields = ('full_name', 'bar_council_id', 'city')
    list_editable = ('is_verified',)   # ← tick directly from the list page


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display  = ('client', 'lawyer', 'visiting_date', 'status', 'created_at')
    list_filter   = ('status',)
    search_fields = ('client__username', 'lawyer__full_name')


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display  = ('case_title', 'client', 'lawyer', 'case_type', 'status', 'start_date', 'next_hearing_date')
    list_filter   = ('status', 'case_type')
    search_fields = ('case_title', 'case_number', 'client__username', 'lawyer__full_name')


@admin.register(HearingRecord)
class HearingRecordAdmin(admin.ModelAdmin):
    list_display  = ('case', 'hearing_date', 'next_hearing_date', 'court_fee', 'lawyer_fee')
    search_fields = ('case__case_title',)


@admin.register(CaseNote)
class CaseNoteAdmin(admin.ModelAdmin):
    list_display  = ('case', 'added_by', 'created_at')
    search_fields = ('case__case_title',)


@admin.register(Vakalatnama)
class VakalatnamaAdmin(admin.ModelAdmin):
    list_display  = ('case', 'client_name', 'lawyer_name', 'is_acknowledged', 'signed_date')
    search_fields = ('client_name', 'lawyer_name')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ('client', 'lawyer', 'rating', 'created_at')
    list_filter   = ('rating',)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display  = ('sender', 'receiver', 'case', 'is_read', 'sent_at')
    list_filter   = ('is_read',)
