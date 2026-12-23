# Работа с исходным кодом ML Course

[Установка для занятий](../README.md) · [Установщики Windows](../installer/README.md) · [Руководство преподавателя](TEACHER.md)

## Запуск из исходников

Вам понадобятся Git и Python 3.10–3.13. Создайте и активируйте виртуальное окружение, затем установите пакет в режиме разработки.

```sh
git clone https://github.com/aicommunity/mlcourse.git
cd mlcourse
python -m pip install -e ".[test]"
python -m mlcourse doctor
python -m mlcourse ui lesson/01.05
```

Команда `doctor` проверяет материалы курса. Во время разработки перезапускайте приложение после изменения файлов. Для запуска в терминале Windows без значка в области уведомлений добавьте `--no-tray`.

Тексты и каталог находятся в [mlcourse/course](../mlcourse/course), модели в [mlcourse/experiments](../mlcourse/experiments), интерфейс в [mlcourse/ui](../mlcourse/ui). Задания и проверки описаны в [problems.py](../mlcourse/problems.py) и [labs.py](../mlcourse/labs.py).

## Данные и диагностика

Чтобы отделить тестовые результаты от учебных, запускайте курс с отдельным профилем. Указывайте тот же каталог для всех команд, которые читают или меняют данные этого профиля.

```sh
python -m mlcourse ui --home ./artifacts/profile
python -m mlcourse status --home ./artifacts/profile
python -m mlcourse journal summary --home ./artifacts/profile
```

Каталог `progress` содержит профиль и базу результатов, `projects` — код, `results` — файлы запусков, `backups` — резервные копии базы. Python выполняет программы с правами текущего пользователя. Запускайте только проверенный код. Для передачи используйте [фильтрованный экспорт журнала](TEACHER.md#диагностика-по-служебному-журналу).

### Локальная диагностика

Настройка `progress/diagnostics.json` независима от базы прогресса и персонального отчёта. Команды `journal full`, `journal technical`, `journal off` выбирают режим. `journal stop-all` также выключает апробацию. `journal state` проверяет состояние. Передавайте каждой команде один и тот же `--home`.

```powershell
python -m mlcourse journal summary --home ./artifacts/profile
python -m mlcourse journal analyze --file ./first.jsonl --file ./second.jsonl
python -m mlcourse journal export --home ./artifacts/profile --run КОД_ЗАПУСКА | Out-File -Encoding utf8 session.jsonl
```

Для ограничения периода доступны `--since` и `--until` в формате ISO 8601. Время v2 в UTC, старое время оставлено без часового пояса. Опции `--include-name` и `--include-email` при экспорте из собственного профиля добавляют отдельную строку контактов. Исходные файлы в `logs` старых версий могут содержать персональные данные. Чтение через `--file` сохраняет старые файлы в исходном виде.

Список допустимых полей задан в `mlcourse/journal_schema.py`. Событие версии 2 получает идентификатор `id`, код профиля `learner`, период `period`, запуск `run`, номер записи `n` и время приёма `t`. У браузера есть время действия `at` в миллисекундах Unix, вкладка `tab`, посещение `visit` и номер `seq`. Порядок приёма может отличаться от порядка действий. Повторно доставленные события той же вкладки определяются по `id`. Неизвестные виды отбрасываются. В повторно загруженном пакете совпадение запуска и номера проверяется отдельно для каждого профиля. У старых файлов без идентификатора анализируйте только заведомо связанные фрагменты вместе.

Проверки выполняют `python -m pytest tests/test_journal.py`, `python -m tools.ui_journal` и `python -m tools.ui_revision` на временных профилях. Для режима с готовым профилем используйте `server.service.journal.configure('full')`. Не добавляйте исходные выгрузки пользователей к тестовым данным.

Чтобы восстановить результаты после сброса, завершите курс. Сохраните текущий файл `progress/learn-v6.sqlite` под другим именем и скопируйте выбранную базу из `backups` на его место.

Для запуска без графической оболочки выполните `python -m mlcourse ui --no-browser --port 8765`. Сервер принимает соединения на `127.0.0.1`. При работе по SSH откройте туннель с помощью `ssh -L 8765:127.0.0.1:8765 user@host` и перейдите на `http://127.0.0.1:8765/` на своём компьютере.

## Проверка и сборка

Выполняйте команды из корня репозитория в активном окружении. Для проверок интерфейса понадобится Chromium.

```sh
python -m playwright install chromium
python -m pytest -q
python installer/verify.py --package
python -m tools.ui_smoke --all
```

Сценарии `tools.ui_frames`, `tools.ui_navigation` и `tools.ui_flow` проверяют состояния моделей, навигацию и прохождение занятий. Для визуальной вычитки используйте `python -m tools.visual_review`.

Команда `python -m build` создаёт wheel и архив исходников в `dist`. Для сборки установщиков Windows следуйте [инструкции для Windows x64](../installer/README.md#сборка-и-проверка).

## Учебные материалы

- [Методика практических заданий](PRACTICE_METHODS.ru.md)
- [Проверки доработок по отзывам и перехода с 0.0.1](REVIEW_CHANGES.ru.md)
- [Указатель по слайдам лекций](../mlcourse/course/slide_review.tsv)
- [Результаты вычитки занятий](COURSE_PROOFREADING.ru.md)
- [Источники данных и лицензии](../mlcourse/course/sources.toml)
