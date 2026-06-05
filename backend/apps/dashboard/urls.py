from django.urls import path

from .views import (
    contact,
    dashboard_analytics,
    dashboard_home,
    dashboard_reports,
    export_csv,
    landing_home,
)

app_name = "dashboard"

urlpatterns = [
    path("api/contact", contact, name="contact"),
    path("dashboard/analytics/", dashboard_analytics, name="analytics"),
    path("dashboard/reports/", dashboard_reports, name="reports"),
    path("dashboard/reports/export/csv/", export_csv, name="reports_export_csv"),
    path("dashboard/", dashboard_home, name="home"),
    path("", landing_home, name="landing"),
]
