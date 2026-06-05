import logging
import random

from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.utils import OperationalError
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import DetailView, UpdateView, TemplateView, CreateView

logger = logging.getLogger(__name__)

from .forms import EmailAuthenticationForm, ProfileUpdateForm
from .models import LoginHistory, OTPCode, User
from .services.profile_service import ProfileService


def _record_login(request, user, method=LoginHistory.LoginMethod.PASSWORD, success=True, reason=""):
    try:
        LoginHistory.objects.create(
            user=user,
            ip_address=request.META.get("REMOTE_ADDR", ""),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            method=method,
            success=success,
            failure_reason=reason,
            session_key=request.session.session_key or "",
        )
    except OperationalError as e:
        logger.warning("Failed to record login history (table may not exist yet): %s", e)


class LoginView(auth_views.LoginView):
    form_class = EmailAuthenticationForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True
    extra_context = {"next_page": "/dashboard/"}

    def form_invalid(self, form):
        attempts = self.request.session.get("login_attempts", 0) + 1
        self.request.session["login_attempts"] = attempts
        self.request.session["login_attempt_time"] = timezone.now().isoformat()

        email = form.cleaned_data.get("username", "")
        if email:
            try:
                user = User.objects.get(email__iexact=email)
                _record_login(self.request, user, success=False, reason="invalid_password")
                if not user.is_active:
                    messages.error(self.request, "This account has been deactivated.")
                    return self.render_to_response(self.get_context_data(form=form))
            except User.DoesNotExist:
                User().set_password("dummy")

        if attempts >= 5:
            messages.error(
                self.request,
                "Too many login attempts. Please wait and try again.",
            )

        return super().form_invalid(form)

    def form_valid(self, form):
        self.request.session.pop("login_attempts", None)
        self.request.session.pop("login_attempt_time", None)

        user = form.get_user()
        _record_login(self.request, user)

        remember = form.cleaned_data.get("remember")
        response = super().form_valid(form)
        if not remember:
            self.request.session.set_expiry(0)
        return response

    def get_success_url(self):
        next_url = self.request.POST.get("next", "")
        if next_url:
            return next_url
        user = self.request.user
        if user.role in (User.Role.ADMIN, User.Role.DEPARTMENT_ADMIN):
            return "/dashboard/"
        if user.role == User.Role.PROJECT_MANAGER:
            return "/projects/"
        if user.role in (User.Role.MANAGER, User.Role.HR_MANAGER):
            return "/employees/"
        return "/dashboard/"


class RegisterView(CreateView):
    model = User
    template_name = "accounts/register.html"
    fields = ("email", "full_name", "phone")
    success_url = reverse_lazy("accounts:login")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["password_errors"] = []
        return context

    def form_valid(self, form):
        password = self.request.POST.get("password", "")
        confirm_password = self.request.POST.get("confirm_password", "")

        if len(password) < 8:
            form.add_error(None, "Password must be at least 8 characters.")
            return self.form_invalid(form)

        if password != confirm_password:
            form.add_error(None, "Passwords do not match.")
            return self.form_invalid(form)

        user = form.save(commit=False)
        user.set_password(password)
        user.is_active = True
        user.save()

        messages.success(self.request, "Account created successfully. Please log in.")
        return redirect(self.success_url)

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


def forgot_password_otp(request):
    if request.method == "POST":
        email = request.POST.get("email", "")
        try:
            user = User.objects.get(email__iexact=email)
            if not user.is_active:
                messages.error(request, "This account has been deactivated.")
                return render(request, "accounts/forgot_password_otp.html", {"email": email})

            OTPCode.objects.filter(
                user=user, purpose=OTPCode.Purpose.PASSWORD_RESET, is_used=False
            ).update(is_used=True)

            code = f"{random.randint(100000, 999999)}"
            OTPCode.objects.create(
                user=user,
                code=code,
                purpose=OTPCode.Purpose.PASSWORD_RESET,
                expires_at=timezone.now() + timezone.timedelta(minutes=10),
            )
            print(f"[OTP for {email}]: {code}")

            request.session["reset_email"] = email
            return redirect("accounts:verify_otp")
        except User.DoesNotExist:
            pass

        messages.success(
            request,
            "If an account exists with this email, an OTP has been sent.",
        )

    return render(request, "accounts/forgot_password_otp.html")


def verify_otp(request):
    email = request.session.get("reset_email", "")
    if not email:
        return redirect("accounts:forgot_password_otp")

    if request.method == "POST":
        code = request.POST.get("code", "")
        try:
            user = User.objects.get(email__iexact=email)
            otp = OTPCode.objects.filter(
                user=user, code=code, purpose=OTPCode.Purpose.PASSWORD_RESET, is_used=False
            ).last()
            if otp and otp.is_valid():
                request.session["otp_verified"] = True
                return redirect("accounts:reset_password")
            messages.error(request, "Invalid or expired OTP code.")
        except User.DoesNotExist:
            messages.error(request, "Invalid request.")

    return render(request, "accounts/verify_otp.html", {"email": email})


def reset_password(request):
    email = request.session.get("reset_email", "")
    if not email or not request.session.get("otp_verified"):
        return redirect("accounts:forgot_password_otp")

    if request.method == "POST":
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")

        if len(password) < 8:
            messages.error(request, "Password must be at least 8 characters.")
            return render(request, "accounts/reset_password.html", {"email": email})

        if password != confirm:
            messages.error(request, "Passwords do not match.")
            return render(request, "accounts/reset_password.html", {"email": email})

        try:
            user = User.objects.get(email__iexact=email)
            user.set_password(password)
            user.save(update_fields=["password"])
            OTPCode.objects.filter(
                user=user, purpose=OTPCode.Purpose.PASSWORD_RESET, is_used=False
            ).update(is_used=True)
            try:
                LoginHistory.objects.filter(user=user, success=False).delete()
            except OperationalError:
                pass

            request.session.pop("reset_email", None)
            request.session.pop("otp_verified", None)
            messages.success(request, "Password reset successfully. Please log in.")
            return redirect("accounts:login")
        except User.DoesNotExist:
            messages.error(request, "Something went wrong. Please try again.")

    return render(request, "accounts/reset_password.html", {"email": email})


class ProfileView(LoginRequiredMixin, DetailView):
    model = User
    template_name = "accounts/profile.html"
    context_object_name = "profile_user"

    def get_object(self, queryset=None):
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            context["login_history"] = LoginHistory.objects.filter(user=self.request.user)[:10]
        except OperationalError:
            context["login_history"] = []
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = ProfileUpdateForm
    template_name = "accounts/profile_form.html"

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        ProfileService.update_profile(
            user=self.request.user, cleaned_data=form.cleaned_data
        )
        messages.success(self.request, "Profile updated successfully.")
        return redirect("accounts:profile")


@login_required
def login_history_view(request):
    try:
        history = LoginHistory.objects.filter(user=request.user)
        paginator = Paginator(history, 25)
        page_number = request.GET.get("page", 1)
        page_obj = paginator.get_page(page_number)
    except OperationalError:
        page_obj = []
    return render(request, "accounts/login_history.html", {"page_obj": page_obj})
