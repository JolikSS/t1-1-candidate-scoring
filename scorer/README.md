# Скоринг кандидатов

По умолчанию `POST /scoring-runs` использует профиль `minimal`. Он сравнивает
тексты вакансии и резюме через TF-IDF на основе слов и косинусное сходство на
шкале от 0 до 100. Резюме без текстовых признаков получают `null` и идут в
конце списка. Покрытие навыков выводится отдельно.

При положительном `coverage_weight` итоговый балл учитывает и покрытие навыков.
Профили `expressions-v1` и `lemmas-ru-en-v2` сохраняют поддержку прежней обработки
профессиональных выражений и взвешенного расчёта. У каждого результата
сохраняется версия алгоритма. Формулы описаны в [документации API](../docs/BACKEND.md#формула-и-версии).

Команды оценки и проверки на синтетических данных

```bash
python tools/evaluate_scoring.py docs/examples/benchmark.synthetic.json --profile minimal
python tools/evaluate_scoring.py docs/examples/benchmark.synthetic.json --calibrate
python tools/check_backend.py
```
