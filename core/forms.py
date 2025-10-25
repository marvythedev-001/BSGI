from django import forms
from django.forms import EmailInput, ModelForm, NumberInput, TextInput, Textarea
from core.models import ContactModel, DonationPaymentModel, VolunteerModel

DAYS = [
    ('monday', 'MONDAY'),
    ('tuesday', 'TUESDAY'),
    ('wednesday', 'WEDNESDAY'),
    ('thursday', 'THURSDAY'),
    ('friday', 'FRIDAY'),
    ('saturday', 'SATURDAY'),
    ('sunday', 'SUNDAY')
]

class VolunteerForm(ModelForm):
    class Meta:
        model = VolunteerModel
        fields = '__all__'
        widgets = {
            "full_name": TextInput(attrs={"class": "form-control", "placeholder": "Full Name", "required": "required"}),
            "phone": TextInput(attrs={"class": "form-control", "placeholder": "Phone Number", "required": "required"}),
            "email": EmailInput(attrs={"class": "form-control", "placeholder": "Email Address", "required": "required", "type": "email"}),
            "message": Textarea(attrs={"class": "form-control", "placeholder": "Write a short message...", "rows": "3"}),
            "volunteer_type": forms.Select(attrs={"class": "form-control", "required": "required", "help_text": "---SELECT A VOLUNTEER TYPE---"}),
            "subject": TextInput(attrs={"class": "form-control", "placeholder": "Subject"}),
            "availability": forms.CheckboxSelectMultiple(attrs={
                "class": "checkboxAvailability",
                # "style": "height: 10px; border-radius: 7px; border-type: solid; border-color: red;"
            }),
        }
        
    def clean(self):
        cleaned_data = super().clean()
        phone = cleaned_data.get("phone")
        email = cleaned_data.get("email")
        try:
            volunteers = VolunteerModel.objects.filter(phone=phone)
            if self.instance.pk:
                volunteers.exclude(pk=self.instance.pk)
            if volunteers.exists():
                raise forms.ValidationError("Volunteer With Phone Number Already Exists.")
            
            volunteers = VolunteerModel.objects.filter(email=email)
            if self.instance.pk:
                volunteers.exclude(pk=self.instance.pk)
            if volunteers.exists():
                raise forms.ValidationError("Volunteer With Email Already Exists.")
            
        except VolunteerModel.DoesNotExist:
            pass

        return cleaned_data
    
    
class DonationForm(ModelForm):
    class Meta:
        model = DonationPaymentModel
        fields = '__all__'
        widgets = {
            "first_name": TextInput(attrs={"class": "form-control", "placeholder": "First Name", "required": "required"}),
            "last_name": TextInput(attrs={"class": "form-control", "placeholder": "Last Name", "required": "required"}),
            "email": EmailInput(attrs={"class": "form-control", "placeholder": "Email Address", "required": "required", "type": "email"}),
            "mission": forms.Select(attrs={"class": "form-control", "required": "required", "help_text": "---SELECT A MISSION TO DONATE TO---"}),
            "amount": NumberInput(attrs={"class": "form-control", "placeholder": "Donation Amount", "required": "required"}),
        }
        
        
class ContactForm(ModelForm):
    class Meta:
        model = ContactModel
        fields = '__all__'
        widgets = {
            "first_name": TextInput(attrs={"class": "form-control", "id":"first_name", "placeholder": "First Name", "required": "required"}),
            "last_name": TextInput(attrs={"class": "form-control", "id":"last_name", "placeholder": "Last Name", "required": "required"}),
            "email": EmailInput(attrs={"class": "form-control", "id":"email", "placeholder": "Email Address", "required": "required", "type": "email"}),
            "phone": TextInput(attrs={"class": "form-control", "id":"phone", "placeholder": "Phone Number", "required": "required"}),
            "subject": TextInput(attrs={"class": "form-control", "id":"subject", "placeholder": "Subject", "required": "required"}),
            "message": Textarea(attrs={"class": "form-control", "id":"message", "placeholder": "Write a short message...", "rows": "3", "required": "required"}),
        }