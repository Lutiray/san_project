# Lineární regrese + diagnostika, případně GLM/GAM, polynomy, splajny.
# Mixed-effects model (lmer, náhodný intercept pro kraj) a srovnání s obyčejnou regresí (ANOVA, AIC/BIC).
# Dělení podle času (trénink starší roky, test novější), AR(1) jen jako volitelný bonus.


# Linear regression + diagnostics, optionally GLM/GAM, polynomials, splines.
# Mixed-effects model (lmer, random intercept for region) and comparison with ordinary regression (ANOVA, AIC/BIC).
# Split by time (train older years, test newer), AR(1) only as an optional bonus.


import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson
from statsmodels.stats.anova import anova_lm


DATA_FILE = "master.csv"
OUTPUT_DIR = "C_output"
TRAIN_MAX_YEAR = 2022


def regression_metrics(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    residual = y_true - y_pred
    ss_res = np.sum(residual ** 2)
    ss_total = np.sum((y_true - np.mean(y_true)) ** 2)
    return {
        "RMSE": np.sqrt(np.mean(residual ** 2)),
        "MAE": np.mean(np.abs(residual)),
        "MAPE_%": np.mean(np.abs((y_true - y_pred) / y_true)) * 100,
        "R2": 1 - ss_res / ss_total,
    }


def print_metrics(title, metrics):
    print(title)
    for name, value in metrics.items():
        print(f"  {name}: {value:.4f}")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    df = pd.read_csv(DATA_FILE)

    # Variables available for the full period 2019-2025.
    predictors = [
        "rok",
        "mzda",
        "nezam",
        "obyv",
        "saldo_stehov",
        "podil_cizincu",
        "zahaj_byty",
        "dokonc_byty",
        "hustota",
        "vystavba_1000",
        "zahaj_1000",
    ]
    needed = ["kraj_nazev", "kraj_kod", "cena_m2"] + predictors
    df = df.dropna(subset=needed).copy()

    train = df[df["rok"] <= TRAIN_MAX_YEAR].copy()
    test = df[df["rok"] > TRAIN_MAX_YEAR].copy()
    formula = "cena_m2 ~ " + " + ".join(predictors)

    print(f"Rows: all={len(df)}, train={len(train)}, test={len(test)}")
    print(f"Train years: {sorted(train['rok'].unique())}")
    print(f"Test years: {sorted(test['rok'].unique())}")

    # 1. Basic linear regression.
    ols = smf.ols(formula, data=train).fit()
    ols_hc3 = smf.ols(formula, data=train).fit(cov_type="HC3")

    resid = ols.resid
    fitted = ols.fittedvalues
    influence = ols.get_influence()
    cooks = influence.cooks_distance[0]

    print("\n=== Linear regression ===")
    print(ols_hc3.summary())
    print(f"AIC={ols.aic:.2f}, BIC={ols.bic:.2f}")
    print(f"Adjusted R2={ols.rsquared_adj:.4f}")

    # Nested ANOVA comparison of increasingly rich ordinary OLS models.
    ols_intercept = smf.ols("cena_m2 ~ 1", data=train).fit()
    ols_reduced = smf.ols(
        "cena_m2 ~ rok + mzda",
        data=train,
    ).fit()
    ols_full = ols
    nested_anova = anova_lm(ols_intercept, ols_reduced, ols_full)
    nested_anova.to_csv(
        os.path.join(OUTPUT_DIR, "nested_ols_anova.csv")
    )
    print("\n=== Nested OLS ANOVA ===")
    print(nested_anova.to_string())

    bp_stat, bp_pvalue, _, _ = het_breuschpagan(resid, ols.model.exog)
    print(f"Breusch-Pagan: statistic={bp_stat:.4f}, p-value={bp_pvalue:.4g}")
    print(f"Durbin-Watson: {durbin_watson(resid):.4f}")

    exog = ols.model.exog
    vif = pd.DataFrame({
        "variable": ["Intercept"] + predictors,
        "VIF": [variance_inflation_factor(exog, i) for i in range(exog.shape[1])],
    })
    vif.to_csv(os.path.join(OUTPUT_DIR, "vif.csv"), index=False)
    print("\nVIF (first 10):")
    print(vif.sort_values("VIF", ascending=False).head(10).to_string(index=False))

    ols_pred = ols.predict(test)
    print_metrics("\n=== OLS test performance ===",
                  regression_metrics(test["cena_m2"], ols_pred))

    # 2. Polynomial and spline alternatives.
    poly_formula = formula + " + I(mzda**2) + I(nezam**2)"
    poly = smf.ols(poly_formula, data=train).fit()
    poly_pred = poly.predict(test)
    print_metrics("\n=== Quadratic test performance ===",
                  regression_metrics(test["cena_m2"], poly_pred))
    print(f"Quadratic AIC={poly.aic:.2f}, BIC={poly.bic:.2f}")

    others = " + ".join(p for p in predictors if p != "mzda")
    spline = smf.ols(
        f"cena_m2 ~ 0 + cr(mzda, df=3) + {others}",
        data=train,
    ).fit()
    spline_pred = spline.predict(test)
    print_metrics("\n=== Spline test performance ===",
                  regression_metrics(test["cena_m2"], spline_pred))
    print(f"Spline AIC={spline.aic:.2f}, BIC={spline.bic:.2f}")

    # 3. Mixed-effects model: random intercept for each kraj.
    mixed_train = train.copy()
    mixed_test = test.copy()
    for column in ["rok", "mzda"]:
        mean = mixed_train[column].mean()
        scale = mixed_train[column].std(ddof=0)
        mixed_train[f"{column}_z"] = (mixed_train[column] - mean) / scale
        mixed_test[f"{column}_z"] = (mixed_test[column] - mean) / scale

    mixed_formula = "cena_m2 ~ rok_z + mzda_z"
    mixed = smf.mixedlm(
        mixed_formula,
        data=mixed_train,
        groups=mixed_train["kraj_nazev"],
        re_formula="1",
    )
    mixed_fit = mixed.fit(reml=False, method="lbfgs", maxiter=500)
    print("Converged:", mixed_fit.converged)

    kraj_effect = {
        kraj: effect.iloc[0]
        for kraj, effect in mixed_fit.random_effects.items()
    }
    random_intercept = mixed_test["kraj_nazev"].map(kraj_effect)
    if random_intercept.isna().any():
        raise ValueError("Missing fitted random intercept for one or more test regions.")
    mixed_pred = mixed_fit.predict(mixed_test) + random_intercept
    print("\n=== Mixed-effects model ===")
    print(mixed_fit.summary())
    print_metrics("Mixed-effects test performance",
                  regression_metrics(test["cena_m2"], mixed_pred))

    ordinary_reduced = smf.ols(
        "cena_m2 ~ rok_z + mzda_z",
        data=mixed_train,
    ).fit()
    lr_stat = max(0.0, 2 * (mixed_fit.llf - ordinary_reduced.llf))
    lr_pvalue = 0.5 * stats.chi2.sf(lr_stat, df=1)
    print(
        f"\nOLS-vs-mixed LRT (boundary-corrected): "
        f"statistic={lr_stat:.4f}, p={lr_pvalue:.4g}"
    )
    print("The random-variance test is on a boundary; interpret the p-value cautiously.")
    print(
        f"Ordinary reduced-OLS AIC/BIC: "
        f"{ordinary_reduced.aic:.2f}/{ordinary_reduced.bic:.2f}"
    )
    print(f"Mixed AIC/BIC: {mixed_fit.aic:.2f}/{mixed_fit.bic:.2f}")

    # 4. Optional panel AR(1) bonus: lagged actual price within each kraj.
    ar_data = df.sort_values(["kraj_nazev", "rok"]).copy()
    ar_data["cena_m2_lag1"] = ar_data.groupby("kraj_nazev")[
        "cena_m2"
    ].shift(1)
    ar_train = ar_data[
        ar_data["rok"].between(2020, TRAIN_MAX_YEAR)
    ].dropna(subset=["cena_m2_lag1"])
    ar_test = ar_data[
        ar_data["rok"].between(TRAIN_MAX_YEAR + 1, ar_data["rok"].max())
    ].dropna(subset=["cena_m2_lag1"])

    ar_formula = "cena_m2 ~ cena_m2_lag1 + rok + mzda"
    ar_model = smf.ols(ar_formula, data=ar_train).fit(cov_type="HC3")
    ar_pred = ar_model.predict(ar_test)
    ar_metrics = regression_metrics(ar_test["cena_m2"], ar_pred)

    print("\n=== Optional AR(1) panel bonus ===")
    print(
        "The target is lagged by one year within each kraj "
        "(one-step forecast using actual previous-year prices)."
    )
    print(ar_model.summary())
    print_metrics("AR(1) test performance", ar_metrics)
    print(f"AR(1) AIC={ar_model.aic:.2f}, BIC={ar_model.bic:.2f}")
    ar_data.to_csv(
        os.path.join(OUTPUT_DIR, "panel_ar1_data.csv"),
        index=False,
    )

    # 5. Model comparison.
    model_results = pd.DataFrame({
        "model": ["OLS", "Quadratic", "Spline", "MixedLM", "AR1"],
        "AIC": [ols.aic, poly.aic, spline.aic, mixed_fit.aic, ar_model.aic],
        "BIC": [ols.bic, poly.bic, spline.bic, mixed_fit.bic, ar_model.bic],
        "test_RMSE": [
            regression_metrics(test["cena_m2"], ols_pred)["RMSE"],
            regression_metrics(test["cena_m2"], poly_pred)["RMSE"],
            regression_metrics(test["cena_m2"], spline_pred)["RMSE"],
            regression_metrics(test["cena_m2"], mixed_pred)["RMSE"],
            ar_metrics["RMSE"],
        ],
        "test_MAE": [
            regression_metrics(test["cena_m2"], ols_pred)["MAE"],
            regression_metrics(test["cena_m2"], poly_pred)["MAE"],
            regression_metrics(test["cena_m2"], spline_pred)["MAE"],
            regression_metrics(test["cena_m2"], mixed_pred)["MAE"],
            ar_metrics["MAE"],
        ],
        "test_MAPE_%": [
            regression_metrics(test["cena_m2"], ols_pred)["MAPE_%"],
            regression_metrics(test["cena_m2"], poly_pred)["MAPE_%"],
            regression_metrics(test["cena_m2"], spline_pred)["MAPE_%"],
            regression_metrics(test["cena_m2"], mixed_pred)["MAPE_%"],
            ar_metrics["MAPE_%"],
        ],
    })
    reduced_pred = ordinary_reduced.predict(mixed_test)
    reduced_metrics = regression_metrics(test["cena_m2"], reduced_pred)
    model_results.loc[len(model_results)] = [
        "OLS_rok_mzda",
        ordinary_reduced.aic,
        ordinary_reduced.bic,
        reduced_metrics["RMSE"],
        reduced_metrics["MAE"],
        reduced_metrics["MAPE_%"],
    ]
    model_results.to_csv(os.path.join(OUTPUT_DIR, "model_comparison.csv"), index=False)
    print("\n=== Model comparison ===")
    print(model_results.to_string(index=False))

    # 6. Price trends by region.
    fig, ax = plt.subplots(figsize=(12, 7))
    sns.lineplot(
        data=df.sort_values("rok"),
        x="rok",
        y="cena_m2",
        hue="kraj_nazev",
        marker="o",
        ax=ax,
    )
    ax.set_xlabel("Rok")
    ax.set_ylabel("Cena za m² (Kč)")
    ax.set_title("Vývoj ceny za m² podle krajů (2019–2025)")
    ax.legend(title="Kraj", bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(
        os.path.join(OUTPUT_DIR, "price_trends_by_region.png"),
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(fig)

    # 7. Test-set RMSE comparison.
    rmse_plot = model_results.sort_values("test_RMSE").copy()
    rmse_plot["type"] = np.where(rmse_plot["model"] == "AR1", "Bonus AR(1)", "Main models")
    fig, ax = plt.subplots(figsize=(10, 6))
    sns.barplot(
        data=rmse_plot,
        x="test_RMSE",
        y="model",
        hue="type",
        dodge=False,
        palette={"Main models": "#4C72B0", "Bonus AR(1)": "#DD8452"},
        ax=ax,
    )
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", padding=3)
    ax.set_xlabel("Test RMSE (Kč/m²; lower is better)")
    ax.set_ylabel("Model")
    ax.set_title("Comparison of model prediction error on the test set")
    ax.legend(title="")
    fig.tight_layout()
    fig.savefig(
        os.path.join(OUTPUT_DIR, "model_rmse_comparison.png"),
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(fig)

    # 8. Diagnostics plots.
    sns.set_theme(style="whitegrid")

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    sns.scatterplot(x=fitted, y=resid, ax=axes[0, 0])
    axes[0, 0].axhline(0, color="red", linestyle="--")
    axes[0, 0].set_xlabel("Fitted values")
    axes[0, 0].set_ylabel("Residuals")
    axes[0, 0].set_title("Residuals vs fitted")

    stats.probplot(resid, dist="norm", plot=axes[0, 1])
    axes[0, 1].set_title("Normal Q-Q")

    sns.histplot(resid, kde=True, ax=axes[1, 0])
    axes[1, 0].set_title("Residual distribution")

    sns.scatterplot(x=np.arange(len(cooks)), y=cooks, ax=axes[1, 1])
    axes[1, 1].axhline(4 / len(train), color="red", linestyle="--",
                       label="4/n threshold")
    axes[1, 1].set_xlabel("Observation")
    axes[1, 1].set_ylabel("Cook's distance")
    axes[1, 1].set_title("Influential observations")
    axes[1, 1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "ols_diagnostics.png"), dpi=180)
    plt.close(fig)

    test_plot = test[["kraj_nazev", "rok", "cena_m2"]].copy()
    test_plot["OLS"] = ols_pred
    test_plot["MixedLM"] = mixed_pred
    test_plot = test_plot.melt(
        id_vars=["kraj_nazev", "rok", "cena_m2"],
        value_vars=["OLS", "MixedLM"],
        var_name="model",
        value_name="predicted",
    )
    fig, ax = plt.subplots(figsize=(12, 7))
    sns.scatterplot(
        data=test_plot,
        x="cena_m2",
        y="predicted",
        hue="model",
        style="kraj_nazev",
        ax=ax,
    )
    lo = min(test_plot["cena_m2"].min(), test_plot["predicted"].min())
    hi = max(test_plot["cena_m2"].max(), test_plot["predicted"].max())
    ax.plot([lo, hi], [lo, hi], "k--", label="Ideal")
    ax.set_xlabel("Actual cena_m2")
    ax.set_ylabel("Predicted cena_m2")
    ax.set_title("Test set: actual vs predicted")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, "test_actual_vs_predicted.png"),
                dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(f"\nOutput saved to: {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()



