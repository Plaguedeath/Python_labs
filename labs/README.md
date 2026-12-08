# Лабораторная работа №2

```
uv run main.py data/measurements_100k.txt | python data/check.py data/measurements_100k.out
```

Каждая версия — отдельный коммит; копии кода версий лежат в `versions/v1` – `versions/v4`.

## Профилирование исходной версии (v1)

```
uv run python -m cProfile -s tottime versions/v1/main.py measurements_10m.txt | head -20

         30004061 function calls (30004053 primitive calls) in 12.319 seconds

   Ordered by: internal time

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    6.805    6.805   12.315   12.315 main.py:5(main)
 10000000    2.465    0.000    2.465    0.000 stats.py:21(update)
 10000000    1.524    0.000    1.524    0.000 {method 'split' of 'bytes' objects}
 10000006    1.520    0.000    1.520    0.000 {method 'get' of 'dict' objects}
```

Вывод: основное время (≈55 %) уходит на цикл по строкам в `main`, остальное — на `update`,
`split` и `dict.get`, которые вызываются по разу на каждую строку. Узкое место — работа
интерпретатора над каждой строкой, а не чтение файла.

## Версии

Время — лучшее из нескольких запусков (Windows 10, 16 логических ядер, Python 3.13).

| Версия | Коммит | Изменения | 10 млн | 100 млн |
|---|---|---|---|---|
| v1 | `added versions` | Исходная: построчное чтение, `update` на каждую строку | 5.34 с | 49.9 с |
| v2 | `v2: local get, no extra float` | `dict.get` в локальной переменной, убран лишний `float()` в `update` | 4.94 с | 48.2 с |
| v3 | `v3: chunked reading, from_values + merge` | Чтение блоками, значения копятся в списки, `StationStats.from_values` + `merge` | 5.07 с | 50.3 с |
| v4 | `v4: multiprocessing Pool + merge` | `multiprocessing.Pool`: файл делится на части, результаты объединяются `merge` | 1.54 с | 8.56 с |

v2 и v3 почти не влияют на время: число операций интерпретатора на строку остаётся прежним.
v4 обрабатывает строки параллельно в нескольких процессах (у каждого свой GIL) и ускоряет
работу в ≈5.8 раза на 100 млн строк.
