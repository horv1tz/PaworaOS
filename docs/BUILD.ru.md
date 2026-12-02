# Сборка установочных ISO

[← PaworaOS](../README.ru.md) · [English](BUILD.md) · **Русский**

## GitHub Actions

[Сборка ISO](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) запускается вручную или при отправке тега `v*`. Обычные push и pull request запускают [проверку профилей](../.github/workflows/profiles.yml), но не привилегированную сборку образов.

Задание `repository` один раз собирает Calamares, `paru` и `yay` и подписывает пакеты и базу репозитория временным ключом. Оба задания матрицы `iso` проверяют отпечаток ключа и используют один подписанный репозиторий и один образ контейнера Arch, закреплённый по digest. Секреты проекта не нужны. Временный ключ **не заменяет** постоянный ключ выпуска. Образы и контрольные суммы хранятся семь дней; GitHub Release автоматически не создаётся.

## Локальная сборка

Подготовьте отдельную доверенную **ВМ с Arch Linux x86_64**. Нужны файловая система Linux, HTTPS-зеркало в `/etc/pacman.d/mirrorlist` и место для двух целевых систем, Live-среды, кэшей пакетов и ISO. На Windows собирайте внутри ВМ, не в Git Bash и не в общей папке на NTFS.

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

Каждая команда собирает одну Live-редакцию. Каждый ISO в `out/` содержит **оба** образа: `target-gnome.sfs` и `target-kde.sfs`. Отдельный запуск `prepare-profile.sh` создаёт только профиль. Чтобы экономить место, используйте `sudo env PAWORA_COMPACT_BUILD=1 bash scripts/build-iso.sh gnome` (или `kde`): после сжатия промежуточный каталог целевой системы удаляется. Не храните посторонние файлы в `build/`.

Версии пакетов на зеркалах меняются: сборки за разные дни не обязаны побайтово совпадать. Далее — [проверка артефактов и загрузка в ВМ](TESTING.ru.md).
