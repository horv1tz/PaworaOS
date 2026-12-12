# Сборка установочных ISO

Обе редакции получают одну версию по времени UTC создания репозитория пакетов. Для старых репозиториев используется время изменения базы. При совпадении имён сборка сохраняет новые файлы в `out/.publish.*` и завершается с ошибкой. Перенесите предыдущую пару ISO и SHA-256 в архив перед повторной сборкой.

[← PaworaOS](../README.ru.md) · [English](BUILD.md) · **Русский**

## GitHub Actions

[Сборка ISO](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) запускается вручную или при отправке тега `v*`. Обычные push и pull request запускают [проверку профилей](../.github/workflows/profiles.yml), но не привилегированную сборку образов.

Задание `repository` один раз собирает Calamares, `paru`, `yay` и пакеты PaworaOS, затем подписывает пакеты и базу репозитория временным ключом. [Патч Calamares](../scripts/patches/calamares-partition-plan.patch) передаёт установщику список целей разметки для проверки до записи; старый локальный репозиторий без патча нужно пересобрать. Оба задания матрицы `iso` проверяют отпечаток ключа и используют один подписанный репозиторий и один образ контейнера Arch, закреплённый по digest. Секреты проекта не нужны. Временный ключ **не заменяет** постоянный ключ выпуска. Образы и контрольные суммы хранятся семь дней; GitHub Release автоматически не создаётся.

## Локальная сборка в WSL 2

Запустите Docker Desktop в режиме **Linux containers** с бэкендом WSL 2 и включите интеграцию со своим дистрибутивом в **Settings → Resources → WSL Integration**. Подойдёт и доступный из WSL локальный Linux Docker Engine. Если контекст Docker Desktop в WSL показывает локальный канал `npipe`, скрипт обращается к нему через `docker.exe`. Для проверки запустите в WSL `docker info`, а при использовании `npipe` — `docker.exe info`. Нужны Windows на x86_64, интернет и запас места на диске Docker (ориентир — от 50 ГБ свободного места) плюс место для готовых образов.

Из корня репозитория в терминале WSL (не в PowerShell и не в Git Bash):

```bash
bash scripts/build-wsl.sh gnome       # только GNOME
bash scripts/build-wsl.sh kde         # только KDE
bash scripts/build-wsl.sh all         # обе редакции, один репозиторий пакетов
# Необязательно: указать другой родительский каталог для результата
bash scripts/build-wsl.sh all '/mnt/c/Users/USERNAME/Downloads/PaworaOS'
```

Скрипт копирует текущие исходники, включая локальные изменения, во временные Linux-тома Docker: репозиторий можно держать и в `/mnt/c`. Calamares, вспомогательные пакеты и пакеты PaworaOS собираются с одноразовым ключом. Скрипт проверяет поддержку loop-устройств и монтирования заранее, а после сборки проверяет содержимое каждого ISO и его SHA-256. Готовые файлы появляются в новом подкаталоге `out/wsl/`, либо в каталоге, указанном вторым аргументом. Это тестовые образы, не подписанный выпуск.

Этап `mkarchiso` использует `docker run --privileged`: запускайте его только из доверенной копии PaworaOS на своём компьютере. Если проверка loop-устройств не проходит или политика Docker запрещает привилегированные контейнеры, используйте отдельную Arch-ВМ.

## Ручная сборка в Arch Linux

Подготовьте отдельную доверенную **ВМ с Arch Linux x86_64**. Нужны файловая система Linux, HTTPS-зеркало в `/etc/pacman.d/mirrorlist` и место для двух целевых систем, Live-среды, кэшей пакетов и ISO.

### 1. Подготовьте сборочную среду

```bash
sudo pacman -Syu --needed archiso arch-install-scripts base-devel git gnupg \
  squashfs-tools libisoburn python python-pillow python-yaml python-jsonschema polkit-qt6 rust go
git clone https://github.com/horv1tz/PaworaOS.git
cd PaworaOS
bash tests/check-profiles.sh
python tests/test_installer.py
```

### 2. Один раз подпишите локальный репозиторий для обеих редакций

Проверьте закреплённые рецепты AUR в [build-installer-repo.sh](../scripts/build-installer-repo.sh). Для сборки нужен **тестовый ключ** с возможностью подписи, принадлежащий обычному пользователю (при необходимости создайте его через `gpg --full-generate-key`). Полный отпечаток основного ключа выводит `gpg --list-secret-keys --with-fingerprint`. Не копируйте приватный ключ ни в репозиторий, ни в ISO.

```bash
# Выполняйте от обычного пользователя. makepkg может запросить sudo для зависимостей.
KEY='REPLACE_WITH_40_HEX_DIGIT_PRIMARY_FINGERPRINT'
bash scripts/build-installer-repo.sh build/installer-repo "$KEY"
gpg --show-keys --with-fingerprint build/installer-repo/paworaos.gpg
```

Скрипту нужен новый выходной каталог. Сверьте выведенный отпечаток со своим, **прежде чем** добавлять публичный ключ в доверенные в сборочной ВМ:

```bash
sudo pacman-key --add build/installer-repo/paworaos.gpg
sudo pacman-key --lsign-key "$KEY"
```

### 3. Соберите и проверьте образы

```bash
sudo bash scripts/build-iso.sh gnome
sudo bash scripts/build-iso.sh kde
(cd out && sha256sum -c ./*.iso.sha256)
```

Каждая команда собирает одну Live-редакцию. Каждый ISO в `out/` содержит **оба** образа: `target-gnome.sfs` и `target-kde.sfs`. В каждом целевом образе установлены подписанные `pawora-release`, `pawora-branding` и соответствующий пакет настроек (`pawora-settings-gnome` или `pawora-settings-kde`). Если локальный репозиторий был создан до добавления этих пакетов, соберите его заново. Локальный URL сборочного репозитория не попадает в установленную систему. Отдельный запуск `prepare-profile.sh` создаёт только профиль. Чтобы экономить место, используйте `sudo env PAWORA_COMPACT_BUILD=1 bash scripts/build-iso.sh gnome` (или `kde`): после сжатия промежуточный каталог целевой системы удаляется. Не храните посторонние файлы в `build/`.

Версии пакетов на зеркалах меняются: сборки за разные дни не обязаны побайтово совпадать. Далее — [проверка артефактов и загрузка в ВМ](TESTING.ru.md). Для публикации используйте отдельную [процедуру выпуска](RELEASE.ru.md), а не тестовый ключ.

## Где искать исходники

| Путь | Содержимое |
| --- | --- |
| [`profiles/`](../profiles/) | Списки пакетов для Live-среды и устанавливаемых систем |
| [`packages/`](../packages/) | Рецепт пакетов идентификации, оформления и настроек PaworaOS |
| [`overlay/`](../overlay/) и [`live-files/`](../live-files/) | Общие файлы Live-среды и настройки отдельных редакций |
| [`overlay/etc/calamares/`](../overlay/etc/calamares/) и [`overlay/usr/lib/calamares/modules/pawora/`](../overlay/usr/lib/calamares/modules/pawora/) | Конфигурация, интерфейс и модуль установщика PaworaOS |
| [`boot-artwork/`](../boot-artwork/) | Оформление загрузки GRUB и Plymouth |
| [`scripts/`](../scripts/) и [`tests/`](../tests/) | Сборочные скрипты, проверки профилей и ISO, тесты установщика |
