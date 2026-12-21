"""Этап 19: скидки и промокоды (D58)."""

from __future__ import annotations

import pytest

from apps.booking.models import Appointment
from apps.core import tenant
from tests.test_booking import at, book, client_user, local_day, open_barber


@pytest.mark.django_db
def test_discount_and_promo_code_lower_the_price_once(make_user, make_workspace, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = open_barber(make_user, make_workspace)
    assert workspace.owner is not None
    barber = login(workspace.owner.telegram_id)
    day = local_day(3).isoformat()

    # скидка 10% на все услуги в один день и промокод на 30 000 на эту услугу
    sale = barber.post(
        "/api/v1/barber/promos",
        {"title": "Среда", "kind": "percent", "value": "10", "starts_on": day, "ends_on": day},
        format="json",
    )
    assert sale.status_code == 201, sale.json()
    code = barber.post(
        "/api/v1/barber/promos",
        {"title": "Новым", "code": "new30", "kind": "fixed", "value": "30000", "service": str(service.id)},
        format="json",
    ).json()
    assert code["code"] == "NEW30"
    assert (
        barber.post(
            "/api/v1/barber/promos", {"title": "x", "kind": "percent", "value": "150"}, format="json"
        ).status_code
        == 400
    )
    assert (
        barber.post(
            "/api/v1/barber/promos", {"title": "x", "code": "New30", "kind": "fixed", "value": "1"}, format="json"
        ).status_code
        == 400
    )  # код уже есть

    client = login(client_user().telegram_id)
    # без кода в день скидки — 10%
    plain = book(client, workspace, service, at(local_day(3), 11), key="promo-plain-0001").json()
    assert (plain["price"], plain["discount"]) == ("108000.00", "12000.00")
    # с кодом — берётся самая выгодная скидка, код засчитан один раз
    coded = client.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": at(local_day(4), 11).isoformat(), "promo_code": "new30"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="promo-coded-0001",
    ).json()
    assert (coded["price"], coded["discount"]) == ("90000.00", "30000.00")
    again = client.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": at(local_day(5), 11).isoformat(), "promo_code": "NEW30"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="promo-coded-0002",
    )
    assert again.status_code == 400 and again.json()["error"]["code"] == "promo_used"
    wrong = client.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": at(local_day(5), 11).isoformat(), "promo_code": "NOPE"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="promo-coded-0003",
    )
    assert wrong.json()["error"]["code"] == "promo_invalid"

    # карточка барбера показывает цену со скидкой только в день скидки
    card = client.get(f"/api/v1/client/barbers/{workspace.slug}").json()
    assert card["services"][0]["sale_price"] is None
    with tenant.tenant_context(workspace.id):
        assert Appointment.objects.filter(discount__gt=0).count() == 2

    # выключенная скидка больше не действует
    barber.patch(f"/api/v1/barber/promos/{sale.json()['id']}", {"is_active": False}, format="json")
    later = book(client, workspace, service, at(local_day(3), 15), key="promo-plain-0002").json()
    assert later["discount"] == "0.00"
