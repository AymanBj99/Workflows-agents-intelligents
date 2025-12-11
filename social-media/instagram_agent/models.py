# instagram_agent/models.py

from django.db import models
from django.contrib.auth.models import User
from apps.models import SocialPage  # Assuming SocialPage is in your 'apps' app

# ==============================================================================
# CORE SHARED MODELS (Agnostic to Platform, potentially moved to 'apps' later)
# ==============================================================================

class BusinessInfo(models.Model):
    """
    Stores business information for the AI context on a per-user basis.
    (Assuming one BusinessInfo per User for simplicity in this app)
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='ig_business_info', # Use related_name to avoid clashes
        help_text="The user this business information belongs to."
    )
    name = models.CharField(max_length=255, help_text="Name of your business or page.")
    description = models.TextField(
        help_text="Describe your business, services, values, and any information relevant for the AI."
    )
    language = models.CharField(max_length=10, default='fr', help_text="Default language for the AI's communication.")

    def __str__(self):
        return f"Instagram Business Info for {self.user.username}"

class ResponseTemplate(models.Model):
    """
    Stores response templates created by a user.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='ig_response_templates' # Use related_name to avoid clashes
    )
    CATEGORY_CHOICES = [
        ('positive', 'Positive'),
        ('question', 'Question'),
        ('appointment', 'Rendez-vous'),
        ('purchase', 'Achat'),
        ('feedback', 'Feedback'),
        ('other', 'Autre')
    ]
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    label = models.CharField(max_length=100)
    message_template = models.TextField()
    cta_url = models.URLField(max_length=200, blank=True, null=True)
    active = models.BooleanField(default=True)
    cta_form_url = models.CharField(max_length=255, blank=True, null=True) # URL for public forms

    def __str__(self):
        return f"IG Template [{self.category}] {self.label} by {self.user.username}"

class ContactFormSubmission(models.Model):
    """
    Stores submissions from public CTA forms (appointment, question, feedback).
    """
    FORM_CHOICES = [
        ('appointment', 'Rendez-vous'),
        ('question', 'Question'),
        ('feedback', 'Feedback'),
        ('purchase', 'Achat') # Added purchase intent
    ]
    # Link to the SocialPage if the form is specific to one page
    social_page = models.ForeignKey(
        SocialPage,
        on_delete=models.SET_NULL, # Keep submission even if page is deleted
        related_name='ig_form_submissions',
        limit_choices_to={'platform': 'instagram'},
        null=True, blank=True # Allow forms not tied to a specific page initially
    )
    form_type = models.CharField(max_length=20, choices=FORM_CHOICES)
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    message = models.TextField(blank=True, null=True, help_text="Used for questions or feedback comments")
    rating = models.IntegerField(blank=True, null=True, help_text="Rating for feedback forms (1-5)")
    appointment_date = models.DateField(blank=True, null=True, help_text="Desired date for appointments")
    appointment_time = models.TimeField(blank=True, null=True, help_text="Desired time for appointments")
    submitted_at = models.DateTimeField(auto_now_add=True)
    reminder_sent = models.BooleanField(default=False) # For appointment reminders

    class Meta:
        ordering = ['-submitted_at']
        # unique_together = ('appointment_date', 'appointment_time') # Reconsider this constraint globally

    def __str__(self):
        return f"IG Form: {self.name} ({self.get_form_type_display()}) on {self.social_page.name if self.social_page else 'N/A'}"


class ScheduledPost(models.Model):
    """
    DEPRECATED: Old system based on day of week.
    Kept for reference but should ideally be removed if not used.
    """
    social_page = models.ForeignKey(
        SocialPage,
        on_delete=models.CASCADE,
        related_name='ig_scheduled_posts',
        limit_choices_to={'platform': 'instagram'}
    )
    DAY_CHOICES = [
        ('monday', 'Lundi'), ('tuesday', 'Mardi'), ('wednesday', 'Mercredi'),
        ('thursday', 'Jeudi'), ('friday', 'Vendredi'), ('saturday', 'Samedi'),
        ('sunday', 'Dimanche'),
    ]
    post_idea = models.CharField(max_length=255, help_text="Subject or idea for the AI post")
    day_of_week = models.CharField(max_length=10, choices=DAY_CHOICES, help_text="Day of publication")
    status = models.CharField(max_length=20, default='scheduled', help_text="Post status (scheduled, published, failed)")
    post_text = models.TextField(blank=True, null=True, help_text="AI-generated post text")
    published_date = models.DateField(blank=True, null=True, help_text="Date the post was published")
    last_post_text = models.TextField(blank=True, null=True, help_text="Last generated and published post")
    last_published_date = models.DateField(blank=True, null=True, help_text="Date of the last publication")

    class Meta:
        unique_together = ('social_page', 'day_of_week') # Ensure one schedule per day per page

    def __str__(self):
        return f"IG Schedule for {self.get_day_of_week_display()} on {self.social_page.name}"


# ==============================================================================
# MODERN POST PLANNING MODELS (Based on Calendar)
# ==============================================================================

class PostPlan(models.Model):
    """
    Represents a plan for generating Instagram posts over a date range.
    """
    social_page = models.ForeignKey(
        SocialPage,
        on_delete=models.CASCADE,
        related_name='ig_post_plans',
        limit_choices_to={'platform': 'instagram'}
    )
    user_info = models.TextField(help_text="Information about the business/page for AI context during generation.")
    post_per_day = models.IntegerField(default=1)
    start_date = models.DateField()
    end_date = models.DateField()
    include_weekends = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"IG Post Plan for {self.social_page.name} ({self.start_date} to {self.end_date})"

class PostIdea(models.Model):
    """
    Stores a single generated Instagram post idea linked to a PostPlan.
    """
    plan = models.ForeignKey(PostPlan, on_delete=models.CASCADE, related_name='ig_ideas')
    day = models.DateField()
    post_number = models.IntegerField(help_text="Order of the post within the day (e.g., 1st, 2nd)")
    idea = models.TextField(help_text="Initial idea generated by AI.")
    content = models.TextField(blank=True, null=True, help_text="Final post content after potential edits.")
    image_url = models.URLField(max_length=500, blank=True, null=True, help_text="URL of the generated or selected image.")
    # Added gallery image link
    gallery_image = models.ForeignKey('GalleryImage', on_delete=models.SET_NULL, null=True, blank=True, related_name='ig_post_ideas')
    local_image = models.ImageField(upload_to='post_images/', null=True, blank=True, help_text="Locally uploaded image overriding gallery/generated.")

    STATUS_CHOICES = [
        ('pending', 'Pending'),      # Initial state after generation
        ('accepted', 'Accepted'),    # Approved, ready for scheduling/publishing
        ('published', 'Published'),  # Successfully posted to Instagram
        ('failed', 'Failed'),        # Attempted publish but failed
        ('regenerated', 'Regenerated'), # User requested regeneration
        ('draft', 'Draft'),          # Saved but not yet approved
        ('archived', 'Archived'),    # Manually archived
    ]
    status = models.CharField(max_length=20, default='pending', choices=STATUS_CHOICES)
    published_at = models.DateTimeField(blank=True, null=True, help_text="Timestamp when published")
    publish_time = models.TimeField(blank=True, null=True, help_text="Scheduled time for publishing")

    class Meta:
        unique_together = ('plan', 'day', 'post_number')
        ordering = ['day', 'publish_time', 'post_number']

    def __str__(self):
        return f"IG Post Idea {self.post_number} for {self.day} ({self.status})"

    def get_image_url(self):
        """Returns the definitive image URL to use, prioritizing local, then gallery, then generated."""
        if self.local_image:
            return self.local_image.url
        elif self.gallery_image:
            return self.gallery_image.image.url
        elif self.image_url:
            return self.image_url
        return None # No image available


# ==============================================================================
# INSTAGRAM SPECIFIC INTERACTION MODELS
# ==============================================================================

class InstagramComment(models.Model):
    """
    Represents a comment received on an Instagram media item (post, reel, etc.).
    """
    social_page = models.ForeignKey(
        SocialPage,
        on_delete=models.CASCADE,
        related_name='instagram_comments',
        limit_choices_to={'platform': 'instagram'}
    )
    comment_id = models.CharField(max_length=255, unique=True, db_index=True)
    media_id = models.CharField(max_length=255, db_index=True, help_text="ID of the Instagram post/media")
    message = models.TextField()
    author_username = models.CharField(max_length=255, help_text="Username of the commenter")
    author_id = models.CharField(max_length=255, blank=True, null=True, help_text="Instagram User ID of the commenter")
    published_at = models.DateTimeField()

    # AI Analysis Fields (using choices from ResponseTemplate for consistency)
    SENTIMENT_CHOICES = [('positive', 'Positive'), ('neutral', 'Neutral'), ('negative', 'Negative')]
    INTENT_CHOICES = ResponseTemplate.CATEGORY_CHOICES
    URGENCY_CHOICES = [('high', 'High'), ('medium', 'Medium'), ('low', 'Low')]

    sentiment = models.CharField(max_length=10, choices=SENTIMENT_CHOICES, blank=True, null=True)
    intent = models.CharField(max_length=20, choices=INTENT_CHOICES, blank=True, null=True)
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, blank=True, null=True)

    # Tracking Fields
    responded = models.BooleanField(default=False)
    response_text = models.TextField(blank=True, null=True)
    processed = models.BooleanField(default=False, help_text="Has this comment been analyzed by AI?")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-published_at']

    def __str__(self):
        return f"IG Comment by {self.author_username} on media {self.media_id}"


class InstagramMessage(models.Model):
    """
    Represents a direct message (DM) received on Instagram.
    """
    social_page = models.ForeignKey(
        SocialPage,
        on_delete=models.CASCADE,
        related_name='instagram_messages',
        limit_choices_to={'platform': 'instagram'}
    )
    thread_id = models.CharField(max_length=255, db_index=True, help_text="Conversation thread ID")
    message_id = models.CharField(max_length=255, unique=True, db_index=True)
    sender_id = models.CharField(max_length=255, help_text="Instagram User ID of the sender")
    sender_username = models.CharField(max_length=255, blank=True, null=True)
    message = models.TextField()
    received_at = models.DateTimeField() # Renamed from created_at for clarity

    # AI Analysis Fields
    sentiment = models.CharField(max_length=10, choices=InstagramComment.SENTIMENT_CHOICES, blank=True, null=True)
    intent = models.CharField(max_length=20, choices=InstagramComment.INTENT_CHOICES, blank=True, null=True)
    urgency = models.CharField(max_length=10, choices=InstagramComment.URGENCY_CHOICES, blank=True, null=True)

    # Tracking Fields
    responded = models.BooleanField(default=False)
    response_text = models.TextField(blank=True, null=True)
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-received_at']

    def __str__(self):
        return f"IG DM from {self.sender_username or self.sender_id} in thread {self.thread_id}"


# ==============================================================================
# EVENT PROGRAM EXTRACTION MODELS (Copied from facebook_agent)
# ==============================================================================

class UploadedProgram(models.Model):
    """Stores information about uploaded program files."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ig_uploaded_programs')
    file = models.FileField(upload_to='programs/')
    file_name = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField(null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, null=True)
    period = models.CharField(max_length=100, blank=True, null=True, help_text="e.g., 'October 2025' or 'Summer Festival'")

    def __str__(self):
        status = "Processed" if self.processed else "Pending"
        if self.error_message: status = "Error"
        return f"{self.file_name} ({status}) by {self.user.username}"

class Event(models.Model):
    """Stores details of an event extracted from a program."""
    uploaded_program = models.ForeignKey(UploadedProgram, on_delete=models.CASCADE, related_name='ig_events')
    titre = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    date_debut = models.DateTimeField(null=True, blank=True)
    date_fin = models.DateTimeField(null=True, blank=True)
    horaires = models.JSONField(default=list, blank=True) # Store list of times/notes
    lieu = models.CharField(max_length=255, blank=True, null=True)
    ville = models.CharField(max_length=100, blank=True, null=True)
    langue = models.JSONField(default=list, blank=True) # Store list of languages
    type_activite = models.CharField(max_length=100, blank=True, null=True)
    recurrent = models.BooleanField(default=False)
    gratuit = models.BooleanField(null=True, blank=True)
    montant = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    devise = models.CharField(max_length=10, default='MAD', blank=True)
    periodicite = models.CharField(max_length=50, blank=True, null=True) # e.g., 'Weekly', 'Monthly'
    STATUS_CHOICES = [
        ('non_valide', 'Non Validé'),
        ('valide', 'Validé'),
        ('planifie', 'Planifié'), # Posts generated and scheduled
    ]
    status_publication = models.CharField(max_length=20, choices=STATUS_CHOICES, default='non_valide')
    cta_link = models.URLField(blank=True, null=True)
    # Store reminders as JSON list, e.g., ["J-30", "J-7", "J-1"]
    rappels = models.JSONField(default=list, blank=True)
    # Store associated document paths as JSON list
    documents = models.JSONField(default=list, blank=True)
    # Fields for QR Code generation
    qr_code_path = models.CharField(max_length=255, blank=True, null=True)
    encoded_qr_code = models.TextField(blank=True, null=True) # Base64 or URL encoded data
    # Fields for inscription form link
    inscription_link_uuid = models.UUIDField(null=True, blank=True, unique=True)
    inscription_link_url = models.URLField(blank=True, null=True)
    inscription_qr_code_path = models.CharField(max_length=255, blank=True, null=True)
    # New fields for confirmation method and badge generation
    CONFIRMATION_CHOICES = [
        ('email', 'Email'),
        ('whatsapp', 'Whatsapp'),
        ('sms', 'SMS'),
        ('none', 'Aucune'),
    ]
    confirmation_method = models.CharField(max_length=10, choices=CONFIRMATION_CHOICES, default='email')
    generate_badge_on_inscription = models.BooleanField(default=False, help_text="Generate a PDF badge when a user registers?")


    def __str__(self):
        return self.titre

class EventPost(models.Model):
    """Stores generated post content for a specific event reminder."""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='ig_posts')
    reminder_day = models.CharField(max_length=10) # e.g., "J-30", "J-1", "D-0", "D+1"
    title = models.CharField(max_length=255)
    generated_content = models.TextField()
    media_file_path = models.CharField(max_length=500, blank=True, null=True) # Path relative to STATIC_ROOT or Cloudinary URL
    gallery_image = models.ForeignKey('GalleryImage', on_delete=models.SET_NULL, null=True, blank=True, related_name='ig_event_posts')
    local_image = models.ImageField(upload_to='event_post_images/', null=True, blank=True)

    STATUS_CHOICES = [
        ('pending', 'Pending'),      # Generated, not yet approved
        ('accepted', 'Accepted'),    # Approved, ready for scheduling
        ('published', 'Published'),  # Posted successfully
        ('failed', 'Failed'),        # Posting failed
        ('draft', 'Draft'),          # Saved draft by user
        ('archived', 'Archived'),    # Manually archived
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    publish_date = models.DateField(null=True, blank=True)
    publish_time = models.TimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True) # Actual publication time
    post_id_on_platform = models.CharField(max_length=255, blank=True, null=True) # Store the FB/IG post ID

    class Meta:
        unique_together = ('event', 'reminder_day')
        ordering = ['publish_date', 'publish_time']

    def __str__(self):
        return f"{self.event.titre} - Post for {self.reminder_day} ({self.status})"

    def get_image_url(self):
        """Returns the definitive image URL to use."""
        if self.local_image:
            return self.local_image.url
        elif self.gallery_image:
            return self.gallery_image.image.url
        elif self.media_file_path:
            # Assume media_file_path could be a full URL or a relative static path
            if self.media_file_path.startswith(('http://', 'https://')):
                return self.media_file_path
            else:
                # Need to handle potential static file URL generation if needed
                # from django.templatetags.static import static
                # return static(self.media_file_path)
                # For simplicity, returning as is, assuming it might be handled elsewhere
                return self.media_file_path
        return None

class EventInscription(models.Model):
    """Stores registration data for an event."""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='ig_inscriptions')
    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True) # Make email unique per event? Maybe not globally.
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    comments = models.TextField(blank=True, null=True)
    inscription_date = models.DateTimeField(auto_now_add=True)
    is_present = models.BooleanField(default=False)
    is_paid = models.BooleanField(null=True, blank=True) # Null for free events, False/True for paid
    confirmation_token = models.UUIDField(null=True, blank=True, unique=True)
    confirmation_sent_at = models.DateTimeField(null=True, blank=True)
    badge_path = models.CharField(max_length=255, blank=True, null=True) # Path to generated PDF badge

    class Meta:
         unique_together = ('event', 'email') # Prevent duplicate registration per event
         ordering = ['-inscription_date']

    def __str__(self):
        return f"{self.full_name} registered for {self.event.titre}"


# ==============================================================================
# GALLERY MODEL (Shared/Agnostic)
# ==============================================================================

class GalleryImage(models.Model):
    """Stores images uploaded by the user for reuse in posts."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ig_gallery_images')
    name = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to='gallery/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.name:
            # Basic name generation from filename
            self.name = self.image.name.split('/')[-1]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name or f"Image {self.id}"
