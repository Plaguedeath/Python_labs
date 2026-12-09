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

    corr = df[["wall_s", "cpu_s", "sys_total_s", "peak_mb", "cpu_util"]].corr()
    table("Корреляция метрик (Пирсон, все запуски)", corr.reset_index(names="metric"), ".2f")

    s10 = s[s["size"] == "10m"]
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
    ax.set_title("Корреляция метрик запусков")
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

    var = load_runs(RES / "variants.csv")
    sl = var[var["experiment"] == "slots"].groupby("variant")["wall_s"].median()
    s10 = summary[summary["size"] == "10m"].set_index("version")["median_s"]
    rows10 = 10_000_000
    micro = ms.set_index("method")["median_ns"]
    real = pd.DataFrame([
        {"сравнение": "класс StationStats вместо списка (v1-class − v0-dict)",
         "реальная программа, нс/строку": (s10["v1-class"] - s10["v0-dict"]) / rows10 * 1e9,
         "микробенчмарк, нс/обновление": micro["StationStats (лаба 2)"] - micro["list [min,sum,max,n] (v0)"]},
        {"сравнение": "__slots__ (v1-class − v1-noslots)",
         "реальная программа, нс/строку": (sl["v1-class"] - sl["v1-noslots"]) / rows10 * 1e9,
         "микробенчмарк, нс/обновление": micro["класс + __slots__"] - micro["класс"]},
    ])
    table("Влияние класса и __slots__: реальная программа против микробенчмарка", real, ".1f")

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
    s = df.groupby(["size", "workers"]).agg(median_s=("wall_s", "median"),
                                            cpu_util=("cpu_util", "mean")).reset_index()
    t1 = s[s["workers"] == 1].set_index("size")["median_s"]
    s["S"] = s["size"].map(t1) / s["median_s"]
    s["E"] = s["S"] / s["workers"]
    amdahl = []
    for size, grp in s.groupby("size"):
        slope, f = np.polyfit(1 / grp["workers"], grp["median_s"] / t1[size], 1)
        amdahl.append({"size": size, "f": f, "1-f": slope, "S_max=1/f": 1 / f if f > 0 else np.inf})
    amdahl = pd.DataFrame(amdahl)
    table("Параллельность v4: ускорение S(N) и эффективность E(N)", s, ".2f")
    table("Закон Амдала: оценка последовательной доли f (регрессия t(N)/t(1) по 1/N)", amdahl, ".3f")
    numbers["amdahl"] = amdahl.to_dict("records")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sns.lineplot(data=s, x="workers", y="S", hue="size", marker="o", ax=ax)
    ax.get_legend().set_title("Строк")
    n = np.arange(1, s["workers"].max() + 1)
    ax.plot(n, n, "--", color="grey", label="идеал S(N) = N")
    for _, r in amdahl.iterrows():
        ax.plot(n, 1 / (r["f"] + (1 - r["f"]) / n), ":", label=f"Амдал, {r['size']}: f = {r['f']:.3f}")
    ax.set(xlabel="Число процессов N", ylabel="Ускорение S(N) = t(1) / t(N)",
           title="v4: ускорение от числа процессов", ylim=(0, None))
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
