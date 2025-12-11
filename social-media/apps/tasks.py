import smtplib
from datetime import date, timedelta, datetime
from django.core.mail import send_mail
from django.conf import settings # Import Django's main settings

from facebook_agent.models import ContactFormSubmission
from .models import EmailSettings

def send_new_rdv_notification(submission_id):
    """
    Sends an email notification when a new appointment submission is created.
    """
    try:
        email_config = EmailSettings.objects.get(pk=1)
        submission = ContactFormSubmission.objects.get(pk=submission_id, form_type='appointment')

        # Do not send if the recipient email is not configured
        if not email_config.recipient_email:
            print("Recipient email not set. Skipping new appointment notification.")
            return

    except (EmailSettings.DoesNotExist, ContactFormSubmission.DoesNotExist):
        print(f"Email settings not configured or submission {submission_id} not found. Cannot send notification.")
        return

    appointment_datetime = datetime.combine(submission.date, submission.time)

    subject = f"New Appointment Confirmed: {submission.name}"
    message = f"""
    Hello,

    A new appointment has been scheduled with {submission.name}.

    Date and Time: {appointment_datetime.strftime('%A, %B %d, %Y at %I:%M %p')}
    Message: {submission.message or 'N/A'}

    This is an automated notification.
    """

    send_email_utility(
        subject,
        message,
        [email_config.recipient_email] # Pass the recipient email in a list
    )
    print(f"Sent new RDV notification for submission {submission_id}")

def send_daily_reminders():
    """
    Sends email reminders for all appointments scheduled for the next day.
    """
    try:
        email_config = EmailSettings.objects.get(pk=1)

        # Do not send if the recipient email is not configured
        if not email_config.recipient_email:
            print("Recipient email not set. Skipping daily reminders.")
            return

    except EmailSettings.DoesNotExist:
        print("Email settings not configured. Skipping daily reminders.")
        return

    tomorrow = date.today() + timedelta(days=2)

    submissions_for_tomorrow = ContactFormSubmission.objects.filter(
        form_type='appointment',
        date=tomorrow,
        reminder_sent=False
    )

    if not submissions_for_tomorrow.exists():
        print(f"No reminders to send for {tomorrow.strftime('%Y-%m-%d')}.")
        return

    print(f"Found {submissions_for_tomorrow.count()} appointments for tomorrow. Sending reminders...")

    for sub in submissions_for_tomorrow:
        appointment_datetime = datetime.combine(sub.date, sub.time)
        subject = f"Reminder: Appointment with {sub.name} tomorrow"
        message = f"""
        Hello,

        This is a reminder for your appointment scheduled for tomorrow:

        Client: {sub.name}
        Date and Time: {appointment_datetime.strftime('%A, %B %d, %Y at %I:%M %p')}
        Message: {sub.message or 'N/A'}

        This is an automated notification.
        """
        send_email_utility(
            subject,
            message,
            [email_config.recipient_email] # Pass the recipient email
        )
        sub.reminder_sent = True
        sub.save()

def send_email_utility(subject, message, recipient_list):
    """
    A helper function to send emails using the global Django settings.
    """
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL, # Sender's email from settings.py
            recipient_list,
            fail_silently=False,
        )
    except smtplib.SMTPException as e:
        print(f"Error sending email: {e}")