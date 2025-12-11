# models.py
from django.db import models
from django.contrib.auth.models import User # <-- NEW IMPORT

class SocialPage(models.Model):
    PLATFORM_CHOICES = [
        ('facebook', 'Facebook'),
        ('instagram', 'Instagram'),
    ]
    
    # NEW: Link to the User model
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='social_pages') # <-- NEW FIELD
    
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    name = models.CharField(max_length=100, help_text="A custom name for this page (e.g., 'My Business Page').")
    page_id = models.CharField(max_length=255, help_text="The Page ID from the social platform.")
    access_token = models.TextField(help_text="The long-lived Access Token for this page.")
    app_id = models.CharField(max_length=255, blank=True, null=True, help_text="The App ID, if applicable.")
    app_secret = models.CharField(max_length=255, blank=True, null=True, help_text="The App Secret, if applicable.")

    def __str__(self):
        return f"{self.name} ({self.get_platform_display()}) by {self.user.username}" # <-- UPDATED

    def members(self):
        # Return queryset of users who are members of this page
        return User.objects.filter(pagemembership__page=self)

    def get_user_role(self, user):
        try:
            # use the related_name 'memberships' for the PageMembership relation
            return self.memberships.get(user=user).role
        except Exception:
            return None

    def log_action(self, user, action, details=None):
        # Convenience wrapper to create activity logs
        ActivityLog.objects.create(page=self, user=user, action=action, details=details or "")

class EmailSettings(models.Model):
    """
    Stores the recipient's email address for notifications.
    This is now linked to a User, making it a per-user setting.
    """
    # Temporarily remove primary_key=True
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='email_settings',
        null=True,  # Temporarily nullable
        blank=True
    )
    
    recipient_email = models.EmailField(
        help_text="Email address to receive notifications.",
        blank=True,
        null=True
    )

    def __str__(self):
        return f"Notification recipient for {self.user.username if self.user else 'Unknown'}: {self.recipient_email or 'Not Set'}"


class PageMembership(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        # removed 'validator' role — only admin, creator, viewer remain
        ('creator', 'Creator'),
        ('viewer', 'Viewer'),
    ]

    page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='page_memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='viewer')
    # Fast boolean flag to mark a membership as a viewer (helps template checks and queries)
    is_viewer = models.BooleanField(default=True, help_text="True when membership role is 'viewer'")

    def save(self, *args, **kwargs):
        # Keep is_viewer in sync with role unless explicitly set to something else
        if self.role == 'viewer':
            self.is_viewer = True
        else:
            # if role changed to non-viewer, ensure flag is False unless explicitly set
            if self.is_viewer:
                self.is_viewer = False
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ('page', 'user')

    def __str__(self):
        return f"{self.user.username} as {self.role} on {self.page.name}"


class ActivityLog(models.Model):
    page = models.ForeignKey(SocialPage, on_delete=models.CASCADE, related_name='activity_logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=255)
    details = models.TextField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.timestamp}] {self.user} - {self.action} on {self.page}"