# Проверка гибридного парсера вакансий

Проверка запускает правила, словарь и обученную модель spaCy CNN на 10 вакансиях C01–C10. Найденные навыки сравниваются с эталоном с учётом категории: обязательный или желательный навык.

## Что понадобится

- Актуальная версия репозитория и Python 3.12. Запуск проверен на Windows.
- [Архив `vacancy-control-inputs.zip`](vacancy-control-inputs.zip) из папки `docs/benchmarks`. В нём лежат 10 PDF и эталонный файл `benchmark/reference.json`.
- Архив весов модели `vacancy_skills_cnn_v2.zip`. Положите его в папку «Загрузки» или укажите полный путь к файлу в переменной `$weights`.

## Запуск в Windows

Откройте PowerShell в корне репозитория. Если окружение `.venv` ещё не создано, создайте его:

```powershell
py -3.12 -m venv .venv
```

Установите зависимости:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-skills.txt "thinc==8.3.14"
```

Распакуйте контрольные данные и веса модели, затем запустите замер:

```powershell
$archive = (Resolve-Path -LiteralPath '.\docs\benchmarks\vacancy-control-inputs.zip').Path
$weights = Join-Path $env:USERPROFILE 'Downloads\vacancy_skills_cnn_v2.zip'
$control = Join-Path $env:TEMP 'vacancy-control-c01-c10-hybrid'

Expand-Archive -LiteralPath $archive -DestinationPath $control -Force
Expand-Archive -LiteralPath $weights -DestinationPath $control -Force

$model = Join-Path $control 'model-best'
$report = Join-Path $control 'recall-hybrid.json'

.\.venv\Scripts\python.exe -m tools.evaluate_uploaded_skills "$control\benchmark\reference.json" "$archive" --backend regex --ner-model "$model" -o "$report"
```

Параметр `--backend regex` включает правила и словарь. Параметр `--ner-model` подключает обученную модель spaCy CNN. Переменная `$model` должна указывать на папку `model-best`, в которой находится `config.cfg`.

## Как читать результат

Скрипт выводит `micro_detection` — метрики совпадений без учёта категории навыка. Чтобы вывести `micro_requirements` — метрики с учётом деления на обязательные и желательные навыки, выполните:

```powershell
(Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json).micro_requirements
```

В проверочном прогоне гибридный парсер нашёл **118 из 189** эталонных групп навыков с учётом категории. **Recall — 62,43%, precision — 71,52%.**

Подробный отчёт сохраняется во временной папке в файле `recall-hybrid.json`. Откройте его в том же PowerShell:

```powershell
notepad.exe "$report"
```

В разделе `documents` можно посмотреть совпадения, пропуски и лишние находки по каждой вакансии.

Эти 10 вакансий были отложены при обучении CNN и уже встречались в корпусе разработки парсера. Результат относится к этому набору.