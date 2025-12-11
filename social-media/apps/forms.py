from django import forms
from .models import SocialPage, EmailSettings

class SocialPageForm(forms.ModelForm):
    class Meta:
        model = SocialPage
        fields = ['platform', 'name', 'page_id', 'access_token', 'app_id', 'app_secret']
        widgets = {
            'platform': forms.Select(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded'}),
            'name': forms.TextInput(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded'}),
            'page_id': forms.TextInput(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded'}),
            'access_token': forms.Textarea(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded', 'rows': 4}),
            'app_id': forms.TextInput(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded'}),
            'app_secret': forms.TextInput(attrs={'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded'}),
        }

class EmailSettingsForm(forms.ModelForm):
    class Meta:
        model = EmailSettings
        fields = ['recipient_email'] # Only include the recipient email field
        widgets = {
            'recipient_email': forms.EmailInput(attrs={
                'class': 'w-full p-2 bg-gray-700 border border-gray-600 rounded',
                'placeholder': 'your-email@example.com'
            }),
        }
        labels = {
            'recipient_email': 'Your Notification Email'
        }