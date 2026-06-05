from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import User, LoginHistory
from apps.core.models import Activity
from apps.employees.models import Department, EmployeeProfile
from apps.projects.models import Project, Milestone
from apps.tasks.models import Task
from apps.notifications.models import Notification


class AnalyticsSelector:
    @staticmethod
    def metrics(days=30):
        since = timezone.now() - timedelta(days=days)
        total_tasks = Task.objects.exclude(status=Task.Status.CANCELLED).count()
        completed = Task.objects.filter(
            status=Task.Status.COMPLETED, completed_at__gte=since
        ).count()
        return {
            "total_users": User.objects.filter(is_active=True).count(),
            "active_projects": Project.objects.filter(
                status__in=[Project.Status.ACTIVE, Project.Status.PLANNING]
            ).count(),
            "tasks_completed": completed,
            "avg_completion_rate": round(completed / total_tasks * 100, 1) if total_tasks else 0,
        }

    @staticmethod
    def task_completion_trend(days=30):
        since = timezone.now() - timedelta(days=days)
        qs = (
            Task.objects.filter(completed_at__gte=since, status=Task.Status.COMPLETED)
            .extra({"date": "date(completed_at)"})
            .values("date")
            .annotate(count=Count("id"))
            .order_by("date")
        )
        labels, data = [], []
        for row in qs:
            labels.append(str(row["date"]))
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def tasks_by_status():
        qs = Task.objects.values("status").annotate(count=Count("id"))
        labels, data = [], []
        for row in qs:
            labels.append(row["status"].replace("_", " ").title())
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def tasks_by_priority():
        qs = Task.objects.values("priority").annotate(count=Count("id"))
        labels, data = [], []
        for row in qs:
            labels.append(row["priority"].title())
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def projects_by_status():
        qs = Project.objects.values("status").annotate(count=Count("id"))
        labels, data = [], []
        for row in qs:
            labels.append(row["status"].replace("_", " ").title())
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def department_workforce():
        qs = Department.objects.filter(is_active=True).annotate(
            count=Count("employees")
        )
        labels, data = [], []
        for dept in qs:
            labels.append(dept.name)
            data.append(dept.count)
        return {"labels": labels, "data": data}

    @staticmethod
    def user_activity_trend(days=30):
        since = timezone.now() - timedelta(days=days)
        qs = (
            Activity.objects.filter(timestamp__gte=since)
            .extra({"date": "date(timestamp)"})
            .values("date")
            .annotate(count=Count("id"))
            .order_by("date")
        )
        labels, data = [], []
        for row in qs:
            labels.append(str(row["date"]))
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def milestone_progress(days=90):
        since = timezone.now() - timedelta(days=days)
        qs = Milestone.objects.filter(due_date__gte=since).values("status").annotate(
            count=Count("id")
        )
        labels, data = [], []
        for row in qs:
            labels.append(row["status"].replace("_", " ").title())
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def employee_status_breakdown():
        qs = EmployeeProfile.objects.values("employment_status").annotate(
            count=Count("id")
        )
        labels, data = [], []
        for row in qs:
            labels.append(row["employment_status"].replace("_", " ").title())
            data.append(row["count"])
        return {"labels": labels, "data": data}

    @staticmethod
    def overdue_tasks_count(days=30):
        return Task.objects.filter(
            due_date__lt=timezone.now().date(),
            status__in=[Task.Status.TODO, Task.Status.IN_PROGRESS, Task.Status.REVIEW, Task.Status.BLOCKED],
        ).count()

    @staticmethod
    def total_notifications(days=30):
        since = timezone.now() - timedelta(days=days)
        return Notification.objects.filter(created_at__gte=since).count()


class ReportsSelector:
    @staticmethod
    def employee_report(department_id=None):
        qs = EmployeeProfile.objects.select_related("user", "department", "manager__user")
        if department_id:
            qs = qs.filter(department_id=department_id)
        rows = []
        for emp in qs:
            rows.append({
                "employee_id": emp.employee_id,
                "name": emp.user.full_name,
                "email": emp.user.email,
                "department": emp.department.name if emp.department else "—",
                "designation": emp.designation,
                "status": emp.get_employment_status_display(),
                "joining_date": emp.joining_date,
                "manager": emp.manager.user.full_name if emp.manager else "—",
            })
        return rows

    @staticmethod
    def task_report(days=30, department_id=None, project_id=None):
        since = timezone.now() - timedelta(days=days)
        qs = Task.objects.select_related(
            "project", "created_by__user", "milestone"
        ).filter(created_at__gte=since)
        if project_id:
            qs = qs.filter(project_id=project_id)
        if department_id:
            qs = qs.filter(project__department_id=department_id)
        rows = []
        for task in qs:
            rows.append({
                "task_code": task.task_code,
                "title": task.title,
                "project": task.project.name,
                "milestone": task.milestone.name if task.milestone else "—",
                "status": task.get_status_display(),
                "priority": task.get_priority_display(),
                "created_by": task.created_by.user.full_name,
                "created_at": task.created_at.date(),
                "due_date": task.due_date,
                "completed_at": task.completed_at.date() if task.completed_at else "—",
                "estimated_hours": float(task.estimated_hours),
                "actual_hours": float(task.actual_hours),
            })
        return rows

    @staticmethod
    def project_report(department_id=None):
        qs = Project.objects.select_related("owner__user", "department", "team")
        if department_id:
            qs = qs.filter(department_id=department_id)
        rows = []
        for proj in qs:
            task_count = proj.tasks.count()
            completed_count = proj.tasks.filter(status=Task.Status.COMPLETED).count()
            rows.append({
                "name": proj.name,
                "code": proj.code,
                "department": proj.department.name if proj.department else "—",
                "owner": proj.owner.user.full_name,
                "status": proj.get_status_display(),
                "priority": proj.get_priority_display(),
                "tasks": task_count,
                "tasks_completed": completed_count,
                "completion_pct": round(completed_count / task_count * 100, 1) if task_count else 0,
                "start_date": proj.start_date,
                "target_end": proj.target_end_date,
                "budget": float(proj.budget) if proj.budget else 0,
            })
        return rows

    @staticmethod
    def attendance_report(days=30, department_id=None):
        since = timezone.now() - timedelta(days=days)
        qs = LoginHistory.objects.select_related("user").filter(
            timestamp__gte=since, success=True
        )
        if department_id:
            qs = qs.filter(user__employee_profile__department_id=department_id)
        qs = qs.extra({"date": "date(timestamp)"}).values(
            "user_id", "user__full_name", "date"
        ).annotate(logins=Count("id")).order_by("date")
        rows = []
        for row in qs:
            rows.append({
                "user": row["user__full_name"],
                "date": str(row["date"]),
                "logins": row["logins"],
            })
        return rows

    @staticmethod
    def performance_report(days=30, department_id=None, project_id=None):
        since = timezone.now() - timedelta(days=days)
        qs = Task.objects.filter(created_at__gte=since)
        if project_id:
            qs = qs.filter(project_id=project_id)
        if department_id:
            qs = qs.filter(project__department_id=department_id)
        rows = []
        for emp in EmployeeProfile.objects.select_related("user", "department"):
            emp_tasks = qs.filter(
                Q(created_by=emp) | Q(assignments__employee=emp)
            ).distinct()
            total = emp_tasks.count()
            completed = emp_tasks.filter(status=Task.Status.COMPLETED).count()
            overdue = emp_tasks.filter(
                due_date__lt=timezone.now().date(),
                status__in=[Task.Status.TODO, Task.Status.IN_PROGRESS],
            ).count()
            rows.append({
                "employee": emp.user.full_name,
                "department": emp.department.name if emp.department else "—",
                "total_tasks": total,
                "completed": completed,
                "completion_rate": round(completed / total * 100, 1) if total else 0,
                "overdue": overdue,
            })
        return rows
