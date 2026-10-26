from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .serializers import MeSerializer


class ThrottledTokenObtainPairView(TokenObtainPairView):
    """
    POST /api/v1/auth/token/ com throttling próprio (scope "auth", 10/minute) contra
    ataques de força bruta às passwords. · Login with its own throttle against brute force.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class MeView(APIView):
    """GET /api/v1/me/ — quem sou eu, para a SPA depois do login · who am I, for the SPA."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        return Response(MeSerializer(request.user).data)
