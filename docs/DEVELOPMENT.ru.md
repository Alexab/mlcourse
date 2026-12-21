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

Каталог `progress` содержит профиль и базу результатов, `projects` — код, `results` — файлы запусков, `backups` — резервные копии базы. Python выполняет программы с правами текущего пользователя. Запускайте только проверенный код. Перед передачей журнала проверьте имя, почту и пути к файлам. [Как прочитать журнал](TEACHER.md#диагностика-по-служебному-журналу).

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
- [Указатель по слайдам лекций](../mlcourse/course/slide_review.tsv)
- [Результаты вычитки занятий](COURSE_PROOFREADING.ru.md)
- [Источники данных и лицензии](../mlcourse/course/sources.toml)
