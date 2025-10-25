from django.dispatch import receiver
from django.urls import reverse
from bsgi_website import settings
from core.models import ContactModel, DonationPaymentModel, VolunteerModel
from django.utils import timezone
from django.db.models.signals import post_migrate
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.db.models.signals import post_save


@receiver(post_save, sender=VolunteerModel)
def email_send_volunteer_entry(sender, instance, created, **kwargs):
    volunteer = instance
    if created:
        relative_url = reverse("homepage")
        url_data = f"{settings.SITE_DOMAIN}{relative_url}"
        
        subject = f"Thank You for Volunteering with Bright Stars Global Initiative!"
        from_email = settings.DEFAULT_FROM_EMAIL
        to_email = volunteer.email
        
        context = {
            'first_name': f"{volunteer.full_name}",
            'website_url': url_data
        }

        html_content = render_to_string('core/email/volunteer_entry_email.html', context)
        text_content = strip_tags(html_content)

        email = EmailMultiAlternatives(subject, text_content, from_email, [to_email])
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        
@receiver(post_save, sender=ContactModel)
def email_send_contact_reply(sender, instance, created, **kwargs):
    contact = instance
    if created:
        relative_url = reverse("homepage")
        url_data = f"{settings.SITE_DOMAIN}{relative_url}"
        
        subject = f"Thank You for Contacting Bright Stars Global Initiative!"
        from_email = settings.DEFAULT_FROM_EMAIL
        to_email = contact.email
        
        context = {
            'first_name': f"{contact.first_name}",
            'website_url': url_data
        }

        html_content = render_to_string('core/email/contact_reply.html', context)
        text_content = strip_tags(html_content)

        email = EmailMultiAlternatives(subject, text_content, from_email, [to_email])
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        
# @receiver(post_save, sender=DonationPaymentModel)
# def donation_reference_generator(sender, instance, created, **kwargs):
#     donation = instance
#     if created and not donation.reference:
#         donation.reference = 
    