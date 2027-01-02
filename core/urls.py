from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.info_page, {"slug": "about"}, name="info_about"),
    path("contact/", views.info_page, {"slug": "contact"}, name="info_contact"),
    path("faq/", views.info_page, {"slug": "faq"}, name="info_faq"),
    path("terms/", views.info_page, {"slug": "terms"}, name="info_terms"),
    path("privacy/", views.info_page, {"slug": "privacy"}, name="info_privacy"),
    path(
        "refund-policy/",
        views.info_page,
        {"slug": "refunds"},
        name="info_refunds",
    ),
]
