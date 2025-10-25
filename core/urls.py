from django.urls import path
from core.views import *

urlpatterns = [
    path('', homepage_view, name='homepage'),
    path('about', about_view, name='about'),
    path('donate', donate_view, name='donate'),
    path('volunteer', volunteer_view, name='volunteer'),
    path('contact', contact_view, name='contact'),
    path('footer', footer_view, name='footer'),
    path('volunteer-form-ajax-submit', volunteer_form_ajax, name="volunteer_form_ajax"),
    path('donation-payment-callback', paystack_callback_view, name='payment_callback'),
    path('donation-payment-redirect', paystack_redirect_view, name='payment_redirect'),
]
