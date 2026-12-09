import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).parent
RES = ROOT / "results"
FIG = ROOT / "figures"
VERSIONS = ["v0-dict", "v1-class", "v2-local", "v3-chunks", "v4-parallel"]
SIZES = ["1m", "10m", "100m"]
SIZE_LABEL = {"1m": "1 млн", "10m": "10 млн", "100m": "100 млн"}

sns.set_theme(style="whitegrid")
tables: list[str] = []
numbers: dict = {}


def table(title: str, df: pd.DataFrame, floatfmt: str = ".3f") -> None:
    tables.append(f"### {title}\n\n{df.to_markdown(index=False, floatfmt=floatfmt)}\n")


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)


def as_version(s: pd.Series) -> pd.Categorical:
    return pd.Categorical(s, categories=VERSIONS, ordered=True)


# 2.1
def load_runs(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["cpu_s"] = df["user_s"] + df["sys_s"] + df["child_user_s"] + df["child_sys_s"]
    df["sys_total_s"] = df["sys_s"] + df["child_sys_s"]
    df["cpu_util"] = df["cpu_s"] / df["wall_s"]
    return df


def main_experiment() -> pd.DataFrame:
    df = load_runs(RES / "main.csv")
    df["version"] = as_version(df["version"])
    g = df.groupby(["version", "size", "rows"], observed=True)
    s = g.agg(median_s=("wall_s", "median"), min_s=("wall_s", "min"),
              q1=("wall_s", lambda x: x.quantile(0.25)), q3=("wall_s", lambda x: x.quantile(0.75)),
              mean_s=("wall_s", "mean"), std_s=("wall_s", "std"), runs=("wall_s", "size"),
              cpu_util=("cpu_util", "mean"), cpu_s=("cpu_s", "median"), sys_s=("sys_total_s", "median"),
              peak_mb=("peak_mb", "max"), file_mb=("file_mb", "first")).reset_index()
    s["iqr_s"] = s["q3"] - s["q1"]
    s["cv_%"] = 100 * s["std_s"] / s["mean_s"]
    s["ns_per_row"] = s["median_s"] / s["rows"] * 1e9
    s["mb_per_s"] = s["file_mb"] / s["median_s"]
    s["sys_share_%"] = 100 * s["sys_s"] / s["cpu_s"]
    s["bytes_per_row"] = s["peak_mb"] * 2**20 / s["rows"]
    s = s.sort_values(["rows", "version"])

    s["step_x"] = s.groupby("rows")["median_s"].shift(1) / s["median_s"]
    s["total_x"] = s["step_x"].fillna(1).groupby(s["rows"]).cumprod()
    s.to_csv(RES / "summary.csv", index=False)

    cols = ["version", "size", "median_s", "min_s", "iqr_s", "cv_%", "ns_per_row", "mb_per_s",
            "cpu_util", "sys_share_%", "peak_mb", "bytes_per_row"]
    table("Сводная таблица (версия × размер)", s[cols], ".2f")
    table("Вклад изменений: ускорение к предыдущей версии (step_x) и к v0 (total_x)",
          s.pivot_table(index="version", columns="size", values=["step_x", "total_x"],
                        observed=True)[[("step_x", z) for z in SIZES] + [("total_x", z) for z in SIZES]]
          .reset_index().set_axis(["version"] + [f"step {z}" for z in SIZES] + [f"total {z}" for z in SIZES],
                                  axis=1), ".2f")
    best = s.dropna(subset=["step_x"]).loc[lambda d: d["size"] == "100m"].sort_values("step_x").iloc[-1]
    numbers["best_step_100m"] = {"version": best["version"], "step_x": round(best["step_x"], 2)}

    scale = []
    for v, grp in s.groupby("version", observed=True):
        k, lgc = np.polyfit(np.log10(grp["rows"]), np.log10(grp["median_s"]), 1)
        b, a = np.polyfit(grp["rows"], grp["median_s"], 1)
        scale.append({"version": v, "k": k, "overhead_s": a, "ns_per_row_marginal": b * 1e9})
    scale = pd.DataFrame(scale)
    table("Масштабирование: наклон k (t ~ n^k), постоянные накладные расходы и предельная стоимость строки",
          scale, ".3f")

    med = df.groupby(["version", "size"], observed=True)["wall_s"].transform("median")
    df["dev_%"] = 100 * (df["wall_s"] / med - 1)
    df["dev_bin"] = pd.cut(df["dev_%"].abs(), bins=[0, 1, 5, 10, np.inf],
                           labels=["<1%", "1–5%", "5–10%", ">10%"], include_lowest=True)
    ct = pd.crosstab(df["version"], df["dev_bin"]).reset_index()
    ct.columns.name = None
    table("Стабильность: число запусков по отклонению от медианы своей конфигурации", ct, ".0f")
    worst = s.sort_values("cv_%", ascending=False).head(3)[["version", "size", "cv_%", "iqr_s"]]
    table("Конфигурации с наибольшим разбросом", worst, ".2f")

    metrics = ["wall_s", "cpu_s", "sys_total_s", "peak_mb", "cpu_util"]
    pooled = df[metrics].corr()
    dev = df[metrics] / df.groupby(["version", "size"], observed=True)[metrics].transform("median") - 1
    corr = dev.corr()
    table("Корреляция по всем запускам сразу (смешаны версии и размеры, для сравнения)",
          pooled.reset_index(names="metric"), ".2f")
    table("Корреляция отклонений от медианы своей конфигурации (65 запусков, 15 конфигураций)",
          corr.reset_index(names="metric"), ".2f")
    numbers["corr_within"] = corr.round(2).to_dict()

    fig, ax = plt.subplots(figsize=(7, 4))
    low = df[df["size"] == "10m"].groupby("version", observed=True)["wall_s"].agg(["median", "min", "max"])
    ax.bar(low.index.astype(str), low["median"], yerr=[low["median"] - low["min"], low["max"] - low["median"]],
           capsize=4, color="tab:blue")
    ax.bar_label(ax.containers[1], fmt="%.2f", padding=3)
    ax.set(ylabel="Время, с", xlabel="Версия", title="Время обработки 10 млн строк (медиана, min–max)")
    save(fig, "01_bar_10m.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    sns.boxplot(data=df, x="version", y="dev_%", hue="size", ax=ax, fliersize=0)
    sns.stripplot(data=df, x="version", y="dev_%", hue="size", dodge=True, ax=ax, palette="dark:black",
                  size=3, legend=False)
    ax.set(xlabel="Версия", ylabel="Отклонение от медианы, %",
           title="Разброс запусков относительно медианы конфигурации")
    ax.legend(title="Строк")
    save(fig, "02_stability_box.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    sns.lineplot(data=df, x="rows", y="wall_s", hue="version", marker="o", estimator="median",
                 errorbar=("pi", 50), ax=ax)
    ax.set(xscale="log", yscale="log", xlabel="Строк в файле", ylabel="Время, с",
           title="Масштабирование по размеру файла (медиана и IQR)")
    save(fig, "03_scaling_loglog.png")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    sns.scatterplot(data=s, x="peak_mb", y="median_s", hue="version", size="rows", sizes=(40, 250), ax=ax)
    ax.set(xscale="log", yscale="log", xlabel="Пиковая память, МБ", ylabel="Время (медиана), с",
           title="Время и пиковая память")
    ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(1, 1))
    save(fig, "07_scatter_mem_time.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    sns.lineplot(data=s, x="version", y="total_x", hue="size", marker="o", ax=ax)
    ax.axhline(1, color="grey", lw=1)
    ax.set(xlabel="Шаг оптимизации", ylabel="Ускорение относительно v0, раз",
           title="Накопленное ускорение по шагам оптимизации", ylim=(0, None))
    ax.legend(title="Строк")
    save(fig, "09_cumulative_speedup.png")

    fig, ax = plt.subplots(figsize=(5, 4))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="vlag", vmin=-1, vmax=1, ax=ax)
    ax.set_title("Корреляция отклонений внутри конфигурации")
    save(fig, "05b_corr_heatmap.png")
    return s


# 2.2
def variants() -> None:
    df = load_runs(RES / "variants.csv")
    s = (df.groupby(["experiment", "variant", "size", "chunk_mb"], observed=True)
           .agg(median_s=("wall_s", "median"), iqr_s=("wall_s", lambda x: x.quantile(.75) - x.quantile(.25)),
                peak_mb=("peak_mb", "max"), runs=("wall_s", "size")).reset_index())
    chunk = s[s["experiment"] == "chunk"].sort_values(["size", "chunk_mb"])
    table("Размер блока чтения v3 (время и память)", chunk[["size", "chunk_mb", "median_s", "iqr_s", "peak_mb"]], ".2f")
    opt = chunk.loc[chunk.groupby("size")["median_s"].idxmin(), ["size", "chunk_mb", "median_s", "peak_mb"]]
    table("Оптимальный размер блока по медиане времени", opt, ".2f")
    numbers["chunk_opt"] = opt.to_dict("records")

    base = chunk[(chunk["size"] == "10m") & (chunk["chunk_mb"] == 64)]["median_s"].iloc[0]
    other = s[s["experiment"].isin(["parse", "read", "slots"])].copy()
    other = pd.concat([pd.DataFrame([{"experiment": "base", "variant": "v3 split + read (64 МБ)",
                                      "size": "10m", "median_s": base}]), other], ignore_index=True)
    table("Варианты разбора, чтения и __slots__ (10 млн строк)", other[["experiment", "variant", "median_s", "iqr_s", "peak_mb"]], ".2f")

    g = sns.catplot(data=df[df["experiment"] == "chunk"], x="chunk_mb", y="wall_s", col="size", kind="box",
                    sharey=False, height=3.2, aspect=1.2)
    g.set_axis_labels("Размер блока, МБ", "Время, с")
    g.set_titles("{col_name} строк")
    g.figure.suptitle("v3: время при разном размере блока чтения", y=1.03)
    g.savefig(FIG / "04_variants_chunk_facet.png", dpi=150)
    plt.close(g.figure)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    c10 = chunk[chunk["size"] == "10m"]
    axes[0].plot(c10["chunk_mb"], c10["median_s"], marker="o", color="tab:blue")
    axes[0].set(xscale="log", xlabel="Размер блока, МБ", ylabel="Время, с", ylim=(0, None),
                title="Время (10 млн строк)")
    axes[1].plot(c10["chunk_mb"], c10["peak_mb"], marker="o", color="tab:red")
    axes[1].set(xscale="log", xlabel="Размер блока, МБ", ylabel="Пиковая память, МБ", ylim=(0, None),
                title="Память (10 млн строк)")
    save(fig, "04b_chunk_time_memory.png")

    cb = pd.read_csv(RES / "chunkbench.csv").pivot(index="chunk_mb", columns="step", values="ns_per_row")
    cb = cb[["splitlines", "parse", "aggregate", "sys_ns_per_row", "page_faults_per_1k_rows"]].reset_index()
    table("v3 по шагам при разном размере блока (64 МБ данных в одном процессе, нс на строку)", cb, ".1f")
    ls = pd.read_csv(RES / "listsum.csv")
    ls = ls[ls["n"] >= 10**5]
    lt = ls.pivot(index="n", columns="keys", values="ns_per_element").add_prefix("ключей: ").reset_index()
    lt.insert(1, "данных, МБ", lt["n"] * 32 / 2**20)
    table("sum() по спискам float: один список против 411 списков вперемешку (нс на элемент)", lt, ".1f")

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for col, lbl in [("splitlines", "splitlines"), ("aggregate", "агрегация (from_values)"),
                     ("sys_ns_per_row", "время ядра (sys)")]:
        axes[0].plot(cb["chunk_mb"], cb[col], marker="o", label=lbl)
    axes[0].set(xscale="log", xlabel="Размер блока, МБ", ylabel="нс на строку", ylim=(0, None),
                title="Шаги v3, которые дорожают с ростом блока")
    axes[0].legend(fontsize=8)
    for k, grp in ls.groupby("keys"):
        axes[1].plot(grp["n"] * 32 / 2**20, grp["ns_per_element"], marker="o",
                     label="1 список" if k == 1 else "411 списков вперемешку (как в v3)")
    axes[1].axvline(16, color="grey", ls="--", lw=1)
    axes[1].text(16, 1, " L3 = 16 МБ", color="grey", fontsize=8)
    axes[1].set(xscale="log", xlabel="Объём данных, МБ", ylabel="нс на элемент", ylim=(0, None),
                title="sum() по спискам float")
    axes[1].legend(fontsize=8)
    save(fig, "04d_chunk_steps_cache.png")

    v = df[df["experiment"].isin(["parse", "read", "slots"]) |
           ((df["experiment"] == "chunk") & (df["size"] == "10m") & (df["chunk_mb"] == 64))].copy()
    v.loc[v["experiment"] == "chunk", "variant"] = "v3 split + read"
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.barplot(data=v, x="variant", y="wall_s", estimator="median", errorbar=("pi", 100), ax=ax,
                color="tab:blue")
    ax.set(xlabel="Вариант", ylabel="Время, с", title="Варианты реализации, 10 млн строк (медиана, min–max)")
    ax.tick_params(axis="x", rotation=15)
    save(fig, "04c_variants_other.png")


# 2.3
def phases() -> pd.DataFrame:
    df = pd.read_csv(RES / "phases.csv")
    loop = df.groupby(["version", "size", "stage"])["phase_loop"].median().unstack("stage")
    out = df[df["stage"] == "full"].groupby(["version", "size"])["phase_output"].median()
    ph = pd.DataFrame({
        "чтение": loop["read"],
        "разбор": loop["parse"] - loop["read"],
        "агрегация": loop["aggregate"] - loop["parse"],
        "вывод": out,
    }).reset_index()
    ph["version"] = as_version(ph["version"])
    ph = ph.sort_values(["size", "version"])
    total = ph[["чтение", "разбор", "агрегация", "вывод"]].sum(axis=1)
    for c in ["чтение", "разбор", "агрегация", "вывод"]:
        ph[f"{c}, %"] = 100 * ph[c] / total
    table("Фазы (perf_counter, медианы; с и доли)", ph, ".3f")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, size in zip(axes, ["1m", "10m"]):
        part = ph[ph["size"] == size].set_index("version")[["чтение", "разбор", "агрегация", "вывод"]].clip(lower=0)
        part.plot.bar(stacked=True, ax=ax, rot=15)
        ax.set(xlabel="Версия", ylabel="Время, с", title=f"Фазы, {SIZE_LABEL[size]} строк")
    save(fig, "06_phases_stacked.png")
    return ph


def profiles() -> pd.DataFrame:
    prof = pd.read_csv(RES / "profiles.csv")
    prof["share"] = prof["tottime"] / prof.groupby("version")["tottime"].transform("sum")
    top = prof.sort_values("tottime", ascending=False).groupby("version").head(5)
    top = top.assign(version=as_version(top["version"])).sort_values(["version", "tottime"],
                                                                     ascending=[True, False])
    table("Профиль cProfile, 5 функций с наибольшим tottime в каждой версии (10 млн строк)",
          top[["version", "func", "ncalls", "tottime", "share"]], ".3f")
    funcs = prof.groupby("func")["share"].max().sort_values(ascending=False).head(12).index
    heat = prof[prof["func"].isin(funcs)].pivot_table(index="func", columns="version", values="share",
                                                     aggfunc="sum", fill_value=0)[VERSIONS]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    sns.heatmap(heat, annot=True, fmt=".0%", cmap="rocket_r", cbar=False, ax=ax)
    ax.set(xlabel="Версия", ylabel="", title="Доля функции в собственном времени версии (cProfile, 10 млн)")
    save(fig, "05_profile_heatmap.png")
    return prof


# 2.4
def classes(summary: pd.DataFrame) -> None:
    m = pd.read_csv(RES / "micro.csv")
    mem = pd.read_csv(RES / "micro_memory.csv")
    ms = m.groupby("method", sort=False)["ns_per_update"].agg(median_ns="median", min_ns="min").reset_index()
    ms = ms.merge(mem, on="method")
    table("Микробенчмарки: обновление статистики одним значением (нс, без пустого цикла) и память на объект", ms, ".1f")

    ag = pd.read_csv(RES / "aggbench.csv")
    a = ag.groupby("method", sort=False)["ns_per_row"].median()
    base = a["только цикл и dict.get"]
    at = pd.DataFrame({"способ": a.index, "нс на строку": a.values, "сверх цикла и get": a.values - base})
    table("Агрегация 1 млн пар (станция, значение) из реального файла, 411 ключей (медиана 15 серий)", at, ".1f")
    eff = pd.DataFrame([
        {"эффект": "атрибуты класса вместо индексов списка (код в цикле)",
         "нс на строку": a["класс, код в цикле"] - a["list, код в цикле (v0)"]},
        {"эффект": "вызов метода update вместо кода в цикле",
         "нс на строку": a["класс, метод update"] - a["класс, код в цикле"]},
        {"эффект": "StationStats вместо простого класса (проверка count == 0)",
         "нс на строку": a["StationStats.update (v2)"] - a["класс, метод update"]},
        {"эффект": "лишний float() в update (v1)",
         "нс на строку": a["StationStats.update + float() (v1)"] - a["StationStats.update (v2)"]},
    ])
    table("Разложение разницы между списком и классом", eff, ".1f")

    var = load_runs(RES / "variants.csv")
    sl = var[var["experiment"] == "slots"].groupby("variant")["wall_s"].median()
    ns = summary.set_index(["version", "size"])["ns_per_row"]
    micro = ms.set_index("method")["median_ns"]
    real = pd.DataFrame([
        {"сравнение": "v2-local − v0-dict (StationStats.update против списка)",
         "программа 10 млн": ns["v2-local", "10m"] - ns["v0-dict", "10m"],
         "программа 100 млн": ns["v2-local", "100m"] - ns["v0-dict", "100m"],
         "агрегация (aggbench)": a["StationStats.update (v2)"] - a["list, код в цикле (v0)"],
         "timeit, 1 объект": micro["StationStats (лаба 2)"] - micro["list [min,sum,max,n] (v0)"]},
        {"сравнение": "v1-class − v0-dict (то же + лишний float())",
         "программа 10 млн": ns["v1-class", "10m"] - ns["v0-dict", "10m"],
         "программа 100 млн": ns["v1-class", "100m"] - ns["v0-dict", "100m"],
         "агрегация (aggbench)": a["StationStats.update + float() (v1)"] - a["list, код в цикле (v0)"],
         "timeit, 1 объект": np.nan},
        {"сравнение": "__slots__ (v1-class − v1-noslots)",
         "программа 10 млн": (sl["v1-class"] - sl["v1-noslots"]) / 1e7 * 1e9,
         "программа 100 млн": np.nan, "агрегация (aggbench)": np.nan,
         "timeit, 1 объект": micro["класс + __slots__"] - micro["класс"]},
    ])
    table("Цена класса: программа против бенчмарков (нс на строку)", real, ".1f")
    numbers["class_effects"] = eff.round(1).to_dict("records")

    fig, ax = plt.subplots(figsize=(8, 3.8))
    sns.barplot(data=ag, x="ns_per_row", y="method", estimator="median", errorbar=("pi", 50), ax=ax,
                color="tab:blue")
    ax.set(xlabel="нс на строку (медиана, IQR по 15 сериям)", ylabel="",
           title="Агрегация реальных данных разными способами")
    save(fig, "10c_aggbench.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    sns.barplot(data=m, x="ns_per_update", y="method", estimator="median", errorbar=("pi", 100), ax=ax,
                color="tab:blue")
    ax.set(xlabel="Время обновления, нс (медиана, min–max по 7 сериям)", ylabel="",
           title="Микробенчмарк способов хранения статистики")
    save(fig, "10b_microbench.png")


# 2.5
def dictsize() -> None:
    df = load_runs(RES / "dictsize.csv")
    s = df.groupby(["version", "stations"])["wall_s"].median().unstack("version")
    rel = (s / s.loc[10]).add_suffix(" (к 10 станциям)")
    k = {v: np.polyfit(np.log10(s.index), np.log10(s[v]), 1)[0] for v in s.columns}
    table("Время от числа станций (медиана, с; 10 млн строк)",
          pd.concat([s, rel], axis=1).reset_index(), ".3f")
    numbers["dictsize_slope"] = {v: round(x, 3) for v, x in k.items()}
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.lineplot(data=df, x="stations", y="wall_s", hue="version", marker="o", estimator="median",
                 errorbar=("pi", 100), ax=ax)
    ax.set(xscale="log", xlabel="Число станций (ключей словаря)", ylabel="Время, с", ylim=(0, None),
           title="Время от размера словаря, 10 млн строк (медиана, min–max)")
    save(fig, "11_dictsize.png")


# 2.6
def trace() -> None:
    tr = pd.read_csv(RES / "trace.csv")
    tr["cpu_util"] = tr.groupby("version")["cpu_s"].diff() / tr.groupby("version")["t"].diff()
    tr["cpu_smooth"] = tr.groupby("version")["cpu_util"].transform(lambda x: x.rolling(5, min_periods=1).mean())
    stat = tr.groupby("version").agg(duration_s=("t", "max"), cpu_util_mean=("cpu_util", "mean"),
                                     cpu_util_max=("cpu_smooth", "max"), rss_max_mb=("rss_mb", "max"),
                                     procs_max=("procs", "max")).reset_index()
    table("Ресурсы во времени (10 млн строк)", stat, ".2f")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax1, (v, grp) in zip(axes, tr.groupby("version")):
        ax1.plot(grp["t"], 100 * grp["cpu_smooth"], color="tab:blue")
        ax1.set(xlabel="Время от запуска, с", ylabel="Загрузка CPU, % (100% = 1 ядро)", title=v, ylim=(0, None))
        ax1.yaxis.label.set_color("tab:blue")
        ax2 = ax1.twinx()
        ax2.plot(grp["t"], grp["rss_mb"], color="tab:red")
        ax2.set_ylabel("Память (RSS), МБ", color="tab:red")
        ax2.set_ylim(0, None)
        ax2.grid(False)
    save(fig, "08_trace_cpu_memory.png")


# 2.7
def parallel() -> None:
    df = load_runs(RES / "parallel.csv")
    s = df.groupby(["size", "workers"]).agg(median_s=("wall_s", "median"), cpu_s=("cpu_s", "median"),
                                            sys_s=("sys_total_s", "median")).reset_index()
    t1 = s[s["workers"] == 1].set_index("size")["median_s"]
    w1 = s[s["workers"] == 1].set_index("size")["cpu_s"]
    s["S"] = s["size"].map(t1) / s["median_s"]
    s["E"] = s["S"] / s["workers"]
    s["W/W1"] = s["cpu_s"] / s["size"].map(w1)
    s["U"] = s["cpu_s"] / (s["workers"] * s["median_s"])
    s["N·U"] = s["workers"] * s["U"]
    table("Параллельность v4: S(N), E(N), суммарное CPU-время W(N) и загрузка U(N) = W/(N·t); E = U / (W/W1)",
          s, ".2f")
    numbers["parallel"] = s.round(3).to_dict("records")

    cp = pd.read_csv(RES / "copies.csv")
    cp["cpu_s"] = cp["user_s"] + cp["sys_s"]
    c = cp.groupby(["workload", "copies"]).agg(cpu_per_copy_s=("cpu_s", "median"),
                                               wall_s=("wall_s", "median")).reset_index()
    c["W/W1"] = c["cpu_per_copy_s"] / c["workload"].map(c[c["copies"] == 1].set_index("workload")["cpu_per_copy_s"])
    table("k независимых однопроцессных запусков одновременно (10 млн строк каждый): CPU-время одной копии",
          c, ".2f")

    one = load_runs(RES / "v4single.csv")
    one = (one.groupby(["size", "variant"], sort=False)
              .agg(median_s=("wall_s", "median"), min_s=("wall_s", "min"), max_s=("wall_s", "max"),
                   peak_mb=("peak_mb", "max")).reset_index())
    table("Один сеанс: v3 (блок 64 МБ и блок как у v4) против v4 с одним процессом", one, ".2f")

    summary = pd.read_csv(RES / "summary.csv").set_index(["version", "size"])
    dec = []
    for size in ["10m", "100m"]:
        o = one[one["size"] == size].set_index("variant")["median_s"]
        sz = s[s["size"] == size].set_index("workers")
        dec.append({"size": size,
                    "без параллельности: v3 / v4(N=1), один сеанс": o["v3, блок 64 МБ"] / o["v4, N = 1"],
                    "параллельность: v4(1) / v4(16), один сеанс (2.7)": sz.loc[1, "median_s"] / sz.loc[16, "median_s"],
                    "v3 / v4 из 2.1": summary.loc[("v3-chunks", size), "median_s"]
                                      / summary.loc[("v4-parallel", size), "median_s"],
                    "v4(N=1) в 2.7 / в этом сеансе": sz.loc[1, "median_s"] / o["v4, N = 1"]})
    dec = pd.DataFrame(dec)
    table("Ускорение v3 → v4: без параллельности и за счёт параллельности", dec, ".2f")
    numbers["v4_decomposition"] = dec.round(3).to_dict("records")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    ax = axes[0]
    sns.lineplot(data=s, x="workers", y="S", hue="size", marker="o", ax=ax)
    n = np.arange(1, s["workers"].max() + 1)
    ax.plot(n, n, "--", color="grey", label="идеал S(N) = N")
    for size, grp in s.groupby("size"):
        ax.plot(grp["workers"], grp["N·U"], ":", marker=".",
                label=f"{size}: S, если бы W не росло (N·U)")
    ax.set(xlabel="Число процессов N", ylabel="Ускорение S(N) = t(1) / t(N)",
           title="v4: ускорение от числа процессов", ylim=(0, None))
    ax.legend(fontsize=8, title="Строк")
    ax = axes[1]
    for size, grp in s.groupby("size"):
        ax.plot(grp["workers"], grp["W/W1"], marker="o", label=f"v4 {size}: N процессов")
    for wl, grp in c.groupby("workload"):
        ax.plot(grp["copies"], grp["W/W1"], marker="s", ls="--", label=f"{wl}: k копий (10m)")
    ax.axvline(8, color="grey", lw=1)
    ax.text(8, 1.02, " 8 физ. ядер", color="grey", fontsize=8)
    ax.set(xlabel="Число одновременно работающих процессов", ylabel="CPU-время на ту же работу, к 1 процессу",
           title="Рост CPU-времени при занятых ядрах")
    ax.legend(fontsize=8)
    save(fig, "12_parallel_speedup.png")


def main() -> None:
    FIG.mkdir(exist_ok=True)
    summary = main_experiment()
    variants()
    phases()
    profiles()
    classes(summary)
    dictsize()
    trace()
    parallel()
    machine = json.loads((RES / "machine.json").read_text(encoding="utf-8"))
    tables.insert(0, "### Машина\n\n" + pd.DataFrame([machine]).to_markdown(index=False) + "\n")
    (RES / "tables.md").write_text("\n".join(tables), encoding="utf-8")
    (RES / "numbers.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=2, default=str),
                                      encoding="utf-8")
    print("ok")


if __name__ == "__main__":
    main()
