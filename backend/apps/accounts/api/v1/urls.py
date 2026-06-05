from django.urls import path

from .views import (
    ForgotPasswordView,
    LoginHistoryView,
    LoginView,
    MeView,
    RefreshTokenView,
    RegisterView,
    ResetPasswordView,
    VerifyOTPView,
)

app_name = "accounts"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("register/", RegisterView.as_view(), name="register"),
    path("refresh/", RefreshTokenView.as_view(), name="refresh"),
    path("forgot-password/", ForgotPasswordView.as_view(), name="forgot_password"),
    path("verify-otp/", VerifyOTPView.as_view(), name="verify_otp"),
    path("reset-password/", ResetPasswordView.as_view(), name="reset_password"),
    path("me/", MeView.as_view(), name="me"),
    path("login-history/", LoginHistoryView.as_view(), name="login_history"),
]
