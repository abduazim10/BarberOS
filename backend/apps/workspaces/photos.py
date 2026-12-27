"""Загрузка фото барбера и места работы (раздел 8, пункт 10 спецификации).

Что делаем с каждым файлом:
- открываем через Pillow — не картинка или битый файл отклоняется;
- принимаем только JPEG, PNG и WEBP (без SVG и анимаций);
- уменьшаем до 1600 px по длинной стороне и пересохраняем в JPEG —
  при этом пропадают EXIF (в том числе геолокация из телефона) и любое «лишнее» содержимое;
- сохраняем под случайным именем.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.db.models import Max
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.audit.services import record_event
from apps.core.exceptions import DomainError
from apps.core.tenant import require_current_workspace_id
from apps.identity.models import TelegramUser

from .models import WorkspacePhoto

MAX_PHOTOS_PER_WORKSPACE = 6
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_SIDE_PX = 1600
MAX_SOURCE_PIXELS = 40_000_000  # защита от «картинок-бомб» огромного размера
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
JPEG_QUALITY = 85


def add_photo(actor: TelegramUser, upload: UploadedFile) -> WorkspacePhoto:
    """Добавить фото в текущий workspace (контекст tenant уже включён)."""
    if WorkspacePhoto.objects.count() >= MAX_PHOTOS_PER_WORKSPACE:
        raise DomainError("too_many_photos", f"Можно загрузить не больше {MAX_PHOTOS_PER_WORKSPACE} фото")
    content = clean_image(upload)
    next_order = (WorkspacePhoto.objects.aggregate(last=Max("sort_order"))["last"] or 0) + 1
    # workspace_id нужен заранее: из него строится путь к файлу.
    photo = WorkspacePhoto(workspace_id=require_current_workspace_id(), sort_order=next_order)
    photo.image.save("photo.jpg", content, save=False)  # имя заменит workspace_photo_path
    photo.save()
    record_event(
        action="workspace_photo.added",
        actor_telegram_id=actor.telegram_id,
        workspace_id=photo.workspace_id,
        object_type="workspace_photo",
        object_id=str(photo.id),
    )
    return photo


def replace_photo(field: Any, upload: UploadedFile | None) -> None:
    """Заменить (или убрать, если upload=None) единственное фото объекта: услуги или шопа (D62).

    Имя файла каждый раз новое, иначе телефон показывал бы старое фото из кэша. Старый файл
    удаляем после сохранения строки: при откате транзакции он ещё нужен."""
    old_name, storage = field.name, field.storage
    if upload is None:
        field.instance.photo = ""
    else:
        field.save("photo.jpg", clean_image(upload), save=False)
    field.instance.save(update_fields=["photo", "updated_at"])
    if old_name:
        transaction.on_commit(lambda: storage.delete(old_name))


def delete_photo(actor: TelegramUser, photo: WorkspacePhoto) -> None:
    photo_id, workspace_id = photo.id, photo.workspace_id
    photo.image.delete(save=False)
    photo.delete()
    record_event(
        action="workspace_photo.deleted",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace_id,
        object_type="workspace_photo",
        object_id=str(photo_id),
    )


def clean_image(upload: UploadedFile) -> ContentFile:
    if upload.size is None or upload.size > MAX_UPLOAD_BYTES:
        raise DomainError("photo_too_large", "Фото больше 8 МБ")
    try:
        with Image.open(upload) as source:
            if source.format not in ALLOWED_FORMATS:
                raise DomainError("photo_bad_format", "Подходят только JPEG, PNG и WEBP")
            if source.width * source.height > MAX_SOURCE_PIXELS:
                raise DomainError("photo_too_large", "Слишком большое разрешение фото")
            image = ImageOps.exif_transpose(source)  # учесть поворот с телефона до удаления EXIF
            image = image.convert("RGB")
            image.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise DomainError("photo_bad_format", "Файл не похож на фото") from error
    return ContentFile(buffer.getvalue())
