import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

logger = logging.getLogger("django.security.authentication")


class EmailAuthenticationBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email") or username
        if not email or not password:
            return None

        UserModel = get_user_model()
        try:
            user = UserModel._default_manager.get(email__iexact=email)
        except UserModel.DoesNotExist:
            UserModel().set_password(password)
            logger.info("Login attempt for non-existent email: %s", email)
            return None

        if not user.check_password(password):
            logger.info("Failed login attempt for user: %s", user.email)
            return None

        if not self.user_can_authenticate(user):
            logger.warning("Login blocked for inactive user: %s", user.email)
            return None

        logger.info("Successful login for user: %s", user.email)
        return user

    def user_can_authenticate(self, user):
        return user.is_active
