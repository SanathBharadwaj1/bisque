"""Rebuild the README chart from the archived Apple contribution sums."""
import argparse
from pathlib import Path

from .verify import read, verify


def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    verify(".")
    groups = read(Path("results/v07/matched.json"))["apple_nb_vs_poisson_by_count"]
    colors = ("#067869", "#557582", "#DD8145")
    ink = "#142F3A"
    labels = ("No executions", "1–9 executions", "10+ executions")
    fig = plt.figure(figsize=(10.8, 3.85), facecolor="white")
    fig.text(.052, .885, "BISQUE    /    AAPL    /    MARCH 12–14, 2025", fontsize=9,
             color=colors[0], weight="bold")
    fig.text(.052, .754, "Where did the negative binomial model gain?", fontsize=19,
             weight="bold", color=ink)
    ax = fig.add_axes([.235, .372, .705, .297])
    ax.set(xlim=(0, 1), ylim=(-.5, 1.5))
    for y, title, key in ((1, "Half-second bins", "bins"), (0, "Net log-score gain", "gain_nats")):
        ax.text(-.018, y, title, ha="right", va="center", color=ink, fontsize=11, weight="bold")
        values = [groups[k][key] for k in ("empty", "one_to_nine", "ten_plus")]
        x = 0.
        for i, v in enumerate(values):
            width = v / sum(values)
            ax.barh(y, width=width, left=x, color=colors[i], height=.72)
            ax.text(x + width / 2, y, f"{width:.1%}", ha="center", va="center",
                    color="white" if i != 2 else ink, fontsize=10.8, weight="bold")
            x += width
    ax.set_axis_off()
    for i, label in enumerate(labels):
        x = .235 + .227 * i
        fig.text(x, .27, "■", color=colors[i], fontsize=13)
        fig.text(x + .023, .273, label, fontsize=10.6, color=ink)
    fig.text(.052, .095, "139,680 bins  •  NB2 vs Poisson at fixed Apple-only means  •  Groups use observed counts after scoring",
             fontsize=9.8, color="#425F69")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("reproduced/v07/bursts.png"))
    plot(p.parse_args().output)
