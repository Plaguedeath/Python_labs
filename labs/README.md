# Лабораторная №2

Версии лежат в `versions/v1`–`versions/v4`.

## Профилирование v1 (10 млн строк)

```
python -m cProfile -s tottime versions/v1/main.py measurements_10m.txt

   ncalls  tottime  cumtime  function
        1    7.434   13.481  main.py:5(main)
 10000000    2.643    2.643  stats.py:21(update)
 10000006    1.713    1.713  {method 'get' of 'dict' objects}
 10000000    1.689    1.689  {method 'split' of 'bytes' objects}
```

Основное время уходит на цикл по строкам в `main`, то есть на работу интерпретатора над каждой строкой.

## Версии

| Версия | Изменения | 10 млн | 100 млн |
|---|---|---|---|
| v1 | Исходная | 5.59 с | 52.1 с |
| v2 | `dict.get` в локальной переменной, без лишнего `float()` в `update` | 5.23 с | 52.0 с |
| v3 | Чтение блоками, `from_values` + `merge` | 5.60 с | 55.1 с |
| v4 | `multiprocessing.Pool` + `merge` | 1.58 с | 9.67 с |
