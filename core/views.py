import hmac
import hashlib
import json
import logging
from decimal import Decimal
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.contrib import messages
from django.urls import reverse
import requests
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from requests.exceptions import RequestException
from .tasks import delete_unverified_payment

from bsgi_website import settings
from core.forms import ContactForm, DonationForm, VolunteerForm
from core.models import DaysModel, DonationPaymentModel, MissionModel, OngoingDonationPaymentModel

logger = logging.getLogger(__name__)

# Create your views here.

def homepage_view(request):
    """
    Render the homepage.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse: Rendered homepage template.

    Side effects:
        None. This is a read-only view that simply renders a template.
    """

    data = {
        
    }
    return render(request, 'core/homepage.html', data)


def about_view(request):
    """
    Render the about page.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse: Rendered about template.

    Side effects:
        None.
    """

    data = {
        
    }
    return render(request, 'core/about.html', data)


def donate_view(request):
    """
    Display donation form and handle donation form submissions.

    If the incoming request is POST and the form is valid:
    - Convert submitted decimal amount to integer kobo (amount * 100) for storage.
    - Create a DonationPaymentModel record (amount stored in kobo) and
      initiate a payment via initiate_payment().

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse or HttpResponseRedirect:
            - On GET: rendered donation page.
            - On valid POST: redirect to payment provider initialization (via initiate_payment).
            - On invalid POST: redirect back to donate page with error messages.

    Side effects:
        Creates DonationPaymentModel instances and triggers payment initialization.
    """

    mission_list = MissionModel.objects.all()
    DonationPaymentModel.objects
    if request.method == 'POST':
        form = DonationForm(request.POST)
        if form.is_valid():
            amount_decimal = Decimal(form.cleaned_data.get('amount'))
            amount_kobo = int((amount_decimal * 100).quantize(Decimal('1')))
            donation_payment = form.save(commit=False)
            donation_payment.amount = amount_kobo  # store in kobo (integer)
            donation_payment.save()
            return initiate_payment(request, donation_payment.reference)
        else:
            for message in form.errors.values():
                messages.error(request, f"{message}")
                break
            return redirect(reverse('donate'))
    else:
        form = DonationForm()
    data = {
        'mission_list': mission_list,
        'form': form
    }
    return render(request, 'core/donate.html', data)


def initiate_payment(request, reference):
    """
    Initialize a Paystack payment for a DonationPaymentModel referenced by 'reference'.

    Behavior:
    - Lookup the DonationPaymentModel by reference; returns 404 if not found.
    - Stores amount in kobo and ensures a single OngoingDonationPaymentModel exists
      for the donation using an atomic transaction (to prevent duplicates).
    - Calls Paystack initialize endpoint and redirects the user to the authorization_url on success.

    Args:
        request (HttpRequest): Django request object (used to build callback URL).
        reference (str): Donation reference to initialize payment for.

    Returns:
        HttpResponseRedirect to payment provider authorization URL on success,
        HttpResponse with an appropriate status code on error (404, 400, 502, 500).

    Side effects:
        May create an OngoingDonationPaymentModel for the donation.
        Performs an outbound request to Paystack (network errors handled and logged).

    Notes:
        - Uses settings.PAYSTACK_SECRET_KEY and settings.PAYSTACK_INITIALIZE_URL.
        - Timeouts and JSON parsing errors are handled and logged.
    """

    try:
        donation_payment = DonationPaymentModel.objects.get(reference=reference)
    except DonationPaymentModel.DoesNotExist:
        logger.warning("initiate_payment: donation not found %s", reference)
        return HttpResponse("Donation reference not found", status=404)

    # donation_payment = DonationPaymentModel.objects.get(reference=reference)
    amount_kobo = int(donation_payment.amount)

    # Prevent duplicate payment objects for same entry
    try:
        with transaction.atomic():
            payment, created = OngoingDonationPaymentModel.objects.get_or_create(
                donation=donation_payment
            )

            if not created and payment.verified:
                return HttpResponse("Payment already verified.")
    except Exception as exc:
        logger.error("initiate_payment: unexpected error %s", exc)
        return HttpResponse("Unexpected error occurred", status=500)

    headers = {
        "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
        "Content-Type": "application/json",
    }

    data = {
        "email": donation_payment.email,
        "amount": amount_kobo,
        "reference": str(donation_payment.reference),
        # Use a dedicated redirect endpoint for browser redirects (GET).
        # Keep your webhook URL configured separately for server POSTs.
        "callback_url": request.build_absolute_uri(reverse("payment_redirect")),
    }

    try: 
        resp = requests.post(settings.PAYSTACK_INITIALIZE_URL, json=data, headers=headers, timeout=15)
        resp.raise_for_status()
        resp_json = resp.json()
    except requests.RequestException as exc:
        logger.exception("initiate_payment: network error initializing Paystack for %s: %s", reference, exc)
        return HttpResponse("Payment initialization failed", status=502)
    except ValueError:
        logger.exception("initiate_payment: invalid JSON from Paystack for %s", reference)
        return HttpResponse("Payment initialization failed", status=502)
    
    if resp_json.get("status") and resp_json.get("data", {}).get("authorization_url"):
        return redirect(resp_json["data"]["authorization_url"])
    logger.error("initiate_payment: Paystack init failed for %s: %s", reference, resp_json)
    return HttpResponse("Payment initialization failed", status=400)

    # if response.status_code == 200:
    #     payment_url = response.json()["data"]["authorization_url"]
    #     return redirect(payment_url)
    # else:
    #     return HttpResponse("Payment initialization failed", status=400)
    
    
@csrf_exempt
def paystack_callback_view(request):
    """
    Handle Paystack webhook callbacks (POST only).

    This endpoint is the authoritative source for payment verification:
    - Requires POST method and X-Paystack-Signature header.
    - Verifies HMAC-SHA512 signature using PAYSTACK_SECRET_KEY against raw request body.
    - Parses JSON payload and extracts 'reference', 'status', and 'amount'.
    - Uses a database transaction with select_for_update to fetch DonationPaymentModel and
      OngoingDonationPaymentModel, ensuring idempotent and atomic verification.
    - Marks the OngoingDonationPaymentModel as verified only if:
      status == 'success' and amount matches the stored donation amount (both in kobo).

    Args:
        request (HttpRequest): Django request object (raw body and headers are used).

    Returns:
        HttpResponse: "OK" with 200 on successful verification or appropriate error/status:
            - 405 Method Not Allowed if not POST
            - 400 Missing/Invalid signature or payload or verification failed
            - 404 Donation or ongoing payment not found
            - 500 Server error on unexpected exceptions

    Side effects:
        May set ongoing.verified = True and persist it to the database.
        Emits logs describing verification attempts and failures.

    Security:
        - CSRF exemption is intentional for webhook consumption; verification relies on HMAC signature.
        - Use hmac.compare_digest for timing-attack resistant comparison.
    """

    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)

    raw_body = request.body or b""
    signature = request.META.get("HTTP_X_PAYSTACK_SIGNATURE", "")

    if not signature:
        logger.warning("paystack_callback_view: missing signature header")
        return HttpResponse("Missing signature", status=400)

    computed = hmac.new(
        settings.PAYSTACK_SECRET_KEY.encode("utf-8"),
        raw_body,
        hashlib.sha512
    ).hexdigest()

    if not hmac.compare_digest(computed, signature):
        logger.warning("paystack_callback_view: invalid signature")
        return HttpResponse("Invalid signature", status=400)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except ValueError:
        logger.warning("paystack_callback_view: invalid json payload")
        return HttpResponse("Invalid payload", status=400)

    data = payload.get("data", {}) or {}
    reference = str(data.get("reference", "") or "")
    status = data.get("status")
    amount_from_paystack = int(data.get("amount", 0))  # Paystack sends amount in kobo

    if not reference:
        logger.warning("paystack_callback_view: webhook missing reference")
        return HttpResponse("Missing reference", status=400)

    try:
        with transaction.atomic():
            donation = DonationPaymentModel.objects.select_for_update().get(reference=reference)
            ongoing = OngoingDonationPaymentModel.objects.select_for_update().get(donation=donation)

            # idempotent: already verified
            if ongoing.verified:
                return HttpResponse("OK", status=200)

            # Accept only final 'success' and exact amount match
            if status == "success" and amount_from_paystack == int(donation.amount):
                ongoing.verified = True
                ongoing.save(update_fields=["verified"])
                logger.info("paystack_callback_view: payment verified for %s", reference)
                # enqueue notifications or ledger updates here (background)
                return HttpResponse("OK", status=200)

            logger.warning(
                "paystack_callback_view: verification failed for %s: status=%s, amount_paystack=%s, expected=%s",
                reference, status, amount_from_paystack, donation.amount
            )
            return HttpResponse("Verification failed", status=400)
    except DonationPaymentModel.DoesNotExist:
        logger.warning("paystack_callback_view: donation not found %s", reference)
        return HttpResponse("Donation not found", status=404)
    except OngoingDonationPaymentModel.DoesNotExist:
        logger.warning("paystack_callback_view: ongoing not found %s", reference)
        return HttpResponse("Ongoing payment not found", status=404)
    except Exception as exc:
        logger.exception("paystack_callback_view: unexpected error for %s: %s", reference, exc)
        return HttpResponse("Server error", status=500)


def volunteer_view(request):
    """
    Render and handle the volunteer sign-up form.

    Behavior:
    - On GET: render the volunteer page with an empty form and available days.
    - On POST: validate and save form; display success or error messages and redirect as needed.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse or HttpResponseRedirect:
            - On GET: rendered volunteer template.
            - On successful POST: rendered or redirected page with a success message.
            - On invalid POST: redirect back to volunteer page with error messages.

    Side effects:
        Creates VolunteerForm model instances on valid submissions and may send email (if configured elsewhere).
    """

    days = DaysModel.objects.all()
    if request.method == 'POST':
        form = VolunteerForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Your request has been received. Please check yor email!")
        else:
            for message in form.errors.values():
                messages.error(request, f"{message}")
                break
            return redirect(reverse('volunteer'))
    form = VolunteerForm()
    
    data = {
        'form': form,
        'days': days
    }
    return render(request, 'core/volunteer.html', data)


def volunteer_form_ajax(request):
    """
    Handle AJAX submission of the volunteer form and return JSON responses.

    Behavior:
    - Validates the VolunteerForm from POST data.
    - On success: saves the form and returns JSON with status 'success'.
    - On failure: returns JSON with status 'error' and form errors, HTTP 400.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        JsonResponse: JSON object describing success or validation errors.

    Side effects:
        Creates VolunteerForm instances on success.

    Notes:
        This view uses standard Django form validation and returns structured JSON suitable
        for client-side handling.
    """

    form = VolunteerForm(request.POST)
    if form.is_valid():
        form.save()
        return JsonResponse({
                'status': 'success',
                'message': 'Your request has been received. Please check yor email!'
            })
    else:
        messages.error(request, "There is a problem")
        return JsonResponse({
            'status': 'error',
            'errors': form.errors
        }, status=400)
    # return JsonResponse({'error': 'Invalid request'}, status=400)
    


def contact_view(request):
    """
    Render the contact page.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse: Rendered contact template.

    Side effects:
        None.
    """
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Your Message Has Been Received And Will Be Attended To!")
            return redirect(reverse("contact"))
        else:
            messages.error(request, "There Was An Error Processing Your Message!")
    else:
        form = ContactForm()
    data = {
        'form': form
    }
    return render(request, 'core/contact.html', data)


def footer_view(request):
    """
    Render the footer fragment/template.

    Args:
        request (HttpRequest): Django request object.

    Returns:
        HttpResponse: Rendered footer template fragment.

    Side effects:
        None.
    """

    data = {
        
    }
    return render(request, 'core/footer.html', data)


def paystack_redirect_view(request):
    """
    Handle browser redirect (GET) from Paystack after checkout.
    Performs server-side verification against Paystack verify endpoint and
    then applies the same idempotent verification/update to OngoingDonationPaymentModel.
    """
    if request.method != "GET":
        return HttpResponse("Method not allowed", status=405)

    # Paystack may send 'reference' or 'trxref' in querystring; prefer 'reference'
    reference = (request.GET.get("reference") or request.GET.get("trxref") or "").strip()
    if not reference:
        logger.warning("paystack_redirect_view: missing reference in querystring")
        return HttpResponse("Missing reference", status=400)

    verify_url = f"https://api.paystack.co/transaction/verify/{reference}"
    headers = {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"}

    try:
        resp = requests.get(verify_url, headers=headers, timeout=10)
        resp.raise_for_status()
        resp_json = resp.json()
    except requests.RequestException as exc:
        logger.exception("paystack_redirect_view: network error verifying %s: %s", reference, exc)
        return HttpResponse("Verification failed", status=502)
    except ValueError:
        logger.exception("paystack_redirect_view: invalid JSON from Paystack verifying %s", reference)
        return HttpResponse("Verification failed", status=502)

    paystack_status = resp_json.get("data", {}).get("status")
    paystack_amount = int(resp_json.get("data", {}).get("amount", 0))  # in kobo

    try:
        with transaction.atomic():
            donation = DonationPaymentModel.objects.select_for_update().get(reference=reference)
            ongoing = OngoingDonationPaymentModel.objects.select_for_update().get(donation=donation)

            if ongoing.verified:
                logger.info("paystack_redirect_view: already verified %s", reference)
                # Redirect to a user-facing success page or show a message
                return HttpResponse("Payment already verified", status=200)

            if paystack_status == "success" and paystack_amount == int(donation.amount):
                ongoing.verified = True
                ongoing.save(update_fields=["verified"])
                logger.info("paystack_redirect_view: verified via redirect for %s", reference)
                return HttpResponse("Payment successful", status=200)

            logger.warning(
                "paystack_redirect_view: verification mismatch for %s: status=%s, amount=%s, expected=%s",
                reference, paystack_status, paystack_amount, donation.amount
            )
            return HttpResponse("Verification failed", status=400)
    except DonationPaymentModel.DoesNotExist:
        logger.warning("paystack_redirect_view: donation not found %s", reference)
        return HttpResponse("Donation not found", status=404)
    except OngoingDonationPaymentModel.DoesNotExist:
        logger.warning("paystack_redirect_view: ongoing not found %s", reference)
        return HttpResponse("Ongoing payment not found", status=404)
    except Exception as exc:
        logger.exception("paystack_redirect_view: unexpected error for %s: %s", reference, exc)
        return HttpResponse("Server error", status=500)
    
    
def trigger_task(request):
    delete_unverified_payment(5, 10)  # This schedules it
    return HttpResponse("Task scheduled! Check your worker logs.")
