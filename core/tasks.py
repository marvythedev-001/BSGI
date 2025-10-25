from background_task import background

from background_task import background
from django.utils.timezone import now
from .models import OngoingDonationPaymentModel

@background(schedule=10)
def delete_unverified_payment():
    print("Running delete_unverified_payment task...")
    payments = OngoingDonationPaymentModel.objects.filter(verified=False)
    for p in payments:
        if (now() - p.donation.created_at).total_seconds() > 300:  # 5 minutes = 300 seconds
            print(f"Deleting unverified payment with reference: {p.donation.reference}")
            p.donation.delete()
            p.delete()

delete_unverified_payment(repeat=600)
