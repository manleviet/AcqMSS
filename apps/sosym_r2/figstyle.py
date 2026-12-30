# figstyle.py — house figure style (monospace, grayscale, B&W-safe)
import matplotlib.pyplot as plt

RC = {
    "font.family": "monospace",
    "axes.labelsize": 11, "axes.titlesize": 16,
    "xtick.labelsize": 11, "ytick.labelsize": 11,
    "legend.fontsize": 11,
    "pdf.fonttype": 42, "ps.fonttype": 42,
}
PALETTE    = ["#111111","#222222","#333333","#444444","#555555",
              "#666666","#777777","#888888","#999999"]
MARKERS    = ["o","s","D","^","v",">","<","p","*"]
LINESTYLES = ["-","--","-.",":","-","--","-.",":","-"]
HATCHES    = ["", "///", "...", "xxx", "\\\\\\", "ooo", "++", "**", "||"]

def apply():
    plt.rcParams.update(RC)

def series_style(i):                      # line/scatter series i
    m = MARKERS[i % len(MARKERS)]
    return dict(color=PALETTE[i % len(PALETTE)], marker=m,
                linestyle=LINESTYLES[i % len(LINESTYLES)],
                markersize=10 if m == "*" else 8)

def bar_style(i):                         # bar group i
    return dict(color=PALETTE[i % len(PALETTE)],
                hatch=HATCHES[i % len(HATCHES)], edgecolor="black")

def save(fig, path, data=(), note=""):
    """Save the PDF and its provenance sidecar (<path>.provenance.json)."""
    fig.savefig(path, format="pdf", bbox_inches="tight", pad_inches=0.12)
    _provenance(path, data, note)

# --- provenance: which code and data produced this figure --------------------
import hashlib, inspect, json, os, platform, subprocess
from datetime import datetime

def _sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()

def _provenance(path, data, note):
    script = os.path.abspath(inspect.stack()[2].filename)   # the script that called save()
    here = os.path.dirname(os.path.abspath(path))
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=os.path.dirname(script),
                                  capture_output=True, text=True).stdout.strip() or None
        except OSError:
            return None
    commit, top = git("rev-parse", "--short", "HEAD"), git("rev-parse", "--show-toplevel")
    repo = lambda p: os.path.relpath(p, top) if top else None   # survives copying the PDF to Overleaf
    import matplotlib
    rec = {"schema": 1, "figure": os.path.basename(path),
           "script": os.path.relpath(script, here), "script_repo_path": repo(script),
           "script_sha256": _sha(script),
           "data": [{"path": os.path.relpath(os.path.abspath(d), here),
                     "repo_path": repo(os.path.abspath(d)), "sha256": _sha(d)} for d in data],
           "note": note, "created": datetime.now().isoformat(timespec="seconds"),
           "python": platform.python_version(), "matplotlib": matplotlib.__version__,
           "git_commit": commit}
    with open(path + ".provenance.json", "w") as fh:
        json.dump(rec, fh, indent=2)
