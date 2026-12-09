"""Защита от повторной отправки (заголовок Idempotency-Key).

Если Mini App повторит запрос «создать запись» (плохая связь, двойное нажатие),
сервер вернёт тот же ответ, а не создаст вторую запись.

Как это работает:
1. В начале запроса вставляем строку (scope, key). Параллельный запрос с тем же ключом
   ждёт на уникальном индексе, пока первый не завершится, и затем получает готовый ответ.
2. Если запрос упал с ошибкой, транзакция откатывается вместе со строкой — повтор разрешён.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable

from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from rest_framework.request import Request
from rest_framework.response import Response

from .exceptions import DomainError
from .models import IdempotencyRecord

HEADER = "Idempotency-Key"
_VALID_KEY = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def run_idempotent(request: Request, scope: str, handler: Callable[[], Response]) -> Response:
    key = request.headers.get(HEADER, "")
    if not key:
        return handler()
    if not _VALID_KEY.match(key):
        raise DomainError("bad_idempotency_key", "Idempotency-Key: 8–64 символа (латиница, цифры, _ и -)")

    request_hash = hashlib.sha256(json.dumps(request.data, sort_keys=True, cls=DjangoJSONEncoder).encode()).hexdigest()
    try:
        with transaction.atomic():
            record = IdempotencyRecord.objects.create(scope=scope, key=key, request_hash=request_hash)
    except IntegrityError:
        previous = IdempotencyRecord.objects.get(scope=scope, key=key)
        if previous.request_hash != request_hash:
            raise DomainError("idempotency_key_reused", "Этот ключ уже использован для другого запроса", 422) from None
        return Response(previous.response, status=previous.status_code)

    response = handler()
    record.status_code = response.status_code
    record.response = json.loads(json.dumps(response.data, cls=DjangoJSONEncoder))
    record.save(update_fields=["status_code", "response"])
    return response
