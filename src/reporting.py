"""Output helpers: table/figure saving with a registry, run manifest."""
from __future__ import annotations
import hashlib, json, platform, sys, datetime as dt
from pathlib import Path
import yaml
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | Path = None) -> dict:
    path = path or ROOT / "config.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Recorder:
    """Saves outputs and remembers every path so the manifest/report can check them."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.items: list[dict] = []
        for k in ("figures", "tables", "rules", "metrics", "processed_dir", "cache_dir"):
            (ROOT / cfg["paths"][k]).mkdir(parents=True, exist_ok=True)

    def _reg(self, kind, path: Path, caption=""):
        rel = str(path.relative_to(ROOT))
        self.items = [i for i in self.items if i["path"] != rel]
        self.items.append({"kind": kind, "path": rel, "caption": caption})

    def table(self, df: pd.DataFrame, name: str, caption: str = "", index=False) -> Path:
        p = ROOT / self.cfg["paths"]["tables"] / f"{name}.csv"
        df.to_csv(p, index=index)
        self._reg("table", p, caption)
        return p

    def processed(self, df: pd.DataFrame, name: str, index=False) -> Path:
        p = ROOT / self.cfg["paths"]["processed_dir"] / f"{name}.csv"
        df.to_csv(p, index=index)
        self._reg("processed", p)
        return p

    def json(self, obj, name: str, folder="metrics", caption="") -> Path:
        p = ROOT / self.cfg["paths"][folder] / f"{name}.json"
        with open(p, "w") as f:
            json.dump(obj, f, indent=2, default=_jsonable)
        self._reg("json", p, caption)
        return p

    def text(self, txt: str, name: str, folder="rules", caption="") -> Path:
        p = ROOT / self.cfg["paths"][folder] / name
        p.write_text(txt)
        self._reg("text", p, caption)
        return p

    def figure(self, fig, name: str, caption: str = "") -> Path:
        p = ROOT / self.cfg["paths"]["figures"] / f"{name}.png"
        fig.savefig(p, dpi=170, bbox_inches="tight")
        plt.close(fig)
        self._reg("figure", p, caption)
        return p


def _jsonable(o):
    import numpy as np
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp, dt.date, dt.datetime)):
        return str(o)
    return str(o)


def read_json(cfg, name, folder="metrics"):
    with open(ROOT / cfg["paths"][folder] / f"{name}.json") as f:
        return json.load(f)


def versions() -> dict:
    import numpy, scipy, sklearn, matplotlib, mlxtend, openpyxl, yaml as y
    import Orange
    return {
        "python": sys.version.split()[0], "platform": platform.platform(),
        "pandas": pd.__version__, "numpy": numpy.__version__, "scipy": scipy.__version__,
        "scikit-learn": sklearn.__version__, "matplotlib": matplotlib.__version__,
        "mlxtend": mlxtend.__version__, "openpyxl": openpyxl.__version__,
        "Orange3": Orange.__version__, "pyyaml": y.__version__,
    }
