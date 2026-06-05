from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User

from .models import EmployeeProfile


@receiver(post_save, sender=User)
def create_employee_profile(sender, instance, created, **kwargs):
    if created:
        count = EmployeeProfile.objects.count() + 1
        EmployeeProfile.objects.get_or_create(
            user=instance,
            defaults={
                "employee_id": f"EMP-{count:05d}",
                "designation": instance.get_role_display(),
            },
        )
