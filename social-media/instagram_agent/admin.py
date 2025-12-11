# instagram_agent/admin.py

from django.contrib import admin
from .models import (
    BusinessInfo, ResponseTemplate, InstagramComment, InstagramMessage,
    ContactFormSubmission, PostPlan, PostIdea, GalleryImage,
    UploadedProgram, Event, EventPost, EventInscription
)

# --- Admin Customization Classes (Optional) ---

class InstagramCommentAdmin(admin.ModelAdmin):
    list_display = ('author_username', 'message_preview', 'published_at', 'social_page', 'intent', 'sentiment', 'urgency', 'responded', 'processed')
    list_filter = ('social_page', 'sentiment', 'intent', 'urgency', 'responded', 'processed', 'published_at')
    search_fields = ('message', 'author_username', 'comment_id', 'media_id')
    list_editable = ('responded',) # Allow quick toggling of 'responded' status
    readonly_fields = ('published_at', 'created_at', 'updated_at')

    def message_preview(self, obj):
        return (obj.message[:75] + '...') if len(obj.message) > 75 else obj.message
    message_preview.short_description = 'Message Preview'

class InstagramMessageAdmin(admin.ModelAdmin):
    list_display = ('sender_username_display', 'message_preview', 'received_at', 'social_page', 'intent', 'sentiment', 'urgency', 'responded', 'processed')
    list_filter = ('social_page', 'sentiment', 'intent', 'urgency', 'responded', 'processed', 'received_at')
    search_fields = ('message', 'sender_username', 'sender_id', 'thread_id')
    list_editable = ('responded',)
    readonly_fields = ('received_at', 'created_at', 'updated_at')

    def message_preview(self, obj):
        return (obj.message[:75] + '...') if len(obj.message) > 75 else obj.message
    message_preview.short_description = 'Message Preview'

    def sender_username_display(self, obj):
        return obj.sender_username or f"ID: {obj.sender_id}"
    sender_username_display.short_description = 'Sender'

class EventPostInline(admin.TabularInline): # Show posts directly within the Event admin page
    model = EventPost
    extra = 0 # Don't show empty forms by default
    fields = ('reminder_day', 'title', 'status', 'publish_date', 'publish_time')
    readonly_fields = ('reminder_day', 'title') # Typically generated, make readonly

class EventAdmin(admin.ModelAdmin):
    list_display = ('titre', 'date_debut', 'lieu', 'ville', 'status_publication', 'uploaded_program')
    list_filter = ('status_publication', 'ville', 'uploaded_program__user')
    search_fields = ('titre', 'description', 'lieu', 'ville')
    inlines = [EventPostInline] # Show related posts

class EventInscriptionAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'event', 'inscription_date', 'is_present', 'is_paid')
    list_filter = ('event', 'is_present', 'is_paid', 'inscription_date')
    search_fields = ('full_name', 'email', 'event__titre')
    list_editable = ('is_present', 'is_paid')

class UploadedProgramAdmin(admin.ModelAdmin):
    list_display = ('file_name', 'user', 'uploaded_at', 'processed', 'period', 'has_error')
    list_filter = ('processed', 'user', 'uploaded_at')
    search_fields = ('file_name', 'user__username')
    readonly_fields = ('uploaded_at', 'file_name', 'file_size')

    def has_error(self, obj):
        return bool(obj.error_message)
    has_error.boolean = True
    has_error.short_description = 'Error?'

class GalleryImageAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'uploaded_at', 'image_preview')
    list_filter = ('user', 'uploaded_at')
    search_fields = ('name',)
    readonly_fields = ('uploaded_at', 'image_preview')

    def image_preview(self, obj):
        from django.utils.html import format_html
        if obj.image:
            return format_html('<img src="{}" style="max-height: 50px; max-width: 100px;" />', obj.image.url)
        return "(No image)"
    image_preview.short_description = 'Preview'


# --- Register Models ---

# User/Shared settings
admin.site.register(BusinessInfo)
admin.site.register(ResponseTemplate)
admin.site.register(ContactFormSubmission)
# admin.site.register(ScheduledPost) # Register if keeping the old system

# Instagram Specific
admin.site.register(InstagramComment, InstagramCommentAdmin)
admin.site.register(InstagramMessage, InstagramMessageAdmin)

# Post Planning
# admin.site.register(PostPlan) # Register if needed
admin.site.register(PostIdea)

# Gallery
admin.site.register(GalleryImage, GalleryImageAdmin)

# Event Program Extraction
admin.site.register(UploadedProgram, UploadedProgramAdmin)
admin.site.register(Event, EventAdmin)
admin.site.register(EventPost)
admin.site.register(EventInscription, EventInscriptionAdmin)
