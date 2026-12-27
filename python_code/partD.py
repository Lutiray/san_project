"""
Analýza krátkodobého ubytování, cen nemovitostí a bytové výstavby.

Skript vytvořený převodem notebooku partD.ipynb.
Výstupní závěry a interpretační texty z notebooku nejsou zahrnuty.
"""

from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from IPython.display import display
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import RidgeCV, LassoCV
from sklearn.metrics import mean_squared_error

df = pd.read_csv('master.csv')

df25 = df[df['rok'] == 2025].copy() # kraje s prahou

# podíl přenocování nerezidentů na celkovém počtu přenocování
df25["podil_nerezidentu"] = (
    df25["prenoc_nerezidenti"] / df25["prenocovani"]
)

df25_no_praha = df25[df25["praha"] == 0].copy() # kraje bez prahy

print("Počet krajů:", df25["kraj_kod"].nunique())
display(df25.head())

# rozsah hodnot a kraje s nejvyšším podílem
display(
    df25[["kraj_nazev", "podil_nerezidentu"]]
    .sort_values("podil_nerezidentu", ascending=False)
)

sloupce_ke_kontrole = [
    "cena_m2", "mzda", "nezam", "vystavba_1000",
    "zahaj_1000", "prenoc_na_obyv", "dostupnost",
    "prenoc_rezidenti", "prenoc_nerezidenti"
]

display(df25[sloupce_ke_kontrole].describe().T)

# Korelace

def plot_tourism_relationship(data, y_column, y_label):
    fig, ax = plt.subplots(figsize=(9, 6))

    other_regions = data[data["praha"] == 0]
    prague = data[data["praha"] == 1]

    ax.scatter(
        other_regions["prenoc_na_obyv"],
        other_regions[y_column],
        color="steelblue",
        s=75,
    )

    ax.scatter(
        prague["prenoc_na_obyv"],
        prague[y_column],
        color="crimson",
        s=90,
    )

    for _, row in data.iterrows():
        ax.annotate(
            row["kraj_nazev"],
            (row["prenoc_na_obyv"], row[y_column]),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=8,
        )

    ax.set(
        title=f"Přenocování a {y_label} v krajích (2025)",
        xlabel="Přenocování na obyvatele",
        ylabel=y_label,
    )

    plt.tight_layout()
    plt.show()

correlation_columns = [
    "cena_m2", "dostupnost", "vystavba_1000", "zahaj_1000",
    "prenoc_na_obyv", "mzda", "hustota", "nezam",
    "podil_nerezidentu"
]


def correlation_table(data, columns, method):
    return data[columns].corr(method=method)


for method in ["pearson", "spearman"]:
    print(f"{method.capitalize()}ova korelace — Praha zahrnuta")
    display(correlation_table(df25, correlation_columns, method=method).round(2))

    print(f"{method.capitalize()}ova korelace — bez Prahy")
    display(correlation_table(df25_no_praha, correlation_columns, method=method).round(2))

plot_tourism_relationship(df25, "cena_m2", "Cena bytu (Kč/m²)")
plot_tourism_relationship(df25, "vystavba_1000", "Dokončené byty na 1 000 obyvatel")

# Korelace jsou vypočítané v předchozí části skriptu.

## 1. Model ceny bytu
# Porovnání základního modelu (mzda, hustota, nezaměstnanost)
# s rozšířeným modelem doplněným o přenocování na obyvatele.
# Modely se vyhodnocují s Prahou i bez Prahy.

model_columns = ["cena_m2", "mzda", "hustota", "nezam", "prenoc_na_obyv"]
model_data = df25.dropna(subset=model_columns).copy()

if len(model_data) != 14:
    raise ValueError(
        f"Pro model očekávám 14 krajů, ale po odstranění chybějících hodnot jich je {len(model_data)}."
    )

base_predictors = ["mzda", "hustota", "nezam"]
extended_predictors = base_predictors + ["prenoc_na_obyv"]

comparison_rows = []
fitted_models = {}

for sample_name, sample in [
    ("s Prahou", model_data),
    ("bez Prahy", model_data.loc[model_data["praha"].eq(0)]),
]:
    base_model = sm.OLS(
        sample["cena_m2"],
        sm.add_constant(sample[base_predictors]),
    ).fit()
    extended_model = sm.OLS(
        sample["cena_m2"],
        sm.add_constant(sample[extended_predictors]),
    ).fit()

    f_stat, p_value, df_diff = extended_model.compare_f_test(base_model)

    for model_name, model in [
        ("základní", base_model),
        ("rozšířený", extended_model),
    ]:
        comparison_rows.append(
            {
                "vzorek": sample_name,
                "model": model_name,
                "n": int(model.nobs),
                "R2_adj": model.rsquared_adj,
                "AIC": model.aic,
                "BIC": model.bic,
                "ANOVA_F": f_stat if model_name == "rozšířený" else np.nan,
                "ANOVA_p": p_value if model_name == "rozšířený" else np.nan,
                "df_diff": df_diff if model_name == "rozšířený" else np.nan,
            }
        )

    fitted_models[sample_name] = extended_model

display(pd.DataFrame(comparison_rows).round(4))
display(fitted_models["s Prahou"].summary())

# 2. Model bytové výstavby
# vystavba_1000 ~ mzda + hustota + prenoc_na_obyv

construction_columns = [
    "vystavba_1000", "mzda", "hustota", "prenoc_na_obyv"
]
construction_data = df25.dropna(subset=construction_columns).copy()

if len(construction_data) != 14:
    raise ValueError(
        f"Pro model výstavby očekávám 14 krajů, ale po odstranění chybějících hodnot jich je {len(construction_data)}."
    )

construction_predictors = ["mzda", "hustota", "prenoc_na_obyv"]
construction_models = {}
construction_rows = []

for sample_name, sample in [
    ("s Prahou", construction_data),
    ("bez Prahy", construction_data.loc[construction_data["praha"].eq(0)]),
]:
    model = sm.OLS(
        sample["vystavba_1000"],
        sm.add_constant(sample[construction_predictors]),
    ).fit()

    construction_models[sample_name] = model
    construction_rows.append(
        {
            "vzorek": sample_name,
            "n": int(model.nobs),
            "R2": model.rsquared,
            "R2_adj": model.rsquared_adj,
            "AIC": model.aic,
            "BIC": model.bic,
            "F_p": model.f_pvalue,
        }
    )

display(pd.DataFrame(construction_rows).round(4))
display(construction_models["s Prahou"].summary())

display(construction_models["s Prahou"].pvalues)

# významné proměnné
model = construction_models["s Prahou"]

model.pvalues[
    (model.pvalues < 0.05) &
    (model.pvalues.index != "const")
]
display(model.pvalues[(model.pvalues < 0.05) & (model.pvalues.index != "const")])

# Doplňkové metody

## Robustní lineární model
# HuberT: kontrola citlivosti výsledků na odlehlé kraje.

robust_construction_models = {}
robust_construction_rows = []

for sample_name, sample in [
    ("s Prahou", construction_data),
    ("bez Prahy", construction_data.loc[construction_data["praha"].eq(0)]),
]:
    robust_model = sm.RLM(
        sample["vystavba_1000"],
        sm.add_constant(sample[construction_predictors]),
        M=sm.robust.norms.HuberT(),
    ).fit()

    robust_construction_models[sample_name] = robust_model
    robust_construction_rows.append(
        {
            "vzorek": sample_name,
            "n": int(robust_model.nobs),
            "mzda_p": robust_model.pvalues["mzda"],
            "hustota_p": robust_model.pvalues["hustota"],
            "prenoc_na_obyv_p": robust_model.pvalues["prenoc_na_obyv"],
        }
    )

display(pd.DataFrame(robust_construction_rows).round(4))
display(robust_construction_models["s Prahou"].summary())

## Kvadratická regrese
# Přidání kvadratického členu prenoc_na_obyv a porovnání s lineárním modelem.

quadratic_construction_data = construction_data.copy()
quadratic_construction_data["prenoc_na_obyv_sq"] = (
    quadratic_construction_data["prenoc_na_obyv"] ** 2
)

quadratic_predictors = construction_predictors + ["prenoc_na_obyv_sq"]
quadratic_construction_models = {}
quadratic_construction_rows = []

for sample_name, sample in [
    ("s Prahou", quadratic_construction_data),
    ("bez Prahy", quadratic_construction_data.loc[quadratic_construction_data["praha"].eq(0)]),
]:
    linear_model = sm.OLS(
        sample["vystavba_1000"],
        sm.add_constant(sample[construction_predictors]),
    ).fit()
    quadratic_model = sm.OLS(
        sample["vystavba_1000"],
        sm.add_constant(sample[quadratic_predictors]),
    ).fit()

    f_stat, p_value, df_diff = quadratic_model.compare_f_test(linear_model)
    quadratic_construction_models[sample_name] = quadratic_model
    quadratic_construction_rows.append(
        {
            "vzorek": sample_name,
            "n": int(quadratic_model.nobs),
            "R2_adj": quadratic_model.rsquared_adj,
            "ANOVA_F": f_stat,
            "ANOVA_p": p_value,
            "df_diff": df_diff,
            "prenoc_na_obyv_p": quadratic_model.pvalues["prenoc_na_obyv"],
            "prenoc_na_obyv_sq_p": quadratic_model.pvalues["prenoc_na_obyv_sq"],
        }
    )

display(pd.DataFrame(quadratic_construction_rows).round(4))
display(quadratic_construction_models["s Prahou"].summary())

# LOOCV bytové výstavby

# Leave-one-out cross-validation: predikce každého kraje modelem fitovaným na ostatních krajích.

from sklearn.linear_model import LinearRegression

loocv_rows = []
loocv_predictions = {}
loo = LeaveOneOut()

for sample_name, sample in [
    ("s Prahou", construction_data),
    ("bez Prahy", construction_data.loc[construction_data["praha"].eq(0)]),
]:
    y = sample["vystavba_1000"]
    sample_predictions = {}

    for model_name, predictors in [
        ("základní", ["mzda", "hustota"]),
        ("rozšířený", construction_predictors),
    ]:
        pipeline = make_pipeline(StandardScaler(), LinearRegression())
        predictions = cross_val_predict(
            pipeline,
            sample[predictors],
            y,
            cv=loo,
        )
        sample_predictions[model_name] = predictions
        loocv_rows.append(
            {
                "vzorek": sample_name,
                "model": model_name,
                "n": len(y),
                "LOO_RMSE": mean_squared_error(y, predictions) ** 0.5,
            }
        )

    loocv_predictions[sample_name] = sample_predictions

display(pd.DataFrame(loocv_rows).round(4))

# LOOCV modelu ceny bytů

# Porovnání základního a rozšířeného modelu ceny; standardizace probíhá uvnitř každého LOOCV foldu.

price_loocv_rows = []
price_loocv_predictions = {}

for sample_name, sample in [
    ("s Prahou", model_data),
    ("bez Prahy", model_data.loc[model_data["praha"].eq(0)]),
]:
    y = sample["cena_m2"]
    sample_predictions = {}

    for model_name, predictors in [
        ("základní", base_predictors),
        ("rozšířený", extended_predictors),
    ]:
        pipeline = make_pipeline(StandardScaler(), LinearRegression())
        predictions = cross_val_predict(
            pipeline,
            sample[predictors],
            y,
            cv=LeaveOneOut(),
        )
        sample_predictions[model_name] = predictions
        price_loocv_rows.append(
            {
                "vzorek": sample_name,
                "model": model_name,
                "n": len(y),
                "LOO_RMSE": mean_squared_error(y, predictions) ** 0.5,
            }
        )

    price_loocv_predictions[sample_name] = sample_predictions

display(pd.DataFrame(price_loocv_rows).round(4))

# Ridge a LASSO

# Regularizované modely s ekonomickými a demografickými prediktory.
# Standardizace proměnných, výběr alpha vnitřní křížovou validací,
# vnější LOOCV pro odhad predikční chyby RMSE.

regularization_predictors = [
    "mzda",
    "hustota",
    "vystavba_1000",
    "zahaj_1000",
    "nezam",
    "podil_cizincu",
    "saldo_stehov",
    "prenoc_na_obyv",
]
regularization_data = df25.dropna(
    subset=regularization_predictors + ["cena_m2"]
).copy()

regularization_rows = []
regularization_models = {}

for sample_name, sample in [
    ("s Prahou", regularization_data),
    ("bez Prahy", regularization_data.loc[regularization_data["praha"].eq(0)]),
]:
    y = sample["cena_m2"]
    x = sample[regularization_predictors]

    for model_name, estimator in [
        ("Ridge", RidgeCV(alphas=np.logspace(-3, 5, 100))),
        (
            "Lasso",
            LassoCV(
                alphas=np.logspace(-3, 5, 100),
                cv=5,
                max_iter=10000,
                random_state=42,
            ),
        ),
    ]:
        pipeline = make_pipeline(StandardScaler(), estimator)
        pipeline.fit(x, y)

        predictions = cross_val_predict(
            make_pipeline(
                StandardScaler(),
                estimator.__class__(**estimator.get_params()),
            ),
            x,
            y,
            cv=LeaveOneOut(),
        )

        fitted_estimator = pipeline[-1]
        regularization_models[(sample_name, model_name)] = pipeline
        regularization_rows.append(
            {
                "vzorek": sample_name,
                "model": model_name,
                "n": len(y),
                "alpha": fitted_estimator.alpha_,
                "LOO_RMSE": mean_squared_error(y, predictions) ** 0.5,
            }
        )

display(pd.DataFrame(regularization_rows).round(4))
display(
    pd.DataFrame(
        {
            "promenna": regularization_predictors,
            "Ridge_coef": regularization_models[("s Prahou", "Ridge")][-1].coef_,
            "Lasso_coef": regularization_models[("s Prahou", "Lasso")][-1].coef_,
        }
    ).round(4)
)

# Grafické porovnání

price_loocv_table = pd.DataFrame(price_loocv_rows)
regularization_coef_table = pd.DataFrame(
    {
        "promenna": regularization_predictors,
        "Ridge": regularization_models[("s Prahou", "Ridge")][-1].coef_,
        "Lasso": regularization_models[("s Prahou", "Lasso")][-1].coef_,
    }
)
regularization_coef_long = regularization_coef_table.melt(
    id_vars="promenna",
    var_name="model",
    value_name="koeficient",
)

fig, axes = plt.subplots(1, 2, figsize=(15, 6))

sns.barplot(
    data=price_loocv_table,
    x="vzorek",
    y="LOO_RMSE",
    hue="model",
    ax=axes[0],
)
axes[0].set(
    title="LOOCV RMSE modelu ceny",
    xlabel="Vzorek",
    ylabel="RMSE (Kč/m²)",
)

sns.barplot(
    data=regularization_coef_long,
    x="koeficient",
    y="promenna",
    hue="model",
    orient="h",
    ax=axes[1],
)
axes[1].axvline(0, color="black", linewidth=1)
axes[1].set(
    title="Standardizované koeficienty Ridge a Lasso",
    xlabel="Koeficient",
    ylabel="Proměnná",
)

plt.tight_layout()
plt.show()
