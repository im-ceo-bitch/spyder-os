# Major Activation — Block 01 (REVIEW ONLY)

Новый Rust-контур `core/activation-001` использует существующие модели Shell/Motion/Parallax Stage III и read-only IPC Stage I. В сборке активируется `spyder-native-runtime.socket` (0600, отдельный процесс на запрос, без capabilities). Shell получает RAM, battery, thermal через IPC; CPU из `/proc/stat`. Неудачные запросы не маскируются фиктивными данными. Старые Python-сервисы аппаратного управления оставлены для fallback, полного удаления Python пока нет.

В новой оболочке OpenGL ES 2, 2x logical base buffer, 1/4 logical blur buffers, шрифт DejaVu Sans растеризуется при сборке в GPU-атлас; Python используется только для генерации атласа. Цвета, иконки, отступы — промежуточная реализация, не утверждённый pixel-perfect дизайн. Старый UI остаётся доступен.

Системный drop-in запускает непривилегированный Rust supervisor. `native-review` (по умолчанию только в REVIEW образе) требует character nodes DRM и input, SDL KMSDRM, GLES 2, не software renderer и успешный запрос vsync. Наличие узлов не доказывает поддержку S9. При завершении процесса, ошибке, отсутствии первого heartbeat 20 секунд или остановке heartbeat 10 секунд supervisor завершает и reap дочерний процесс и передаёт управление прежнему launch-shell.sh. При root-owned конфигурации `legacy` всегда используется прежняя оболочка. Watchdog не является доказательством рабочего сенсора, вывода на физический экран или защищённости; зависание в ядре может помешать fallback.

Экран блокировки — только UI preview; реальной аутентификации нет. Физические сенсоры, поворот экрана, GPU S9, suspend, USB, атомарное OTA и rollback разделов остаются блоком 02. Не прошивать. BOOT, разделы, flash_allowed не меняются.

## CI
Заменить `.github/workflows/spider-os-build.yml`, установить patch `spider-update.zip` через прежний ZIP Installer. Оставить `spider-upgrade.yml` без изменений. Новый workflow тестирует Rust, собирает бинарники, запускает GLES smoke (Xvfb/mesa), выполняет реальный IPC socket smoke в disposable Docker и проверяет байты файлов и symlink в ext4. Старые audit manifests и исходники не меняются. Артефакт дополнен activation-001.json, activation-scenes, двумя ARM64 бинарниками. Успех workflow не равен аппаратной приёмке.
