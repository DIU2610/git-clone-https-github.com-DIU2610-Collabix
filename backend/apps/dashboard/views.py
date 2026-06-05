import csv

from django.http import HttpResponse
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from apps.core.selectors.dashboard_selectors import DashboardSelector
from apps.employees.models import Department
from .selectors import AnalyticsSelector, ReportsSelector


def landing_home(request):
    return render(request, "landing/index.html")


@login_required
def dashboard_home(request):
    context = get_dashboard_context(request.user)
    template_name = (
        "dashboard/partials/widgets.html"
        if request.headers.get("HX-Request") == "true"
        else "dashboard/home.html"
    )
    return render(request, template_name, context)


def get_dashboard_context(user=None):
    context = DashboardSelector.metrics_for(user)
    context["page_title"] = "Dashboard"
    return context


@login_required
def dashboard_analytics(request):
    days = int(request.GET.get("days", 30))
    department = request.GET.get("department", "")

    selector = AnalyticsSelector()
    context = {
        "page_title": "Analytics",
        "metrics": selector.metrics(days),
        "task_completion_trend": selector.task_completion_trend(days),
        "tasks_by_status": selector.tasks_by_status(),
        "tasks_by_priority": selector.tasks_by_priority(),
        "projects_by_status": selector.projects_by_status(),
        "department_workforce": selector.department_workforce(),
        "user_activity_trend": selector.user_activity_trend(days),
        "milestone_progress": selector.milestone_progress(days),
        "employee_status_breakdown": selector.employee_status_breakdown(),
        "overdue_tasks_count": selector.overdue_tasks_count(days),
        "total_notifications": selector.total_notifications(days),
        "selected_days": days,
        "departments": Department.objects.filter(is_active=True),
    }
    return render(request, "dashboard/analytics.html", context)


@login_required
def dashboard_reports(request):
    report_type = request.GET.get("type", "employee")
    days = int(request.GET.get("days", 30))
    department_id = request.GET.get("department", "") or None
    project_id = request.GET.get("project", "") or None

    selector = ReportsSelector()
    data = []
    if report_type == "employee":
        data = selector.employee_report(department_id)
    elif report_type == "task":
        data = selector.task_report(days, department_id, project_id)
    elif report_type == "project":
        data = selector.project_report(department_id)
    elif report_type == "attendance":
        data = selector.attendance_report(days, department_id)
    elif report_type == "performance":
        data = selector.performance_report(days, department_id, project_id)

    context = {
        "page_title": "Reports",
        "report_type": report_type,
        "report_data": data,
        "selected_days": days,
        "departments": Department.objects.filter(is_active=True),
    }
    return render(request, "dashboard/reports.html", context)


@login_required
def export_csv(request):
    report_type = request.GET.get("type", "employee")
    days = int(request.GET.get("days", 30))
    department_id = request.GET.get("department", "") or None
    project_id = request.GET.get("project", "") or None

    selector = ReportsSelector()
    if report_type == "employee":
        data = selector.employee_report(department_id)
        fields = ["employee_id", "name", "email", "department", "designation", "status", "joining_date", "manager"]
    elif report_type == "task":
        data = selector.task_report(days, department_id, project_id)
        fields = ["task_code", "title", "project", "milestone", "status", "priority", "created_by", "created_at", "due_date", "completed_at", "estimated_hours", "actual_hours"]
    elif report_type == "project":
        data = selector.project_report(department_id)
        fields = ["name", "code", "department", "owner", "status", "priority", "tasks", "tasks_completed", "completion_pct", "start_date", "target_end", "budget"]
    elif report_type == "attendance":
        data = selector.attendance_report(days, department_id)
        fields = ["user", "date", "logins"]
    elif report_type == "performance":
        data = selector.performance_report(days, department_id, project_id)
        fields = ["employee", "department", "total_tasks", "completed", "completion_rate", "overdue"]
    else:
        data = []
        fields = []

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{report_type}_report.csv"'
    writer = csv.writer(response)
    writer.writerow(fields)
    for row in data:
        writer.writerow([row.get(f, "") for f in fields])
    return response


def contact(request):
    if request.method != "POST":
        return HttpResponse(status=405)

    return HttpResponse(
        """
        <div style="
          display: flex; align-items: center; gap: 10px;
          background: rgba(16,185,129,0.12);
          border: 1px solid rgba(16,185,129,0.3);
          border-radius: 10px; padding: 14px 18px;
          color: #6ee7b7; font-size: 0.9rem; font-weight: 500;
          margin-top: 8px;
        ">
          Message sent successfully!
        </div>
        """
    )
