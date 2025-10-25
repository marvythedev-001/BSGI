"""Core app models: volunteers, days, contacts, missions and donation/payment records.

This module defines:
- VolunteerTypeModel, DaysModel, VolunteerModel: structures for volunteer signup and availability.
- ContactModel: simple contact form storage.
- MissionModel: causes/missions users can donate to.
- DonationPaymentModel: donor records; amounts stored in kobo (integer).
- OngoingDonationPaymentModel: one-to-one tracking of an in-progress payment and verification state.

Notes:
- DonationPaymentModel.amount stores integer kobo values (e.g., ₦1,000 -> 100000).
- OngoingDonationPaymentModel is used to ensure idempotent verification and prevent duplicate payment objects.
"""

import uuid
from django.db import models
from django.core.validators import MinValueValidator

class VolunteerTypeModel(models.Model):
    """
    Lookup table for volunteer roles/types.

    Fields:
    - name (str): Human-friendly short name of the volunteer role.

    Usage:
    - Referenced by VolunteerModel.volunteer_type (ForeignKey, RESTRICT).
    """
    name = models.CharField(max_length=30)
    
    def __str__(self):
        return self.name
    

class DaysModel(models.Model):
    """
    Represents days of the week used for volunteer availability.

    Fields:
    - name (str): Name of the day (e.g., "monday").

    Usage:
    - ManyToMany relation from VolunteerModel.availability.
    """
    name = models.CharField(max_length=20)
    
    def __str__(self):
        return self.name
    

class VolunteerModel(models.Model):
    """
    Stores volunteer sign-up submissions.

    Fields:
    - full_name (str)
    - volunteer_type (ForeignKey to VolunteerTypeModel)
    - phone (str)
    - email (EmailField)
    - subject, message (optional text fields)
    - availability (ManyToMany to DaysModel)

    Notes:
    - Availability uses DaysModel entries; prefer canonical day names when creating records.
    - No automatic email sending in this model; form/view layer handles notifications.
    """
    full_name = models.CharField(max_length=50)
    volunteer_type = models.ForeignKey(VolunteerTypeModel, on_delete=models.RESTRICT)
    phone = models.CharField(max_length=15)
    email = models.EmailField()
    subject = models.TextField(null=True, blank=True)
    message = models.TextField(null=True, blank=True)
    DAYS = (("monday", "MONDAY"), ("tuesday", "TUESDAY"), ("wednesday", "WEDNESDAY"), ("thursday", "THURSDAY"), ("friday", "FRIDAY"), ("saturday", "SATURDAY"), ("sunday", "SUNDAY"))
    availability = models.ManyToManyField(DaysModel)
    
    
class ContactModel(models.Model):
    """
    Stores messages submitted via a contact form.

    Fields:
    - first_name, last_name (str)
    - email (EmailField)
    - phone (str)
    - message (TextField)

    Usage:
    - Raw storage for contact requests; processing/notifications handled elsewhere.
    """
    first_name = models.CharField(max_length=20)
    last_name = models.CharField(max_length=20)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    subject = models.CharField(max_length=50)
    message = models.TextField()
    

class MissionModel(models.Model):
    """
    Represents a mission/cause users can donate to.

    Fields:
    - name (str)
    - description (optional text)

    Notes:
    - __str__ returns the uppercase mission name for display.
    """
    name = models.CharField(max_length=30)
    description = models.TextField(null=True, blank=True)
    
    def __str__(self):
        return self.name.upper()
    
    
class DonationPaymentModel(models.Model):
    """
    Donor/payment record created on donation form submission.

    Fields:
    - first_name, last_name, email: donor identity/contact
    - mission (ForeignKey to MissionModel): which cause the donation is for
    - reference (unique str): UUID-like unique token identifying the donation
    - amount (PositiveIntegerField): stored in kobo (integer). Example: ₦1,000 => 100000
      - validators ensure amount >= 1 (kobo)
    - created_at (DateTime): auto-populated on creation

    Notes:
    - Views/forms should convert decimal currency to kobo before saving (client code already does this).
    - reference default uses uuid.uuid4 (callable) to generate unique identifiers.
    """
    first_name = models.CharField(max_length=25)
    last_name = models.CharField(max_length=25)
    email = models.EmailField()
    mission = models.ForeignKey(MissionModel, on_delete=models.CASCADE)
    reference = models.CharField(max_length=100, unique=True, default=uuid.uuid4, editable=False)
    amount = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Amount in kobo (integer). Example: ₦1,000 => 100000")  # In Kobo (₦1000 = 100000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for {self.mission.name} by {self.first_name} {self.last_name}"
    

class OngoingDonationPaymentModel(models.Model):
    """
    One-to-one tracking record for an in-progress donation payment.

    Fields:
    - donation (OneToOneField to DonationPaymentModel): links to the original donation record
    - verified (bool): whether the payment has been verified (via webhook or server-side verify)
    - initiated_at (DateTime): when the ongoing record was created

    Purpose:
    - Prevents duplicate payment objects for the same donation.
    - Stores verification state separate from the immutable DonationPaymentModel.
    - Used by webhook and redirect handlers to mark payments as verified idempotently.
    """
    donation = models.OneToOneField(DonationPaymentModel, on_delete=models.CASCADE)
    verified = models.BooleanField(default=False)
    initiated_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Ongoing Payment: {self.donation.reference}"

