import random

from django.contrib.auth import authenticate
from django.utils import timezone

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.accounts.models import LoginHistory, OTPCode, User


class LoginSerializer(TokenObtainPairSerializer):
    username_field = "email"


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(min_length=2)

    class Meta:
        model = User
        fields = ("email", "full_name", "phone", "password", "confirm_password")

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    def validate(self, data):
        if data["password"] != data.pop("confirm_password"):
            raise serializers.ValidationError("Passwords do not match.")
        return data

    def create(self, validated_data):
        validated_data.pop("confirm_password", None)
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data.get("full_name", ""),
            phone=validated_data.get("phone", ""),
        )
        return user


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        try:
            user = User.objects.get(email__iexact=value)
        except User.DoesNotExist:
            raise serializers.ValidationError(
                "No account found with this email address."
            )
        if not user.is_active:
            raise serializers.ValidationError(
                "This account has been deactivated. Contact your administrator."
            )
        return user

    def create_otp(self, user):
        OTPCode.objects.filter(user=user, purpose=OTPCode.Purpose.PASSWORD_RESET, is_used=False).update(is_used=True)
        code = f"{random.randint(100000, 999999)}"
        OTPCode.objects.create(
            user=user,
            code=code,
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            expires_at=timezone.now() + timezone.timedelta(minutes=10),
        )
        return code


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6, min_length=6)

    def validate(self, data):
        try:
            user = User.objects.get(email__iexact=data["email"])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid or expired OTP.")
        otp = OTPCode.objects.filter(
            user=user,
            code=data["code"],
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            is_used=False,
        ).last()
        if not otp or not otp.is_valid():
            raise serializers.ValidationError("Invalid or expired OTP code.")
        data["user"] = user
        data["otp"] = otp
        return data


class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6, min_length=6)
    password = serializers.CharField(min_length=8)
    confirm_password = serializers.CharField(min_length=8)

    def validate(self, data):
        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError("Passwords do not match.")
        try:
            user = User.objects.get(email__iexact=data["email"])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid request.")
        otp = OTPCode.objects.filter(
            user=user,
            code=data["code"],
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            is_used=False,
        ).last()
        if not otp or not otp.is_valid():
            raise serializers.ValidationError("Invalid or expired OTP code.")
        data["user"] = user
        data["otp"] = otp
        return data

    def save(self):
        user = self.validated_data["user"]
        otp = self.validated_data["otp"]
        user.set_password(self.validated_data["password"])
        user.save(update_fields=["password"])
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        try:
            user.login_history.filter(success=False).delete()
        except Exception:
            pass


class CurrentUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "role",
            "department",
            "phone",
            "profile_image",
        )
        read_only_fields = ("email", "role")


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("full_name", "phone", "profile_image")

    def validate_full_name(self, value):
        if len(value.strip()) < 2:
            raise serializers.ValidationError("Name must be at least 2 characters.")
        return value.strip()


class LoginHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginHistory
        fields = ("ip_address", "user_agent", "method", "success", "failure_reason", "timestamp")
