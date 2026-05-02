import json
from pathlib import Path

import matplotlib.pyplot as plt


def load_observations(run_dir):
    data = json.loads((Path(run_dir) / "final_info.json").read_text(encoding="utf-8"))
    return data["tfim_exact_diagonalization"]["means"]["observations"]


def plot_gap(rows, output):
    plt.figure(figsize=(6, 4))
    for periodic in [False, True]:
        for n_sites in sorted({row["n_sites"] for row in rows}):
            subset = [row for row in rows if row["periodic"] == periodic and row["n_sites"] == n_sites]
            label = f"N={n_sites}, {'PBC' if periodic else 'OBC'}"
            plt.plot([row["g"] for row in subset], [row["gap"] for row in subset], marker="o", label=label)
    plt.xlabel("Transverse field g")
    plt.ylabel("Gap")
    plt.legend(fontsize=7)
    plt.tight_layout()
    plt.savefig(output, dpi=200)
    plt.close()


def plot_magnetization(rows, output):
    plt.figure(figsize=(6, 4))
    for periodic in [False, True]:
        subset = [row for row in rows if row["periodic"] == periodic and row["n_sites"] == max(r["n_sites"] for r in rows)]
        label = "PBC" if periodic else "OBC"
        plt.plot([row["g"] for row in subset], [row["abs_magnetization_z"] for row in subset], marker="s", label=label)
    plt.xlabel("Transverse field g")
    plt.ylabel("|<Mz>|")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output, dpi=200)
    plt.close()


def main():
    rows = load_observations("run_0")
    plot_gap(rows, "gap_vs_field.png")
    plot_magnetization(rows, "magnetization_vs_field.png")


if __name__ == "__main__":
    main()