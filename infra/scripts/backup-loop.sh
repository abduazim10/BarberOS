#!/bin/sh
# Ночной бэкап базы и фото (решение D35). Работает в контейнере backup из docker-compose.prod.yml.
# Каждый день в 03:00 (TZ=Asia/Tashkent): pg_dump и архив /media (фото барберов) в /backups,
# файлы старше BACKUP_KEEP_DAYS удаляются.
# Папка backups на диске сервера попадает в снимки хостинга — так копии оказываются ещё и вне сервера.
set -eu

KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"

make_backup() {
  file="/backups/barberos_$(date +%Y-%m-%d_%H%M).dump"
  # -Fc: сжатый формат, из которого можно восстановить и всю базу, и отдельные таблицы.
  if pg_dump --format=custom --file="${file}.part"; then
    mv "${file}.part" "${file}"
    echo "$(date -Iseconds) бэкап готов: ${file} ($(du -h "${file}" | cut -f1))"
  else
    rm -f "${file}.part"
    echo "$(date -Iseconds) ОШИБКА: бэкап не создан" >&2
  fi
  media="/backups/media_$(date +%Y-%m-%d_%H%M).tar.gz"
  if tar -czf "${media}.part" -C /media .; then
    mv "${media}.part" "${media}"
    echo "$(date -Iseconds) архив фото готов: ${media} ($(du -h "${media}" | cut -f1))"
  else
    rm -f "${media}.part"
    echo "$(date -Iseconds) ОШИБКА: архив фото не создан" >&2
  fi
  find /backups \( -name 'barberos_*.dump' -o -name 'media_*.tar.gz' \) -mtime "+${KEEP_DAYS}" -delete
}

while :; do
  now=$(date +%s)
  next=$(date -d "$(date +%Y-%m-%d) 03:00" +%s 2>/dev/null || echo 0)
  [ "${next}" -le "${now}" ] && next=$((next + 86400))
  sleep $((next - now))
  make_backup
done
