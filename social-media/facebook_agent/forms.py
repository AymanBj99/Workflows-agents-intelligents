from django import forms
from .models import PostPlan, BusinessInfo, EventInscription
from django.contrib.auth.models import User
class PostPlanForm(forms.ModelForm):
    class Meta:
        model = PostPlan
        fields = ['user_info', 'post_per_day', 'start_date', 'end_date', 'include_weekends']
        widgets = {
            'user_info': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'post_per_day': forms.NumberInput(attrs={'class': 'form-control'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'include_weekends': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

class BusinessInfoForm(forms.ModelForm):
    """
    Form to manage business information.
    """
    class Meta:
        model = BusinessInfo
        # Include all the fields you want the user to edit
        fields = ['name', 'description', 'language']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Pâtisserie Délices'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Describe your services, values, target audience...'}),
            'language': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., fr, en, es'}),
        }
        labels = {
            'name': "Business or Page Name",
            'description': "Business Description",
            'language': "Communication Language (e.g., 'fr')",
        }
        
class EventInscriptionForm(forms.ModelForm):
    # Add a field for event_id, which we will treat as hidden, 
    # but include in the form for submission.
    event_id = forms.IntegerField(widget=forms.HiddenInput())

    class Meta:
        model = EventInscription
        fields = ['event_id', 'full_name', 'email', 'phone_number', 'comments', 'accept_conditions', 'accept_commercial_emails']
        
        # Customize labels (optional, but good for clarity)
        labels = {
            'full_name': "Nom Complet",
            'email': "Adresse Email",
            'phone_number': "Numéro de Téléphone",
            'comments': "Commentaires ou Questions",
            'accept_conditions': "J'accepte les conditions générales.",
            'accept_commercial_emails': "Je souhaite recevoir des communications par email.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Apply Bootstrap 'form-control' class to input fields
        for field_name in ['full_name', 'email', 'phone_number', 'comments']:
            self.fields[field_name].widget.attrs.update({
                'class': 'form-control',
            })
            
        # Customize placeholder for user guidance
        self.fields['full_name'].widget.attrs['placeholder'] = "Votre nom et prénom"
        self.fields['email'].widget.attrs['placeholder'] = "exemple@domaine.com"
        self.fields['phone_number'].widget.attrs['placeholder'] = "Optionnel"
        self.fields['comments'].widget.attrs['rows'] = 3
        
        # For Checkboxes, use the 'form-check-input' class
        self.fields['accept_conditions'].widget.attrs.update({'class': 'form-check-input'})
        self.fields['accept_commercial_emails'].widget.attrs.update({'class': 'form-check-input'})

    def clean_event_id(self):
        # We need to ensure event_id is not saved directly to the model instance 
        # (it's handled by the view attaching the Event foreign key).
        # We just return the value so it's available in form.cleaned_data.
        return self.cleaned_data.get('event_id')
    
class UserDetailsForm(forms.ModelForm):
    """
    A form for updating a user's first name, last name, and email.
    """
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }