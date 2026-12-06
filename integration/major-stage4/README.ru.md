# Spyder OS — Major Stage IV, накопительный кандидат

Содержит неизменённые Stage I–III и добавленные Stage IV. Не использовать как прошивку. Предыдущая система уже установлена по сообщению владельца; предоставленный скриншот GitHub подтверждает успешный workflow Foundation 029, а не Stage IV. Не следует считать это аппаратным тестом нового кода.

## Как загрузить в GitHub
Полный архив содержит каталог `spyder-os-main/` и все предыдущие файлы + новые. Распаковать и перенести **содержимое** каталога в checkout того же репозитория, проверить `git diff`, коммитить в отдельную ветку `dev/major-stage4`, не удаляя рабочую версию main. Не загружать полный ZIP под именем `spider-update.zip`: ZIP Installer 029 ограничен 500 entries, запрещает `.github/`, форматирует корневой Rust-код и может нарушить исторические хеши. Workflow нужно добавить обычным Git-коммитом с разрешением изменять workflows, а не с GITHUB_TOKEN этого installer. Если ранее Stage I–III не загружены, используйте весь архив, а не только новые директории.

Workflow `.github/workflows/spyder-major-stage4.yml` (`Spyder Major Stage IV - Integrated ARM64 review`) тестирует исторические модули, все Rust-контуры, SDL ABI, рендеринг Mesa и CLI update. После коммита убедиться, что workflow есть в ветке по умолчанию или запустить из зарегистрированного workflow на ветке разработки; ручной запуск с `build_rootfs=true` запускает подготовку объединённого RootFS. Mac job собирает SwiftUI транспорт. Артефакты:
- `spyder-major-arm64-binaries-REVIEW-ONLY`: 3 бинарника, SHA-256, smoke scenes;
- `spyder-major-arm64-rootfs-REVIEW-ONLY`: ext4 2 GiB с прежней Foundation 029 и новыми бинарниками под `/opt/spyder-major-review/bin/`, результат readback/fsck/ELF;
- `spyder-connect-macos-REVIEW-ONLY`: универсальная `.app` для Intel и Apple Silicon.

Новый RootFS НЕ активирует новый UI и НЕ включает автоустановку. Система по умолчанию остаётся старой, новые компоненты доступны для интеграции и тестов. GPU S9 не проверен. Запуск SDL preview требует подходящего OpenGL контекста; это не production compositor. Компиляция Rust, сборка Docker и физическая приёмка не выполнялись локально, результат CI может потребовать исправлений. Сохранить предыдущий рабочий BOOT/RootFS, не прошивать образ до аппаратной проверки. Перед следующим тестом нужны текущие версия/хеш BOOT, схема томов, доступный recovery и лог запуска. Защищённые данные не вводить.

См. `updates/rust-stage4/docs/STAGE4.ru.md` и `desktop/spyder-connect-review/README.ru.md`.
