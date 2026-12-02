# Обои PaworaOS

[← PaworaOS](../../README.ru.md) · [English](README.md) · **Русский**

| Коллекция | Файлы | Изображения |
| --- | --- | --- |
| [Brand](Brand/) | Пять PNG, 1920 × 1080 | Orbit (по умолчанию), Moonrise, Paw Trail, Fox, Lavender Waves |
| [Nature](Nature/) | Пять JPEG, 1920 × 1080 | Yosemite, Grand Teton, Grand Canyon, Zion, Olympic |

Фирменные обои подготовлены из сгенерированных концепт-панелей: их кадрировали, масштабировали и привели к палитре PaworaOS. Природные фотографии уже входят в набор: при сборке ISO скачивать их **не нужно**. Авторы, источники, лицензии и изменения перечислены в [CREDITS.txt](CREDITS.txt). Сохраняйте эти сведения при распространении снимков.

## Как восстановить недостающие фотографии

Из этого каталога выполните `python download_nature.py` (на Windows — `py download_nature.py`). Для этого нужны интернет и Pillow (`sudo pacman -S python python-pillow` на Arch или `py -m pip install Pillow` на Windows). Скрипт пропустит существующие JPEG и сохранит недостающие в `Nature/`. Если загрузка не удалась, ссылки `.url` и [список источников](nature-sources.json) помогут найти оригиналы.
