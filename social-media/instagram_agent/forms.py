# instagram_agent/forms.py

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    BusinessInfo, ResponseTemplate, EventInscription, UploadedProgram,
    PostPlan # If you need a form for PostPlan (less likely needed directly)
)

class BusinessInfoForm(forms.ModelForm):
    """Form for updating the user's Business Information."""
    LANGUAGE_CHOICES = [
        ('fr', 'Français'),
        ('en', 'English'),
        ('es', 'Español'),
        ('ar', 'العربية'),
        # Add more languages as needed
    ]
    language = forms.ChoiceField(
        choices=LANGUAGE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}) # Use form-select for Bootstrap
    )

    class Meta:
        model = BusinessInfo
        fields = ['name', 'description', 'language']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control form-control-lg', # Bootstrap classes
                'placeholder': 'Nom de votre entreprise ou page'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 8,
                'placeholder': 'Décrivez votre activité, vos services, votre audience cible...'
            }),
        }
        help_texts = {
            'description': "L'IA utilisera cette description pour générer du contenu pertinent.",
        }

class ResponseTemplateForm(forms.ModelForm):
    """Form for creating and editing Response Templates."""
    class Meta:
        model = ResponseTemplate
        fields = ['category', 'label', 'message_template', 'cta_url', 'active']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Confirmation RDV'}),
            'message_template': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Votre message ici. Utilisez {username} pour le nom.'
            }),
            'cta_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://lien-optionnel.com'}),
            'active': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
        }
        help_texts = {
            'message_template': "Utilisez {username} pour insérer dynamiquement le nom de l'utilisateur.",
            'cta_url': "Optionnel: Lien à inclure dans la réponse.",
            'active': "Seuls les templates actifs sont utilisés par l'IA.",
        }

class EventInscriptionForm(forms.ModelForm):
    """Form used for public event registration."""
    # Add fields required by the public form that might not be directly on the model
    # (like accept_conditions, accept_commercial_emails if they aren't model fields)
    accept_conditions = forms.BooleanField(
        required=True,
        label="J'accepte les conditions générales d'utilisation.",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    accept_commercial_emails = forms.BooleanField(
        required=False, # Usually optional
        label="Je souhaite recevoir des communications commerciales par email.",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    # Hidden field to link submission to event (handled in the view)
    # event_id = forms.IntegerField(widget=forms.HiddenInput())

    class Meta:
        model = EventInscription
        fields = ['full_name', 'email', 'phone_number', 'comments'] # Fields shown to user
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Votre nom et prénom'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'exemple@domaine.com'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optionnel'}),
            'comments': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Commentaires ou questions (Optionnel)'}),
        }
        labels = {
            'full_name': "Nom Complet *",
            'email': "Adresse Email *",
            'phone_number': "Numéro de Téléphone",
            'comments': "Commentaires / Questions",
        }

    def clean_email(self):
        """Basic email validation."""
        email = self.cleaned_data.get('email')
        # Add more robust validation if needed
        return email

    # Add clean methods for other fields if necessary

class UploadedProgramForm(forms.ModelForm):
    """Form for uploading program files."""
    class Meta:
        model = UploadedProgram
        fields = ['file', 'period'] # User provides file and optional period name
        widgets = {
            'file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.jpg,.jpeg,.png'}), # Limit accepted types
            'period': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Festival Été 2025'}),
        }
        labels = {
            'file': "Fichier du programme *",
            'period': "Nom/Période du Programme (Optionnel)",
        }
        help_texts = {
            'file': "Formats supportés: PDF, JPG, PNG.",
        }

    def clean_file(self):
        """Validate uploaded file."""
        file = self.cleaned_data.get('file')
        if file:
            # Check file size (e.g., 10MB limit)
            if file.size > 10 * 1024 * 1024:
                raise ValidationError("Le fichier est trop volumineux (Max 10MB).")
            # Check file type (more robustly than just accept attribute)
            main, sub = file.content_type.split('/')
            if not (main == 'image' or main == 'application' and sub == 'pdf'):
                 raise ValidationError("Format de fichier non supporté. Utilisez PDF, JPG, ou PNG.")
        return file

# --- Potentially add PostPlanForm if needed ---
# class PostPlanForm(forms.ModelForm):
#     class Meta:
#         model = PostPlan
#         fields = ['social_page', 'user_info', 'post_per_day', 'start_date', 'end_date', 'include_weekends']
#         widgets = { ... } # Add widgets
