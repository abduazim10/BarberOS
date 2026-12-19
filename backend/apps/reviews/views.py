"""GET /api/v1/barber/reviews — оценки и отзывы клиентов барбера (D40).

Барбер видит всё, включая скрытые админом отзывы (с пометкой), но удалить или скрыть не может.
"""

from __future__ import annotations

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace

from .api import reviews_payload


class BarberReviewsView(BarberScopedMixin, APIView):
    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(reviews_payload(current_workspace(request)))
