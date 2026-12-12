"""K-means selection/profiling and the optional PCA extension."""
from __future__ import annotations
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score


def kmeans_sweep(Z: np.ndarray, ks, n_init: int, seed: int) -> pd.DataFrame:
    rows = []
    for k in ks:
        km = KMeans(n_clusters=k, n_init=n_init, random_state=seed).fit(Z)
        sizes = np.bincount(km.labels_, minlength=k)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(Z, km.labels_),
                     "min_cluster_size": int(sizes.min()), "min_cluster_share": float(sizes.min() / len(Z)),
                     "max_cluster_share": float(sizes.max() / len(Z))})
    return pd.DataFrame(rows)


def choose_k(sweep: pd.DataFrame, min_k: int, min_share: float) -> tuple[int, str]:
    """Rule fixed before inspecting profiles: among k >= min_k whose smallest cluster has at least
    min_share of customers, choose the k with the highest silhouette."""
    cand = sweep[(sweep.k >= min_k) & (sweep.min_cluster_share >= min_share)]
    k = int(cand.loc[cand.silhouette.idxmax(), "k"])
    best_overall = int(sweep.loc[sweep.silhouette.idxmax(), "k"])
    note = (f"Chosen k={k}: highest silhouette among k>={min_k} with smallest cluster >= {min_share:.0%}. "
            f"Highest silhouette overall is k={best_overall}.")
    return k, note


def fit_final(Z, k, n_init, seed):
    km = KMeans(n_clusters=k, n_init=n_init, random_state=seed).fit(Z)
    return km


def profile_clusters(rfm: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    d = rfm.copy()
    d["cluster"] = labels
    g = d.groupby("cluster")
    p = g.agg(customers=("CustomerID", "size"), recency_median=("Recency", "median"), recency_mean=("Recency", "mean"),
              frequency_median=("Frequency", "median"), frequency_mean=("Frequency", "mean"),
              monetary_median=("Monetary", "median"), monetary_mean=("Monetary", "mean"), monetary_total=("Monetary", "sum"))
    p["customer_share_pct"] = 100 * p.customers / len(d)
    p["sales_share_pct"] = 100 * p.monetary_total / d.Monetary.sum()
    return p.reset_index()


def label_segments(profile: pd.DataFrame) -> dict:
    """Business names assigned AFTER inspecting profiles, by an explicit rule on cluster medians:
    lowest Monetary rank & highest Recency -> 'Lapsed low-value', etc. Done by ranks so it is reproducible."""
    p = profile.set_index("cluster")
    names = {}
    m_rank = p.monetary_median.rank(ascending=False, method="first")
    r_rank = p.recency_median.rank(ascending=True, method="first")   # 1 = most recent
    for c in p.index:
        hi_val = m_rank[c] == 1
        recent = p.recency_median[c] <= p.recency_median.median()
        high_freq = p.frequency_median[c] > p.frequency_median.median()
        if hi_val:
            names[c] = "Top-value loyal customers"
        elif recent and high_freq:
            names[c] = "Active regular customers"
        elif recent:
            names[c] = "Recent mid-value customers"
        else:
            names[c] = "Lapsed / low-engagement customers"
    # make names unique if rule collides
    seen = {}
    for c in sorted(names):
        n = names[c]
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} (cluster {c})"
    return names


def pca_extension(Z: np.ndarray, labels: np.ndarray, seed: int):
    pca = PCA(n_components=3, random_state=seed).fit(Z)
    comp = pca.transform(Z)
    var = pd.DataFrame({"component": ["PC1", "PC2", "PC3"], "explained_variance_ratio": pca.explained_variance_ratio_,
                        "cumulative": np.cumsum(pca.explained_variance_ratio_)})
    load = pd.DataFrame(pca.components_.T, index=["log1p_Recency", "log1p_Frequency", "log1p_Monetary"], columns=["PC1", "PC2", "PC3"]).reset_index(names="feature")
    return comp, var, load


def plot_selection(sweep: pd.DataFrame, k: int, rec, name="kmeans_k_selection"):
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    ax[0].plot(sweep.k, sweep.inertia, "o-", color="#1f77b4"); ax[0].axvline(k, ls="--", color="grey")
    ax[0].set_xlabel("k"); ax[0].set_ylabel("Inertia (within-cluster SS)"); ax[0].set_title("Elbow")
    ax[1].plot(sweep.k, sweep.silhouette, "o-", color="#d62728"); ax[1].axvline(k, ls="--", color="grey")
    ax[1].set_xlabel("k"); ax[1].set_ylabel("Mean silhouette"); ax[1].set_title("Silhouette")
    fig.tight_layout()
    return rec.figure(fig, name, "Inertia and silhouette for k = 2..8.")


def plot_pca(comp, labels, names, var, rec, name="pca_clusters"):
    fig, ax = plt.subplots(figsize=(6.2, 4.6))
    cmap = plt.get_cmap("tab10")
    for c in sorted(set(labels)):
        m = labels == c
        ax.scatter(comp[m, 0], comp[m, 1], s=8, alpha=0.6, color=cmap(c), label=f"{c}: {names[c]}")
    ax.set_xlabel(f"PC1 ({100*var.explained_variance_ratio[0]:.1f}% var)"); ax.set_ylabel(f"PC2 ({100*var.explained_variance_ratio[1]:.1f}% var)")
    ax.legend(fontsize=7, markerscale=2); ax.set_title("PCA of standardised log-RFM coloured by K-means cluster")
    return rec.figure(fig, name, "PCA projection of the clustering features.")


def plot_rfm_hist(rfm, rec, name="rfm_distributions"):
    fig, ax = plt.subplots(2, 3, figsize=(9.5, 5))
    for j, c in enumerate(["Recency", "Frequency", "Monetary"]):
        ax[0, j].hist(rfm[c], bins=40, color="#7aa6c2"); ax[0, j].set_title(f"{c} (raw)")
        ax[1, j].hist(np.log1p(rfm[c]), bins=40, color="#c27a7a"); ax[1, j].set_title(f"log1p({c})")
    fig.tight_layout()
    return rec.figure(fig, name, "RFM distributions before and after log1p.")


def k_profiles(rfm: pd.DataFrame, Z: np.ndarray, ks, n_init: int, seed: int):
    """Original-scale cluster profiles for several k (same K-means settings as the sweep), ordered by
    share of sales, plus the labels so partitions can be cross-tabulated. Used to explain the k choice."""
    out, labels = {}, {}
    for k in ks:
        lab = labels[k] = KMeans(n_clusters=k, n_init=n_init, random_state=seed).fit_predict(Z)
        g = rfm.assign(_l=lab).groupby("_l").agg(customers=("Recency", "size"), recency_median=("Recency", "median"), frequency_median=("Frequency", "median"),
                                                 monetary_median=("Monetary", "median"), monetary_total=("Monetary", "sum"))
        g["customer_share_pct"] = 100 * g.customers / g.customers.sum()
        g["sales_share_pct"] = 100 * g.monetary_total / g.monetary_total.sum()
        out[k] = g.sort_values("sales_share_pct", ascending=False).drop(columns="monetary_total").reset_index(drop=True)
    return out, labels
