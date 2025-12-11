# facebook_agent/models.py

from django.db import models
from django.contrib.auth.models import User
from apps.models import SocialPage

# ==============================================================================
# USER-LEVEL SETTINGS AND INFORMATION
# Models linked directly to a User account.
# ==============================================================================

class BusinessInfo(models.Model):
    """
    Stores business information for the AI context on a per-page basis.
    """
    # MODIFIED: Changed from User to SocialPage
    page = models.OneToOneField(
        SocialPage, 
        on_delete=models.CASCADE, 
        related_name='business_info',
        help_text="The social page this business information belongs to."
    )
    name = models.CharField(max_length=255, help_text="Name of your business or page.")
    description = models.TextField(
        help_text="Describe your business, services, values, and any information relevant for the AI."
    )
    language = models.CharField(max_length=10, default='fr', help_text="Default language for the AI's communication.")

    def __str__(self):
        # MODIFIED: To show the page name
        return f"Business Info for {self.page.name}"

class ResponseTemplate(models.Model):
    """Response templates for a specific page."""
    CATEGORY_CHOICES = [
        ('positive', 'Positive'),
        ('question', 'Question'),
        ('appointment', 'Rendez-vous'),
        ('purchase', 'Achat'),
        ('feedback', 'Feedback'),
        ('other', 'Autre'),
    ]
    
    # ADD THIS FIELD - Link to SocialPage
    page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='response_templates', null=True, blank=True)
    
    # Keep user field for backward compatibility (will be deprecated)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='response_templates', null=True, blank=True)
    
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    label = models.CharField(max_length=100)
    message_template = models.TextField()
    cta_url = models.URLField(max_length=200, blank=True, null=True)
    active = models.BooleanField(default=True)
    cta_form_url = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        page_name = self.page.name if self.page else "No Page"
        return f"[{self.category}] {self.label} for {page_name}"
    
class UploadedProgram(models.Model):
    """
    Represents a program of events uploaded by a user.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_programs')
    file_name = models.CharField(max_length=255)
    file_url = models.URLField(max_length=500, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.file_name} (by {self.user.username})"

# ==============================================================================
# PAGE-SPECIFIC DATA MODELS
# Models linked to a specific SocialPage, which is in turn linked to a User.
# ==============================================================================

class FacebookComment(models.Model):
    """A Facebook comment belonging to a specific social page."""
    SENTIMENT_CHOICES = [('positive', 'Positif'), ('neutral', 'Neutre'), ('negative', 'Négatif')]
    INTENT_CHOICES = [('question', 'Question'), ('appointment', 'Rendez-vous'), ('purchase', 'Achat'), ('feedback', 'Feedback'), ('other', 'Autre')]
    URGENCY_CHOICES = [('high', 'Haute'), ('medium', 'Moyenne'), ('low', 'Faible')]

    # ADD THIS FIELD - Link to SocialPage
    page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='comments', null=True, blank=True)
    
    comment_id = models.CharField(max_length=255, unique=True)
    post_id = models.CharField(max_length=255)
    message = models.TextField()
    author_name = models.CharField(max_length=255)
    published_at = models.DateTimeField()
    sentiment = models.CharField(max_length=10, choices=SENTIMENT_CHOICES, blank=True, null=True)
    intent = models.CharField(max_length=20, choices=INTENT_CHOICES, blank=True, null=True)
    urgency = models.CharField(max_length=10, choices=URGENCY_CHOICES, blank=True, null=True)
    responded = models.BooleanField(default=False)
    response_text = models.TextField(blank=True, null=True)
    processed = models.BooleanField(default=False)

    def __str__(self):
        return f"Comment from {self.author_name}"

class MessengerMessage(models.Model):
    """A Messenger message received by a specific social page."""
    
    # ADD THIS FIELD - Link to SocialPage
    page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    
    sender_id = models.CharField(max_length=255)
    sender_name = models.CharField(max_length=255, blank=True, null=True)
    message = models.TextField()
    created_at = models.DateTimeField()
    sentiment = models.CharField(max_length=10, choices=FacebookComment.SENTIMENT_CHOICES, blank=True, null=True)
    intent = models.CharField(max_length=20, choices=FacebookComment.INTENT_CHOICES, blank=True, null=True)
    urgency = models.CharField(max_length=10, choices=FacebookComment.URGENCY_CHOICES, blank=True, null=True)
    response_text = models.TextField(blank=True, null=True)
    responded = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Message from {self.sender_name or self.sender_id}"

class PostPlan(models.Model):
    """
    A content plan for a specific social page.
    """
    # social_page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='post_plans')
    user_info = models.TextField(help_text="Information about the user's service/company for this plan.")
    post_per_day = models.IntegerField(default=1, help_text="Number of posts to generate per day.")
    start_date = models.DateField(help_text="Start date for the posting calendar.")
    end_date = models.DateField(help_text="End date for the posting calendar.")
    include_weekends = models.BooleanField(default=True, help_text="Include Saturdays and Sundays in the plan.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Plan from {self.start_date} to {self.end_date}"

class PostIdea(models.Model):
    """
    An individual post idea within a PostPlan.
    """
    PLAN_STATUS_CHOICES = [('draft', 'Brouillon'), ('pending', 'En attente'), ('accepted', 'Accepté'), ('published', 'Publié'), ('failed', 'Échoué'), ('suspended', 'Suspendu'), ('modified', 'Modifié')]

    plan = models.ForeignKey(PostPlan, on_delete=models.CASCADE, related_name='ideas')
    day = models.DateField()
    post_number = models.IntegerField(help_text="Post number for the given day (e.g., 1, 2).")
    idea = models.CharField(max_length=255, help_text="AI-generated post idea (title).")
    content = models.TextField(blank=True, null=True, help_text="AI-generated post content.")
    image_url = models.URLField(max_length=200, blank=True, null=True, help_text="URL of the image for the post.")
    status = models.CharField(max_length=20, default='pending', choices=PLAN_STATUS_CHOICES)
    published_at = models.DateTimeField(blank=True, null=True, help_text="Actual publication date and time.")
    publish_time = models.TimeField(blank=True, null=True, help_text="Chosen publication time.")
    
    class Meta:
        unique_together = ('plan', 'day', 'post_number')
        ordering = ['day', 'post_number']

    def __str__(self):
        return f"Post Idea {self.post_number} for {self.day} ({self.status})"

class ContactFormSubmission(models.Model):
    """
    A form submission captured from a public form, linked to a SocialPage.
    """
    FORM_CHOICES = [('appointment', 'Rendez-vous'), ('question', 'Question'), ('feedback', 'Feedback'), ('purchase', 'Achat')]
    
    # social_page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='submissions')
    form_type = models.CharField(max_length=20, choices=FORM_CHOICES)
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    message = models.TextField(blank=True, null=True)
    rating = models.IntegerField(blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    date = models.DateField(blank=True, null=True)
    time = models.TimeField(blank=True, null=True)
    reminder_sent = models.BooleanField(default=False, help_text="Tracks if a reminder email has been sent.")

    def __str__(self):
        return f"Submission from {self.name}"

# ==============================================================================
# EVENT-SPECIFIC MODELS
# These models are organized around Events, which come from a user's UploadedProgram.
# ==============================================================================

class Event(models.Model):
    """
    An event extracted from an UploadedProgram.
    """
    uploaded_program = models.ForeignKey(UploadedProgram, on_delete=models.CASCADE, related_name='events')
    titre = models.CharField(max_length=255, help_text="Title of the event.")
    description = models.TextField(blank=True, null=True)
    date_debut = models.DateTimeField(blank=True, null=True)
    date_fin = models.DateTimeField(blank=True, null=True)
    horaires = models.JSONField(default=list, blank=True, null=True)
    lieu = models.CharField(max_length=255, blank=True, null=True)
    ville = models.CharField(max_length=100, blank=True, null=True)
    langue = models.CharField(max_length=20, default='fr', help_text="Language of the event.")
    type_activite = models.CharField(max_length=100, blank=True, null=True)
    recurrent = models.BooleanField(default=False)
    periodicite = models.CharField(max_length=100, blank=True, null=True)
    gratuit = models.BooleanField(blank=True, null=True)
    montant = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    devise = models.CharField(max_length=10, default='MAD')
    status_publication = models.CharField(max_length=50, default='non_validé')
    cta_link = models.URLField(max_length=500, blank=True, null=True)
    publication_reminders = models.JSONField(default=list, blank=True, null=True)
    configured = models.BooleanField(default=False, help_text="Indicates if the event publication plan is configured.")
    qr_code_path = models.CharField(max_length=255, blank=True, null=True, help_text="Relative path to the QR code image.")
    encoded_qr_code = models.CharField(max_length=255, blank=True, null=True, default='')
    class ConfirmationMethod(models.TextChoices):
        WHATSAPP = 'whatsapp', 'Whatsapp'
        EMAIL = 'email', 'Email'
        SMS = 'sms', 'SMS'
        NONE = 'none', 'Aucune'

    # 2. Utiliser la classe de choix dans le champ du modèle
    confirmation_method = models.CharField(
        max_length=20,
        choices=ConfirmationMethod.choices,
        default=ConfirmationMethod.NONE,
        help_text="Method for confirming presence."
    )
    generate_badge_on_inscription = models.BooleanField(
        default=False, 
        help_text="Generate a badge automatically upon successful inscription."
    )
    def __str__(self):
        return self.titre

class GalleryImage(models.Model):
    """
    Stores images in a gallery associated with a specific SocialPage.
    """
    page = models.ForeignKey(
        SocialPage, 
        on_delete=models.CASCADE, 
        related_name='gallery_images', 
        null=True, 
        blank=True
    )
    
    image = models.ImageField(upload_to='gallery_images/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Image de Galerie'
        verbose_name_plural = 'Images de Galerie'

    def __str__(self):
        return f"Image {self.id} for Page {self.page.name if self.page else 'Unassigned'}"
    
    @property
    def name(self):
        """Returns the filename of the image"""
        import os
        return os.path.basename(self.image.name) if self.image else f"Image {self.id}"
class EventPost(models.Model):
    """
    A generated social media post for a specific Event, to be published on a SocialPage.
    """
    STATUS_CHOICES = [('draft', 'Brouillon'), ('pending', 'En attente'), ('accepted', 'Accepté/Planifié'), ('published', 'Publié'), ('failed', 'Échoué')]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='posts')
    # social_page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='event_posts')
    reminder_day = models.CharField(max_length=20, help_text="Reminder key (e.g., J-30, DURING-D1-P1).") 
    title = models.CharField(max_length=255, help_text="AI-generated post title.")
    generated_content = models.TextField(blank=True, null=True, help_text="AI-generated post content.")
    publish_time = models.TimeField(help_text="Scheduled publication time.")
    publish_date = models.DateField(blank=True, null=True, help_text="Scheduled publication date.")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    facebook_post_id = models.CharField(max_length=255, blank=True, null=True)
    
    gallery_image = models.ForeignKey(GalleryImage, on_delete=models.SET_NULL, null=True, blank=True)
    local_image = models.ImageField(upload_to='event_post_images/', null=True, blank=True)
    
    media_file_path = models.CharField(
        max_length=500, 
        blank=True, 
        null=True, 
        help_text="Path to the AI-generated image or media file."
    )
    def get_image_url(self):
        if self.gallery_image: return self.gallery_image.image.url
        if self.local_image: return self.local_image.url
        return None

    def __str__(self):
        return f"Post '{self.reminder_day}' for '{self.event.titre}'"
    
    class Meta:
        unique_together = ('event', 'reminder_day')

class EventInscription(models.Model):
    """
    Model to store submissions for an event inscription form.
    """
    event = models.ForeignKey('Event', on_delete=models.CASCADE, related_name='inscriptions')
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    inscription_date = models.DateTimeField(auto_now_add=True)
    comments = models.TextField(blank=True, null=True)

    # --- ADDED FIELDS FOR DASHBOARD AND FORMS ---
    present = models.BooleanField(default=False, help_text="Confirms if the person has attended/confirmed their presence.")
    paid = models.BooleanField(default=False, help_text="Confirms if the payment has been made.")
    
    # --- NEWLY ADDED FIELDS TO MATCH THE FORM ---
    accept_conditions = models.BooleanField(
        default=False,
        help_text="Indicates if the user accepted the terms and conditions."
    )
    accept_commercial_emails = models.BooleanField(
        default=False,
        help_text="Indicates if the user opted-in to receive commercial emails."
    )
    # ---------------------------------------------
    
    badge_url = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="Relative path to the generated badge image.",
        default=''
    )

    def __str__(self):
        return f"Inscription de {self.full_name} pour {self.event.titre}"
    
class ScheduledPost(models.Model):
    """
    (Legacy Model) A simple, recurring weekly post schedule for a specific page.
    NOTE: This functionality is largely replaced by the more flexible PostPlan and PostIdea models.
    """

    DAY_CHOICES = [
        ('monday', 'Lundi'),
        ('tuesday', 'Mardi'),
        ('wednesday', 'Mercredi'),
        ('thursday', 'Jeudi'),
        ('friday', 'Vendredi'),
        ('saturday', 'Samedi'),
        ('sunday', 'Dimanche'),
    ]

    # NEW: Link to the specific social page this schedule belongs to.
    # social_page = models.ForeignKey(
    #     SocialPage, 
    #     on_delete=models.CASCADE, 
    #     related_name='scheduled_posts'
    # )

    post_idea = models.CharField(max_length=255, help_text="Subject or idea for the AI post")
    day_of_week = models.CharField(max_length=10, choices=DAY_CHOICES, help_text="Day of publication")
    status = models.CharField(max_length=20, default='scheduled', help_text="Post status (scheduled, published, failed)")
    post_text = models.TextField(blank=True, null=True, help_text="AI-generated post text")
    published_date = models.DateField(blank=True, null=True, help_text="Date the post was published")
    last_post_text = models.TextField(blank=True, null=True, help_text="Last generated and published post")
    last_published_date = models.DateField(blank=True, null=True)

    # class Meta:
    #     # A page can only have one scheduled post per day of the week.
    #     unique_together = ('day_of_week')

    def __str__(self):
        return f"Scheduled post for {self.get_day_of_week_display()}"
    

