import logging

from django.contrib.auth import authenticate, login as django_login
from django.db.utils import OperationalError
from django.utils import timezone

from rest_framework import generics, permissions, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.models import LoginHistory, User
from apps.core.api.responses import api_response
from apps.core.api.throttles import LoginRateThrottle

from .serializers import (
    CurrentUserSerializer,
    ForgotPasswordSerializer,
    LoginHistorySerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    VerifyOTPSerializer,
)

logger = logging.getLogger(__name__)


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


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            email = request.data.get("email", "")
            try:
                user = User.objects.get(email__iexact=email)
                _record_login(request, user, success=False, reason="invalid_password")
            except User.DoesNotExist:
                pass
            return Response(
                {"success": False, "message": "Invalid email or password.", "data": {}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        user = User.objects.get(email__iexact=serializer.validated_data["email"])
        _record_login(request, user)
        return Response(
            {
                "success": True,
                "message": "Authentication successful.",
                "data": {
                    "access": serializer.validated_data["access"],
                    "refresh": serializer.validated_data["refresh"],
                    "user": CurrentUserSerializer(user).data,
                },
            },
            status=status.HTTP_200_OK,
        )


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "success": True,
                "message": "Registration successful. You can now log in.",
                "data": {"email": user.email, "full_name": user.full_name},
            },
            status=status.HTTP_201_CREATED,
        )


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["email"]
        code = serializer.create_otp(user)
        print(f"[OTP for {user.email}]: {code}")
        return api_response(
            success=True,
            message="If an account exists with this email, an OTP has been sent.",
            status_code=status.HTTP_200_OK,
        )


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return api_response(
            success=True,
            message="OTP verified successfully.",
            status_code=status.HTTP_200_OK,
        )


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return api_response(
            success=True,
            message="Password reset successfully. You can now log in.",
            status_code=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = CurrentUserSerializer(request.user)
        return api_response(
            message="Authenticated user fetched successfully.",
            data=serializer.data,
        )

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return api_response(
            message="Profile updated successfully.",
            data=CurrentUserSerializer(request.user).data,
        )


class LoginHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            history = LoginHistory.objects.filter(user=request.user)[:50]
            serializer = LoginHistorySerializer(history, many=True)
            data = serializer.data
        except OperationalError:
            data = []
        return api_response(data={"history": data})


class RefreshTokenView(TokenRefreshView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = TokenRefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            {
                "success": True,
                "message": "Token refreshed successfully.",
                "data": serializer.validated_data,
            },
            status=status.HTTP_200_OK,
        )
