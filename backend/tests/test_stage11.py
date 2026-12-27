"""Stage 11: карточка «Вы записаны», «Получится прийти?», «Скоро визит», оценки и отзывы (D37–D40)."""

from __future__ import annotations

import io
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from django.utils import timezone
from PIL import Image

from apps.booking.models import Appointment, AppointmentStatus, ClientReply, Party
from apps.booking.services import cancel_appointment, mark_attendance, reschedule_appointment
from apps.bot import client_actions
from apps.bot.texts import t
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.notifications import sender
from apps.notifications.cards import render_booking_card
from apps.notifications.models import Notification, NotificationAction, NotificationKind
from apps.notifications.telegram_api import _multipart
from apps.reviews.models import Review
from apps.reviews.services import PUBLIC_RATING_MIN_COUNT, public_rating, rate_visit, rating_summary
from apps.workspaces.models import SALON_THEMES, Plan, PlanCode, Theme, Workspace

from .test_notifications import at, barber_profile, book, card, client_user, move_to_past, open_barber, queued

MINI_APP = "https://app.example.test"


class RecordingTelegram:
    """Заглушка Bot API, которая запоминает и метод, и данные запроса."""

    def __init__(self, *responses: dict[str, Any]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((method, payload))
        return self.responses.pop(0) if self.responses else {"ok": True, "result": {"message_id": 1}}

    def methods(self) -> list[str]:
        return [method for method, _ in self.calls]


@pytest.fixture
def barber(make_user, make_workspace, settings):  # type: ignore[no-untyped-def]
    settings.MINI_APP_URL = MINI_APP

    def factory(*, located: bool = True) -> tuple[Workspace, Any]:
        workspace, service = open_barber(make_user, make_workspace)
        if located:
            Workspace.objects.filter(pk=workspace.pk).update(
                latitude=Decimal("41.311081"),
                longitude=Decimal("69.240562"),
                address="Чиланзар, 9 квартал",
                place_description="Вход со двора",
                arrival_note="Есть кофе и Wi‑Fi, парковка у входа",
            )
            workspace.refresh_from_db()
        return workspace, service

    return factory


def client_profile(user: TelegramUser) -> BotUserProfile:
    return BotUserProfile(id=user.telegram_id, first_name="Тимур")


def reload(workspace: Workspace, appointment: Appointment) -> Appointment:
    with tenant.tenant_context(workspace.id):
        return Appointment.objects.get(pk=appointment.pk)


def completed_visit(barber) -> tuple[Workspace, Appointment, TelegramUser]:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    move_to_past(workspace, appointment)
    with tenant.tenant_context(workspace.id):
        appointment = mark_attendance(
            Appointment.objects.get(pk=appointment.pk), came=True, payment_method="cash", actor_telegram_id=None
        )
    return workspace, appointment, user


# --- Карточка «Вы записаны» (D39) --------------------------------------------------------


@pytest.mark.django_db
def test_booking_queues_card_with_route_and_cabinet_buttons(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)

    card_item = queued(appointment)[NotificationKind.CONFIRMED]
    assert card_item.action == NotificationAction.BOOKING_CARD
    assert card_item.chat_id == user.telegram_id
    assert "Вы записаны" in card_item.text and "120\u00a0000\u00a0сум, на месте" in card_item.text
    route, cabinet = card_item.buttons[0]
    assert route["url"].startswith("https://yandex.uz/maps/") and "69.240562%2C41.311081" in route["url"]
    assert cabinet["web_app"]["url"] == f"{MINI_APP}?mode=client"


@pytest.mark.django_db
def test_card_without_location_has_only_cabinet_button(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber(located=False)
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    buttons = queued(appointment)[NotificationKind.CONFIRMED].buttons
    assert len(buttons[0]) == 1 and "web_app" in buttons[0][0]


@pytest.mark.django_db
def test_worker_sends_card_as_photo_and_pins_it(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    Notification.objects.exclude(kind=NotificationKind.CONFIRMED).update(send_after=timezone.now() + timedelta(days=9))

    fake = RecordingTelegram({"ok": True, "result": {"message_id": 501}})
    assert sender.send_due(transport=fake, pause=0).sent == 1

    assert fake.methods() == ["sendPhoto", "pinChatMessage"]
    _, payload = fake.calls[0]
    filename, image, mime = payload["photo"]
    assert (filename, mime) == ("booking.jpg", "image/jpeg") and image.startswith(b"\xff\xd8")
    assert "Вы записаны" in payload["caption"] and "text" not in payload
    assert fake.calls[1][1] == {"chat_id": user.telegram_id, "message_id": 501, "disable_notification": True}
    assert reload(workspace, appointment).client_card_message_id == 501


@pytest.mark.django_db
def test_reschedule_sends_new_card_and_unpins_old_one(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(client_card_message_id=501)
        reschedule_appointment(
            Appointment.objects.get(pk=appointment.pk), at(4, 12), by=Party.BARBER, actor_telegram_id=None
        )
    Notification.objects.exclude(kind=NotificationKind.CONFIRMED).update(send_after=timezone.now() + timedelta(days=9))

    fake = RecordingTelegram({"ok": True, "result": {"message_id": 777}})
    sender.send_due(transport=fake, pause=0)

    # Первая карточка устарела (другая версия записи) и не отправляется; уходит новая.
    assert fake.methods() == ["sendPhoto", "unpinChatMessage", "pinChatMessage"]
    assert "Запись перенесена" in fake.calls[0][1]["caption"]
    assert fake.calls[1][1]["message_id"] == 501
    assert reload(workspace, appointment).client_card_message_id == 777


@pytest.mark.django_db
def test_cancel_unpins_card_and_400_counts_as_done(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(client_card_message_id=501)
        cancel_appointment(
            Appointment.objects.get(pk=appointment.pk), by=Party.BARBER, reason="Заболел", actor_telegram_id=None
        )
    Notification.objects.exclude(kind=NotificationKind.CARD_UNPIN).update(send_after=timezone.now() + timedelta(days=9))

    fake = RecordingTelegram({"ok": False, "error_code": 400, "description": "message to unpin not found"})
    assert sender.send_due(transport=fake, pause=0).sent == 1
    assert fake.calls == [("unpinChatMessage", {"chat_id": user.telegram_id, "message_id": 501})]
    assert reload(workspace, appointment).client_card_message_id is None


@pytest.mark.django_db
def test_card_image_renders_with_and_without_long_names(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    workspace.display_name = "Очень длинное имя мастера, которое не помещается"
    for lang in ("ru", "uz"):
        with tenant.tenant_context(workspace.id):
            data = render_booking_card(appointment, workspace, lang)
        with Image.open(io.BytesIO(data)) as image:
            assert image.format == "JPEG" and image.size == (1200, 630)
    # Карточка — в интерфейсе мастера (D66): у каждого вида свой фон.
    corners = set()
    for theme in Theme:
        workspace.theme = theme
        workspace.plan = Plan(code=PlanCode.MASTER_1 if theme in SALON_THEMES else PlanCode.TARIFF_1)
        with tenant.tenant_context(workspace.id):
            image = Image.open(io.BytesIO(render_booking_card(appointment, workspace, "ru")))
        corners.add(image.getpixel((4, 625)))
    assert len(corners) == len(Theme)


def test_multipart_body_carries_file_and_json_fields() -> None:
    body, content_type = _multipart(
        {"chat_id": 5, "reply_markup": {"a": 1}, "photo": ("c.jpg", b"\xff\xd8", "image/jpeg")}
    )
    boundary = content_type.split("boundary=")[1]
    assert content_type.startswith("multipart/form-data")
    assert b'name="chat_id"\r\n\r\n5\r\n' in body
    assert b'name="reply_markup"\r\n\r\n{"a": 1}\r\n' in body
    assert b'filename="c.jpg"\r\nContent-Type: image/jpeg\r\n\r\n\xff\xd8\r\n' in body
    assert body.endswith(f"--{boundary}--\r\n".encode())


# --- «Получится прийти?» (D37) -------------------------------------------------------------


@pytest.mark.django_db
def test_reminder_24h_asks_and_coming_is_recorded_once(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    reminder = queued(appointment)[NotificationKind.REMINDER_24H]
    assert "Получится прийти?" in reminder.text
    assert [button["callback_data"] for button in reminder.buttons[0]] == [
        f"come:{appointment.id}",
        f"cant:{appointment.id}",
    ]

    replies = client_actions.handle_client_reply(client_profile(user), str(appointment.id), coming=True)
    assert replies[0].text == t("reply_coming", "ru")
    fresh = reload(workspace, appointment)
    assert fresh.client_reply == ClientReply.COMING and fresh.version == appointment.version

    again = client_actions.handle_client_reply(client_profile(user), str(appointment.id), coming=False)
    assert again[0].text == t("already_replied", "ru")
    assert NotificationKind.CLIENT_CANT_COME not in queued(appointment)


@pytest.mark.django_db
def test_cant_come_tells_barber_and_offers_reschedule(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)

    replies = client_actions.handle_client_reply(client_profile(user), str(appointment.id), coming=False)
    assert replies[0].text == t("reply_cant_come_reschedule", "ru")
    assert replies[0].buttons[0][0].value == f"{MINI_APP}?mode=client"

    notice = queued(appointment)[NotificationKind.CLIENT_CANT_COME]
    assert notice.chat_id == workspace.owner.telegram_id
    assert notice.buttons[0][0]["callback_data"] == f"apt_cancel:{appointment.id}"
    fresh = reload(workspace, appointment)
    assert fresh.status == AppointmentStatus.CONFIRMED and fresh.client_reply == ClientReply.CANT_COME


@pytest.mark.django_db
def test_cant_come_without_reschedule_left_asks_to_contact_barber(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(client_reschedule_count=1)
    replies = client_actions.handle_client_reply(client_profile(user), str(appointment.id), coming=False)
    assert replies[0].text == t("reply_cant_come_contact", "ru") and not replies[0].buttons


@pytest.mark.django_db
def test_stranger_cannot_answer_for_someone_elses_appointment(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    stranger = client_user()
    replies = client_actions.handle_client_reply(client_profile(stranger), str(appointment.id), coming=False)
    assert replies[0].text == t("appointment_not_found", "ru")
    assert reload(workspace, appointment).client_reply == ""


# --- «Скоро визит» за 2 часа (D38) -------------------------------------------------------


@pytest.mark.django_db
def test_reminder_2h_has_place_arrival_note_route_and_taxi(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    reminder = queued(appointment)[NotificationKind.REMINDER_2H]
    assert "Чиланзар, 9 квартал" in reminder.text and "Вход со двора" in reminder.text
    assert "На месте:" in reminder.text and "парковка у входа" in reminder.text
    route, taxi = reminder.buttons[0]
    assert route["url"].startswith("https://yandex.uz/maps/")
    assert taxi["url"].startswith("https://3.redirect.appmetrica.yandex.com/route?end-lat=41.311081&end-lon=69.240562")


@pytest.mark.django_db
def test_reminder_2h_without_location_has_no_buttons(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber(located=False)
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    reminder = queued(appointment)[NotificationKind.REMINDER_2H]
    assert reminder.buttons == [] and "На месте:" not in reminder.text


# --- Оценки и отзывы (D40) ----------------------------------------------------------------


@pytest.mark.django_db
def test_completed_visit_asks_for_rating_an_hour_later_and_unpins_card(barber) -> None:  # type: ignore[no-untyped-def]
    _, appointment, user = completed_visit(barber)
    items = queued(appointment)
    request = items[NotificationKind.RATING_REQUEST]
    assert request.chat_id == user.telegram_id
    assert appointment.attendance_marked_at is not None
    assert request.send_after == appointment.attendance_marked_at + timedelta(hours=1)
    assert [button["callback_data"] for button in request.buttons[0]] == [
        f"rate:{rating}:{appointment.id}" for rating in range(1, 6)
    ]
    assert NotificationKind.CARD_UNPIN in items


@pytest.mark.django_db
def test_no_show_gets_no_rating_request(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    move_to_past(workspace, appointment)
    with tenant.tenant_context(workspace.id):
        mark_attendance(Appointment.objects.get(pk=appointment.pk), came=False, actor_telegram_id=None)
    assert NotificationKind.RATING_REQUEST not in queued(appointment)


@pytest.mark.django_db
def test_rating_then_text_review(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, appointment, user = completed_visit(barber)
    profile = client_profile(user)

    thanks = client_actions.handle_rating(profile, f"5:{appointment.id}")
    assert thanks[0].text == t("rating_thanks", "ru", stars="★★★★★")
    assert thanks[0].buttons[0][0].value == "rv_skip"

    saved = client_actions.handle_text(profile, "  Лучший фейд в городе  ")
    assert saved[0].text == t("review_saved", "ru")
    with tenant.tenant_context(workspace.id):
        review = Review.objects.get(appointment=appointment)
    assert (review.rating, review.text) == (5, "Лучший фейд в городе")

    twice = client_actions.handle_rating(profile, f"1:{appointment.id}")
    assert twice[0].text == t("already_rated", "ru")
    # Следующий текст — уже не отзыв, а обычное сообщение.
    assert client_actions.handle_text(profile, "Спасибо")[0].text == t("use_buttons", "ru")


@pytest.mark.django_db
def test_skip_comment_and_foreign_rating_is_refused(barber) -> None:  # type: ignore[no-untyped-def]
    _, appointment, user = completed_visit(barber)
    assert client_actions.handle_rating(client_profile(client_user()), f"5:{appointment.id}")[0].text == t(
        "appointment_not_found", "ru"
    )
    client_actions.handle_rating(client_profile(user), f"4:{appointment.id}")
    assert client_actions.handle_review_skip(client_profile(user))[0].text == t("review_skipped", "ru")
    user.refresh_from_db()
    assert user.pending_action == ""


@pytest.mark.django_db
def test_future_visit_cannot_be_rated(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    replies = client_actions.handle_rating(client_profile(user), f"5:{appointment.id}")
    assert replies[0].text == t("not_rateable", "ru")


@pytest.mark.django_db
def test_rating_is_public_only_from_five_reviews_and_hidden_ones_do_not_count(barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    reviews = []
    for index in range(PUBLIC_RATING_MIN_COUNT):
        appointment = book(
            workspace, service, card(workspace, client_user(), f"К{index}"), at(3, 11 + index), Party.CLIENT
        )
        start = timezone.now() - timedelta(hours=2 * (index + 1))  # визиты в прошлом, не пересекаются
        with tenant.tenant_context(workspace.id):
            Appointment.objects.filter(pk=appointment.pk).update(
                start_at=start,
                end_at=start + timedelta(hours=1),
                blocked_from=start,
                blocked_to=start + timedelta(hours=1),
            )
            appointment = mark_attendance(
                Appointment.objects.get(pk=appointment.pk), came=True, payment_method="cash", actor_telegram_id=None
            )
            reviews.append(rate_visit(appointment, 5 if index else 2))
        if index == PUBLIC_RATING_MIN_COUNT - 2:
            assert public_rating(workspace) is None  # 4 оценки — ещё рано показывать

    summary = public_rating(workspace)
    assert summary is not None and (summary.average, summary.count) == (Decimal("4.4"), 5)

    # Барбер видит свои отзывы.
    barber_api = login(workspace.owner.telegram_id)
    data = barber_api.get("/api/v1/barber/reviews").json()
    assert data["summary"] == {"average": "4.4", "count": 5} and len(data["items"]) == 5
    # Кто и когда оставил отзыв, мастеру не показываем (D69).
    assert set(data["items"][0]) == {"id", "rating", "text", "service_name", "hidden"}


@pytest.mark.django_db
def test_admin_hides_review_and_it_leaves_the_rating(barber, login, settings) -> None:  # type: ignore[no-untyped-def]
    workspace, appointment, _ = completed_visit(barber)
    with tenant.tenant_context(workspace.id):
        review = rate_visit(appointment, 1)
    admin_id = 9_990_001
    settings.ADMIN_TELEGRAM_IDS = frozenset({admin_id})
    admin = login(admin_id)

    url = f"/api/v1/admin/barbers/{workspace.id}/reviews/{review.id}"
    response = admin.post(url, {"hidden": True}, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["items"][0]["hidden"] is True
    with tenant.tenant_context(workspace.id):
        assert rating_summary().count == 0
    listed = admin.get(f"/api/v1/admin/barbers/{workspace.id}/reviews").json()
    assert {"client_name", "visit_at"} <= set(listed["items"][0])  # админу для разбора жалоб видно
    assert listed["items"][0]["hidden_at"] is not None

    barber_api = login(workspace.owner.telegram_id)  # type: ignore[union-attr]
    assert barber_api.post(url, {"hidden": False}, format="json").status_code in (401, 403)


@pytest.mark.django_db
def test_barber_text_still_goes_to_barber_actions(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = barber()
    replies = client_actions.handle_text(barber_profile(workspace), "привет")
    assert replies[0].text == t("use_buttons", workspace.owner.language)


@pytest.mark.django_db
def test_profile_has_arrival_note_and_barber_sees_client_reply(barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    client_actions.handle_client_reply(client_profile(user), str(appointment.id), coming=False)

    api = login(workspace.owner.telegram_id)
    profile = api.patch("/api/v1/barber/profile", {"arrival_note": "Чай и кофе"}, format="json")
    assert profile.status_code == 200 and profile.json()["arrival_note"] == "Чай и кофе"
    day = appointment.start_at.astimezone(at(0, 0).tzinfo).date().isoformat()
    listed = api.get(f"/api/v1/barber/appointments?date_from={day}&date_to={day}").json()
    items = listed if isinstance(listed, list) else listed["appointments"]
    detail = next(item for item in items if item["id"] == str(appointment.id))
    assert detail["client_reply"] == "cant_come" and detail["client_replied_at"]


def test_brand_mark_is_drawn_inside_its_box() -> None:
    from apps.core.brand import icon_image, mark_image

    mark = mark_image(100)
    solid = mark.getchannel("A").point(lambda alpha: 255 if alpha > 128 else 0)  # без полупрозрачного края
    left, top, right, bottom = solid.getbbox() or (0, 0, 0, 0)
    assert (top, bottom) == pytest.approx((3, 97), abs=1) and left > 10 and right < 90
    avatar = icon_image(64, rounded=False, mark_share=0.6)
    assert avatar.size == (64, 64) and avatar.getchannel("A").getextrema() == (255, 255)  # фон непрозрачный


def test_brand_mark_is_the_same_everywhere() -> None:
    """Сайт, приложение, иконки и картинки сервера рисуют один и тот же знак."""
    from apps.core.brand import MARK_PATH

    root = Path(__file__).resolve().parents[2]
    for name in (
        "backend/apps/web/templates/web/mark.svg.html",
        "backend/apps/web/static/web/favicon.svg",
        "miniapp/public/favicon.svg",
        "miniapp/src/ui.tsx",
        "design/logo/salonos-mark.svg",
    ):
        assert MARK_PATH in (root / name).read_text(encoding="utf-8"), name
