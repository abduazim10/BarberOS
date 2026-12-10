"""Нагрузочный тест BarberOS (раздел 10: API p95 ≤ 500 мс). Только стандартная библиотека Python.

Сначала создать данные:   python manage.py loadtest_data --create --clients 50 [--confirm]
Запуск:                  python infra/loadtest/loadtest.py --base-url https://barberos.uz --users 50 --seconds 120
После:                   python manage.py loadtest_data --delete [--confirm]

Каждый виртуальный пользователь — тестовый клиент. Он входит через подписанный initData
(токен бота берётся из переменной TELEGRAM_BOT_TOKEN и никуда не выводится) и в цикле делает
то же, что живой клиент: открывает карточку барбера, смотрит свободное время, свои записи,
иногда записывается. Один пользователь играет барбера: календарь и финансы.
В конце — p50, p95 и максимум по каждому адресу и доля ошибок.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import random
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

FIRST_ID = 990_000_000_001  # как в manage.py loadtest_data
SLUG = "loadtest_barber"
P95_LIMIT_MS = 500

results: dict[str, list[float]] = defaultdict(list)
errors: dict[str, int] = defaultdict(int)
error_codes: dict[int, int] = defaultdict(int)  # код ответа → сколько раз (0 — нет ответа)
lock = threading.Lock()


def sign_init_data(telegram_id: int, bot_token: str) -> str:
    """initData так же, как его подписывает Telegram (HMAC-SHA256 с ключом от токена бота)."""
    fields = {
        "auth_date": str(int(time.time())),
        "user": json.dumps({"id": telegram_id, "first_name": "Load"}, separators=(",", ":")),
    }
    check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode(fields)


def call(base: str, method: str, path: str, label: str, token: str | None = None, body: object = None) -> object:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read() or b"null")
            status = response.status
    except urllib.error.HTTPError as error:
        payload, status = None, error.code
        if status == 429:  # лимит частоты: подождать и не считать за ошибку сервера
            time.sleep(float(error.headers.get("Retry-After") or 5))
            return call(base, method, path, label, token, body)
    except OSError:
        payload, status = None, 0
    elapsed = (time.perf_counter() - started) * 1000
    with lock:
        results[label].append(elapsed)
        # 409 «время занято» — нормальный ответ при борьбе за слоты, не ошибка.
        if status >= 500 or status == 0 or (status >= 400 and status not in (409,)):
            errors[label] += 1
            error_codes[status] += 1
    return payload


def login(base: str, telegram_id: int, bot_token: str) -> str:
    payload = call(
        base, "POST", "/api/v1/auth/telegram", "login", body={"init_data": sign_init_data(telegram_id, bot_token)}
    )
    if not isinstance(payload, dict) or "token" not in payload:
        raise SystemExit(f"Вход не удался для тестового пользователя {telegram_id - FIRST_ID}: проверьте loadtest_data")
    return str(payload["token"])


def client_loop(base: str, token: str, deadline: float) -> None:
    card = call(base, "GET", f"/api/v1/client/barbers/{SLUG}", "barber_card", token)
    services = card.get("services", []) if isinstance(card, dict) else []
    while time.time() < deadline:
        service = random.choice(services) if services else None
        if service:
            first = date.today() + timedelta(days=random.randint(1, 10))
            query = urllib.parse.urlencode(
                {"service_id": service["id"], "date_from": first, "date_to": first + timedelta(days=6)}
            )
            slots = call(base, "GET", f"/api/v1/client/barbers/{SLUG}/availability?{query}", "availability", token)
            days = [day for day in slots.get("days", []) if day["starts"]] if isinstance(slots, dict) else []
            if days and random.random() < 0.15:  # примерно каждый седьмой проход — запись
                start = random.choice(random.choice(days)["starts"])
                call(
                    base,
                    "POST",
                    f"/api/v1/client/barbers/{SLUG}/appointments",
                    "book",
                    token,
                    {"service_id": service["id"], "start_at": start},
                )
        call(base, "GET", "/api/v1/client/appointments", "my_appointments", token)
        time.sleep(random.uniform(0.5, 1.5))  # «думает» между нажатиями


def barber_loop(base: str, token: str, deadline: float) -> None:
    while time.time() < deadline:
        today = date.today()
        call(
            base,
            "GET",
            f"/api/v1/barber/appointments?date_from={today}&date_to={today + timedelta(days=6)}",
            "calendar",
            token,
        )
        call(
            base,
            "GET",
            f"/api/v1/barber/analytics?date_from={today.replace(day=1)}&date_to={today}",
            "analytics",
            token,
        )
        time.sleep(2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not bot_token:
        raise SystemExit("Задайте переменную окружения TELEGRAM_BOT_TOKEN")
    base = args.base_url.rstrip("/")

    print(f"Вход {args.users} тестовых клиентов и барбера…")
    tokens = [login(base, FIRST_ID + index, bot_token) for index in range(1, args.users + 1)]
    barber_token = login(base, FIRST_ID, bot_token)
    results.clear()
    errors.clear()
    error_codes.clear()

    deadline = time.time() + args.seconds
    print(
        f"Нагрузка {args.seconds} с: {args.users} клиентов + 1 барбер, начало {datetime.now(UTC):%H:%M:%S} UTC"
    )
    threads = [threading.Thread(target=client_loop, args=(base, token, deadline)) for token in tokens]
    threads.append(threading.Thread(target=barber_loop, args=(base, barber_token, deadline)))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    print(f"\n{'Адрес':<18}{'запросов':>9}{'p50, мс':>9}{'p95, мс':>9}{'макс, мс':>10}{'ошибок':>8}")
    worst = 0.0
    for label in sorted(results):
        times = sorted(results[label])
        p95 = times[max(0, int(len(times) * 0.95) - 1)]
        worst = max(worst, p95)
        print(
            f"{label:<18}{len(times):>9}{statistics.median(times):>9.0f}{p95:>9.0f}{times[-1]:>10.0f}{errors[label]:>8}"
        )
    total_errors = sum(errors.values())
    verdict = "OK" if worst <= P95_LIMIT_MS and total_errors == 0 else "НЕ ПРОЙДЕН"
    print(f"\nХудший p95: {worst:.0f} мс (цель <= {P95_LIMIT_MS} мс), ошибок: {total_errors} -> {verdict}")
    if error_codes:
        print("Коды ошибок:", dict(sorted(error_codes.items())))


if __name__ == "__main__":
    main()
