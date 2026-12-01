"""Generate 10 EDA visualizations and save PNGs to frontend/assets/plots."""
import json
import sys
from pathlib import Path

# Add ml/ directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from imblearn.over_sampling import SMOTE
from config import DATA_CLEAN, FEATURES, MODELS, NUMERIC, PLOTS, RANDOM_STATE, SMOTE_RATIO
from preprocessing import encode_type

PLOTS.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(exist_ok=True)
df = pd.read_csv(DATA_CLEAN)
fails = df[df["Target"] == 1]


def save(name):
    plt.tight_layout()
    plt.savefig(PLOTS / f"{name}.png", dpi=130)
    plt.close()


def pie(ax, values, labels, title=""):
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
    ax.set_title(title)


# 1 failure vs non-failure
plt.figure(figsize=(5, 5))
pie(plt.gca(), df["Target"].value_counts().sort_index(), ["Non-Failure", "Failure"], "Failure vs Non-Failure")
save("01_failure_distribution")

# 2 failure causes
plt.figure(figsize=(6, 5))
vc = fails["Failure Type"].value_counts()
pie(plt.gca(), vc.values, vc.index, "Causes involved in machine failures")
save("02_failure_causes")

# 3 correlation heatmap
enc = encode_type(df)
enc["Failure Type"] = df["Failure Type"].astype("category").cat.codes
plt.figure(figsize=(8, 6))
sns.heatmap(enc[FEATURES + ["Target", "Failure Type"]].corr(), annot=True, fmt=".2f", cmap="coolwarm")
plt.title("Feature correlation heatmap")
save("03_correlation_heatmap")

# 4 boxplots
fig, axs = plt.subplots(2, 3, figsize=(12, 6))
for ax, c in zip(axs.flat, NUMERIC):
    sns.boxplot(x=df[c], ax=ax)
axs.flat[-1].axis("off")
fig.suptitle("Numeric features boxplot")
save("04_boxplots")

# 5 + 6 before / after SMOTE (visual illustration only)
X = encode_type(df)[FEATURES]
Xr, yr = SMOTE(sampling_strategy=SMOTE_RATIO, random_state=RANDOM_STATE).fit_resample(X, df["Target"])
fig, axs = plt.subplots(1, 2, figsize=(9, 4))
pie(axs[0], df["Target"].value_counts().sort_index(), ["No Failure", "Failure"], "Before SMOTE")
pie(axs[1], yr.value_counts().sort_index(), ["No Failure", "Failure"], "After SMOTE")
save("05_smote_binary")

Xf, yf = SMOTE(random_state=RANDOM_STATE).fit_resample(encode_type(fails)[FEATURES], fails["Failure Type"])
fig, axs = plt.subplots(1, 2, figsize=(10, 4))
pie(axs[0], vc.values, vc.index, "Original")
pie(axs[1], yf.value_counts().values, yf.value_counts().index, "After resampling")
save("06_smote_failure_types")

# 7 torque distribution
plt.figure(figsize=(7, 4))
sns.histplot(df["Torque"], kde=True, color="skyblue")
plt.title("Distribution of torque")
save("07_torque_kde")

# 8 feature importance (uses deployed model or SVC if not yet trained)
fi_file = MODELS / "feature_importance.json"
metrics_file = MODELS / "metrics.json"
if fi_file.exists():
    deployed_name = "XGB"
    if metrics_file.exists():
        try:
            deployed_name = json.load(open(metrics_file)).get("best", "XGB")
        except Exception:
            pass
    fi_data = json.load(open(fi_file))
    fi = fi_data.get(deployed_name, list(fi_data.values())[0])
    plt.figure(figsize=(7, 4))
    sns.barplot(x=list(fi.keys()), y=list(fi.values()))
    plt.xticks(rotation=30)
    plt.title(f"{deployed_name} feature importance")
    save("08_feature_importance")
else:
    print("Run train.py first, then re-run eda.py to get plot 08")

# 9 failure rate by machine type
plt.figure(figsize=(5, 4))
r = df.groupby("Type")["Target"].mean() * 100
sns.barplot(x=r.index, y=r.values)
plt.ylabel("Failure rate (%)")
plt.title("Machine type-wise failure rate")
save("09_type_failure_rate")

# 10 failure rate by tool wear stage
df["Wear_Level"] = pd.cut(df["Tool wear"], [-1, 50, 100, 200, 300], labels=["Low", "Moderate", "High", "Critical"])
plt.figure(figsize=(6, 4))
sns.barplot(x="Wear_Level", y="Target", data=df)
plt.ylabel("Failure rate")
plt.title("Failure rate by tool wear stage")
save("10_wear_stage")

# numbers for the dashboard stats
json.dump({
    "class_counts": {str(k): int(v) for k, v in df["Target"].value_counts().items()},
    "failure_types": {str(k): int(v) for k, v in vc.items()},
    "type_rate": {str(k): round(float(v), 2) for k, v in r.items()},
    "wear_rate": {str(k): round(float(v), 2) for k, v in (df.groupby("Wear_Level", observed=True)["Target"].mean() * 100).items()},
}, open(MODELS / "stats.json", "w"), indent=2)

print("EDA done. Saved 10 plots to", PLOTS)
