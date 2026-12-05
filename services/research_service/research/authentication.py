from types import SimpleNamespace

from rest_framework_simplejwt.authentication import JWTAuthentication


class GatewayJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user_id = validated_token.get('user_id')
        if user_id is None:
            return None
        return SimpleNamespace(id=user_id, is_authenticated=True)
