import io
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "versions"

VERSIONS = {
    "v0-dict": ("6589a71", "lab_1", "лаба 1: словарь списков [min, sum, max, count], без классов"),
    "v1-class": ("84d1190", "labs", "класс StationStats (__slots__), update на каждую строку"),
    "v2-local": ("fda0fe1", "labs", "dict.get в локальной переменной, без лишнего float() в update"),
    "v3-chunks": ("7e1688d", "labs", "чтение блоками 64 МБ, списки значений, from_values + merge"),
    "v4-parallel": ("764c485", "labs", "multiprocessing.Pool по отрезкам файла, merge результатов"),
}


def extract(name: str, commit: str, folder: str) -> None:
    files = [f"{folder}/main.py"]
    has_stats = subprocess.run(
        ["git", "cat-file", "-e", f"{commit}:{folder}/stats.py"], cwd=ROOT.parent, capture_output=True
    ).returncode == 0
    if has_stats:
        files.append(f"{folder}/stats.py")
    data = subprocess.run(
        ["git", "archive", "--format=tar", commit, *files],
        cwd=ROOT.parent, capture_output=True, check=True,
    ).stdout
    dest = OUT / name
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for member in tar.getmembers():
            if member.isfile():
                content = tar.extractfile(member).read()
                (dest / Path(member.name).name).write_bytes(content)


def make_noslots() -> None:
    src, dest = OUT / "v1-class", OUT / "v1-noslots"
    dest.mkdir(exist_ok=True)
    (dest / "main.py").write_bytes((src / "main.py").read_bytes())
    lines = (src / "stats.py").read_text(encoding="utf-8").splitlines(keepends=True)
    (dest / "stats.py").write_text("".join(l for l in lines if "__slots__" not in l), encoding="utf-8")


if __name__ == "__main__":
    for name, (commit, folder, _) in VERSIONS.items():
        extract(name, commit, folder)
        print(name, commit)
    make_noslots()
    print("v1-noslots")
