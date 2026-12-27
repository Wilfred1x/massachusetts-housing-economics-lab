"""Build the v7.0.2 publication suite from verified processed outputs."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from scripts.config import COUNTY_NAMES
from weasyprint import HTML

from paper.publications.html_css import BRIEF_CSS, CSS
from paper.publications.verified import (
    APPENDIX_PDF,
    DISCLOSURE,
    LIVE_APP,
    PAPER_PDF,
    RELEASE,
    REPO,
    coef_row,
    load_bundle,
    money,
    num,
    pct,
    pval,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "paper" / "output"
HTML_DIR = ROOT / "paper" / "html"
PUBLIC = ROOT / "web-react" / "public"
DOWNLOADS = PUBLIC / "downloads"
STAMP = datetime(2026, 12, 26, 0, 0, 0)

BIBLIOGRAPHY = [
    "Anselin, Luc. 1995. “Local Indicators of Spatial Association—LISA.” Geographical Analysis 27(2): 93–115.",
    "Breusch, T. S., and A. R. Pagan. 1979. “A Simple Test for Heteroscedasticity and Random Coefficient Variation.” Econometrica 47(5): 1287–1294.",
    "Cook, R. Dennis. 1977. “Detection of Influential Observation in Linear Regression.” Technometrics 19(1): 15–18.",
    "Ganong, Peter, and Daniel Shoag. 2017. “Why Has Regional Income Convergence in the U.S. Declined?” Journal of Urban Economics 102: 76–90.",
    "Glaeser, Edward L., and Joseph Gyourko. 2003. “The Impact of Building Restrictions on Housing Affordability.” Federal Reserve Bank of New York Economic Policy Review 9(2): 21–39.",
    "Glaeser, Edward L., Joseph Gyourko, and Raven Saks. 2005. “Why Is Manhattan So Expensive? Regulation and the Rise in Housing Prices.” Journal of Law and Economics 48(2): 331–369.",
    "Glaeser, Edward L., and Joseph Gyourko. 2018. “The Economic Implications of Housing Supply.” Journal of Economic Perspectives 32(1): 3–30.",
    "Gyourko, Joseph, Albert Saiz, and Anita Summers. 2008. “A New Measure of the Local Regulatory Environment for Housing Markets: The Wharton Residential Land Use Regulatory Index.” Urban Studies 45(3): 693–729.",
    "Hilber, Christian A. L., and Wouter Vermeulen. 2016. “The Impact of Supply Constraints on House Prices in England.” Economic Journal 126(591): 358–405.",
    "Hsieh, Chang-Tai, and Enrico Moretti. 2019. “Housing Constraints and Spatial Misallocation.” American Economic Journal: Macroeconomics 11(2): 1–39.",
    "Koenker, Roger, and Gilbert Bassett Jr. 1978. “Regression Quantiles.” Econometrica 46(1): 33–50.",
    "MacKinnon, James G., and Halbert White. 1985. “Some Heteroskedasticity-Consistent Covariance Matrix Estimators with Improved Finite Sample Properties.” Journal of Econometrics 29(3): 305–325.",
    "Molloy, Raven. 2020. “The Effect of Housing Supply Regulation on Housing Affordability: A Review.” Regional Science and Urban Economics 80: 103350.",
    "Moran, P. A. P. 1950. “Notes on Continuous Stochastic Phenomena.” Biometrika 37(1–2): 17–23.",
    "Saiz, Albert. 2010. “The Geographic Determinants of Housing Supply.” Quarterly Journal of Economics 125(3): 1253–1296.",
    "White, Halbert. 1980. “A Heteroskedasticity-Consistent Covariance Matrix Estimator and a Direct Test for Heteroskedasticity.” Econometrica 48(4): 817–838.",
    "Conley, T. G. 1999. “GMM Estimation with Cross Sectional Dependence.” Journal of Econometrics 92(1): 1–45.",
    "Cook, J. R., and L. A. Stefanski. 1994. “Simulation-Extrapolation Estimation in Parametric Measurement Error Models.” Journal of the American Statistical Association 89(428): 1314–1328.",
]


def html_page(title: str, body: str, css: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title}</title>
  <style>{css}</style>
</head>
<body>
{body}
</body>
</html>
"""


def ci_text(row: dict) -> str:
    return f"[{num(row['ci95_low'], 3)}, {num(row['ci95_high'], 3)}]"


def coef_table(model: dict, terms: list[str] | None = None) -> str:
    rows = []
    for row in model["coefficients"]:
        term = str(row["term"])
        if term.startswith("county_"):
            continue
        if terms is not None and term not in terms and term != "const":
            continue
        ci = ""
        if row.get("ci95_low") is not None:
            ci = f"<td>{ci_text(row)}</td>"
        rows.append(
            "<tr>"
            f"<td>{term}</td>"
            f"<td>{num(row['coef'], 4)}</td>"
            f"<td>{num(row['std_err'], 4)}</td>"
            f"{ci}"
            f"<td>{pval(row['p_value'])}</td>"
            "</tr>"
        )
    has_ci = any(row.get("ci95_low") is not None for row in model["coefficients"])
    head = (
        "<table><thead><tr><th>Term</th><th>Coefficient</th><th>SE</th>"
        + ("<th>95% CI</th>" if has_ci else "")
        + "<th>p-value</th></tr></thead>"
    )
    return head + f"<tbody>{''.join(rows)}</tbody></table>"


def bibliography_html() -> str:
    items = BIBLIOGRAPHY + [
        "Albouy, David, Gabriel Ehrlich, and Yingyi Liu. 2016. “Housing Demand, Cost-of-Living Inequality, and the Affordability Crisis.” NBER Working Paper 22816. This working paper is the source of the demand-elasticity benchmark; it is not counted among the peer-reviewed journal articles above.",
        "U.S. Bureau of Labor Statistics. CPI-U, U.S. city average, all items, series CUUR0000SA0.",
        "U.S. Census Bureau. American Community Survey 5-Year Estimates, 2019 and 2024.",
        "U.S. Census Bureau. Building Permits Survey annual place files, Northeast Region.",
        "U.S. Census Bureau. Cartographic boundary file cb_2024_25_cousub_500k.",
    ]
    return "<ol>" + "".join(f"<li>{item}</li>" for item in items) + "</ol>"


def lisa_counts(spatial: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in spatial["lisa"]:
        counts[row["cluster"]] = counts.get(row["cluster"], 0) + 1
    return counts


def v7_stats(bundle: dict) -> dict:
    econ = bundle["econometric"]
    mbta = bundle["mbta"]
    measurement = bundle["measurement"]
    model_a = econ["models"]["model_a_baseline"]
    model_b = econ["models"]["model_b_expanded"]
    hc3 = next(row for row in model_a["coefficients"] if row["term"] == "ln_income")
    hc3_b = next(row for row in model_b["coefficients"] if row["term"] == "ln_income")
    conley = {
        cutoff: next(row for row in model_a["conley"][cutoff]["coefficients"] if row["term"] == "ln_income")
        for cutoff in ("15km", "30km", "50km")
    }
    conley_b = {
        cutoff: next(row for row in model_b["conley"][cutoff]["coefficients"] if row["term"] == "ln_income")
        for cutoff in ("15km", "30km", "50km")
    }
    did = mbta["did"]["section_3a_vs_not__asinh_multifamily"]["coefficient"]
    did_total = mbta["did"]["section_3a_vs_not__asinh_total"]["coefficient"]
    event = mbta["event_study"]["asinh_multifamily"]
    return {
        "hc3": hc3,
        "hc3_b": hc3_b,
        "conley": conley,
        "conley_b": conley_b,
        "model_a_n": model_a["nobs"],
        "model_b_n": model_b["nobs"],
        "lambda_hh": measurement["reliability_ratios"]["ln_median_household_income_B19013_2024"]["reliability_ratio"],
        "simex_hh_naive": measurement["simex_cross_section_household_income_B19013"]["naive_coef"],
        "simex_hh_extrap": measurement["simex_cross_section_household_income_B19013"]["extrapolated_zeta_minus_1"],
        "did": did,
        "did_total": did_total,
        "event": event,
        "n_3a": mbta["n_section_3a"],
        "n_not": mbta["n_not_section_3a"],
        "lambda_income": measurement["reliability_ratios"]["ln_median_renter_income_2024"]["reliability_ratio"],
        "lambda_rent": measurement["reliability_ratios"]["ln_median_gross_rent_2024"]["reliability_ratio"],
        "lambda_fd": measurement["reliability_ratios"]["delta_ln_median_renter_income"]["reliability_ratio"],
        "simex_naive": measurement["simex_cross_section"]["naive_coef"],
        "simex_extrap": measurement["simex_cross_section"]["extrapolated_zeta_minus_1"],
        "simex_fd_flag": measurement["simex_first_difference"]["flag"],
        "mc_mean": measurement["monte_carlo"]["mean_coef"],
        "mc_attenuation": measurement["monte_carlo"]["mean_attenuation"],
    }


def build_brief(bundle: dict) -> str:
    a = bundle["analysis"]
    h = a["headline"]
    core = a["core_suite"]
    spatial = bundle["spatial"]
    robustness = bundle["robustness"]
    sim = bundle["simulator"]
    v7 = v7_stats(bundle)
    wls = coef_row(core["wls_renter_weighted"], "ln_income")
    q50 = coef_row(core["quantile_regression"]["0.5"], "ln_income")
    fd = coef_row(robustness["first_difference_investigation"]["baseline_first_difference"], "d_ln_income")
    mc = sim["monte_carlo"]["price"]
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Executive Research Brief · v7.0.2</p>
<h1>Rents, multifamily permits, and what municipal data can identify</h1>
<p class="meta"><strong>Wilfred Assolloh</strong>, Bunker Hill Community College<br/>
wilfred.assolloh@bhcc.edu · 26 December 2026</p>
<p>Central question: what explains municipal rental prices and multifamily housing supply across
Massachusetts’ 351 municipalities, and what do spatial spillovers, ACS measurement error, and the
MBTA Communities Act reveal about what municipal public data can and cannot causally identify?
Every figure is taken from the verified processed files in this repository.</p>
<h2>Observed Massachusetts evidence</h2>
<div class="observed">
<p>The ACS 2020–2024 statewide median gross rent is {money(h['state_median_gross_rent'])}
(MOE {money(h['state_median_gross_rent_moe'])}). That statewide median is not the household-weighted
municipal median and is not the unweighted municipal median of {money(h['municipal_unweighted_median_rent'])}.
The ratio of median rent to median renter income is distinct from the B25070 household rent-burden distribution.
ACS median gross rent is missing for {h['municipalities_missing_median_rent']} municipalities; those values are not imputed.</p>
</div>
<table>
<thead><tr><th>Result</th><th>Estimate</th><th>95% CI or note</th></tr></thead>
<tbody>
<tr><td>WLS ln(income), renter-weighted</td><td>{num(wls['coef'], 3)}</td><td>{ci_text(wls)}</td></tr>
<tr><td>Quantile regression, q=0.50, ln(income)</td><td>{num(q50['coef'], 3)}</td><td>{ci_text(q50)}</td></tr>
<tr><td>Global Moran’s I, ln(rent)</td><td>{num(spatial['moran_ln_rent']['I'], 3)}</td><td>permutation p={spatial['moran_ln_rent']['p_value_permutation']}</td></tr>
<tr><td>Moran’s I, baseline OLS residuals</td><td>{num(spatial['moran_ols_residuals']['I'], 3)}</td><td>permutation p={spatial['moran_ols_residuals']['p_value_permutation']}</td></tr>
<tr><td>SAR ρ / SEM λ</td><td>{num(spatial['sar']['rho'], 3)} / {num(spatial['sem']['lambda'], 3)}</td><td>exact log-determinant MLE</td></tr>
<tr><td>First-difference Δln(income)</td><td>{num(fd['coef'], 3)}</td><td>{ci_text(fd)}; p={pval(fd['p_value'])}</td></tr>
<tr><td>Model A ln(B19013 income), HC3 / Conley 30 km</td><td>{num(v7['hc3']['coef'], 3)}</td><td>HC3 SE {num(v7['hc3']['hc3_se'], 3)}; Conley SE {num(v7['conley']['30km']['conley_se'], 3)}</td></tr>
<tr><td>Model B expanded ln(B19013 income), HC3 / Conley 30 km</td><td>{num(v7['hc3_b']['coef'], 3)}</td><td>HC3 SE {num(v7['hc3_b']['hc3_se'], 3)}; Conley SE {num(v7['conley_b']['30km']['conley_se'], 3)}</td></tr>
<tr><td>Early enactment DiD, asinh(5+ permits)</td><td>{num(v7['did']['coef'], 3)}</td><td>clustered p={pval(v7['did']['p_value'])}; {v7['n_3a']} vs {v7['n_not']} towns</td></tr>
<tr><td>ACS reliability, B19013 / B25119 / first difference</td><td>{num(v7['lambda_hh'], 3)} / {num(v7['lambda_income'], 3)} / {num(v7['lambda_fd'], 3)}</td><td>λ = 1 − noise variance / observed variance</td></tr>
</tbody>
</table>
<p>The post-2021 coefficient of {num(v7['did']['coef'], 3)} does not demonstrate that the law failed. It means this
early enactment-based specification does not detect a statistically significant differential change in multifamily
permitting through 2024. January 2021 enactment does not coincide with the staggered 2023–2025 compliance deadlines.
The multifamily pre-trend Wald χ²(5) is {num(v7['event']['pretrend_wald_chi2'], 3)}
(p={pval(v7['event']['pretrend_wald_p'])}); the finite-sample F statistic is {num(v7['event']['pretrend_f_stat'], 3)}
(p={pval(v7['event']['pretrend_f_p'])}).
Bivariate SIMEX for B25119 renter income moves the naive coefficient from {num(v7['simex_naive'], 3)} to
{num(v7['simex_extrap'], 3)}. Bivariate SIMEX for B19013 household income moves from
{num(v7['simex_hh_naive'], 3)} to {num(v7['simex_hh_extrap'], 3)}. {v7['simex_fd_flag']}</p>
<p>The first-difference income coefficient is imprecise. Within-municipality variance of Δln(income) is
{num(robustness['first_difference_investigation']['signal_variance_d_ln_income'], 4)}, close to the ACS MOE noise
approximation {num(robustness['first_difference_investigation']['approx_moe_noise_variance_ln_income'], 4)}.
The high-precision subsample with rent and income CV below 10 percent has N=
{robustness['first_difference_investigation']['high_precision_n']}.
Classical measurement error in a regressor attenuates OLS toward zero; classical error in the dependent variable
inflates standard errors without biasing coefficients. ACS uncertainty does not necessarily attenuate every coefficient.</p>
<h2>Coverage, reliability, and missing rents</h2>
<div class="observed">
<p>The panel covers all 351 municipalities. ACS median gross rent is published for
{a['descriptives']['descriptives']['median_gross_rent']['n']} towns. The 18 towns without a published rent are listed
in the technical appendix with population and renter-occupied counts. Census jam value −666666666 is recorded as missing.
Coefficients of variation use SE = MOE/1.645. Reliability classes are High when CV &lt; 15%, Moderate when
15% ≤ CV &lt; 30%, and Low when CV ≥ 30%.</p>
<p>Statewide median household income is {money(h['state_median_hh_income'])}
(MOE {money(h['state_median_hh_income_moe'])}). The unweighted municipal median renter rent-to-income ratio is
{pct(h['municipal_unweighted_median_rent_to_income'])}. The unweighted municipal median share of renter households
paying at least 30 percent of income on rent is {pct(h['municipal_unweighted_median_rent_burden_30'])}.
These municipal summaries are not substitutes for the statewide ACS median or for the household-level B25070 distribution.</p>
<p>Baseline log-log OLS ln(income) coefficient:
{num(coef_row(core['log_log_baseline'], 'ln_income')['coef'], 3)}
{ci_text(coef_row(core['log_log_baseline'], 'ln_income'))}.
Expanded-control ln(income) coefficient:
{num(coef_row(core['expanded_controls'], 'ln_income')['coef'], 3)}
{ci_text(coef_row(core['expanded_controls'], 'ln_income'))}.
Bootstrap 95% CI for the baseline income coefficient:
[{num(robustness['bootstrap_ln_income']['ci95_low'], 3)}, {num(robustness['bootstrap_ln_income']['ci95_high'], 3)}].</p>
</div>
<h2 style="page-break-before: always;">Municipalities without a published ACS median rent</h2>
<table>
<thead><tr><th>Municipality</th><th>Population</th><th>Renter-occupied units</th></tr></thead>
<tbody>
{''.join(f"<tr><td>{row['name']}</td><td>{num(row['population'], 0)}</td><td>{num(row['renter_occupied'], 0)}</td></tr>" for row in bundle['audit']['municipalities'])}
</tbody>
</table>
<p class="small">{bundle['audit']['note']}</p>
<h2>How to read the spatial and scenario results</h2>
<p>Moran’s I on ln(rent) and on OLS residuals is positive and unusual under 999 permutations. HC3 standard errors
do not remove residual spatial association. SAR and SEM are spatial robustness models, not causal estimates of local policy.
The Monte Carlo range uses literature-backed elasticity draws and a hypothetical 10 percent supply expansion.
It is not a forecast of Massachusetts rents and is not a regression confidence interval.</p>
<h2>Hypothetical scenarios</h2>
<div class="hypothetical">
<p>Policy Lab results are hypothetical comparative statics, not forecasts. Metropolitan elasticity benchmarks are not
municipal rental-market estimates. A seeded Monte Carlo of {sim['monte_carlo']['draws']} draws after a 10 percent
supply expansion produces rent percentiles p5 {money(mc['p5'])}, p50 {money(mc['p50'])}, and p95 {money(mc['p95'])}.
These bands describe simulated elasticity uncertainty, not regression confidence intervals.</p>
</div>
<p class="small">
<a href="{LIVE_APP}">Live application</a> ·
<a href="{PAPER_PDF}">Main working paper</a> ·
<a href="{APPENDIX_PDF}">Technical appendix</a> ·
<a href="{REPO}">GitHub repository</a> ·
<a href="{RELEASE}">v7.0.2 release</a>
</p>
<p class="small">{DISCLOSURE}</p>
"""
    return html_page("Executive Research Brief", body, BRIEF_CSS)


def build_paper(bundle: dict) -> str:
    a = bundle["analysis"]
    h = a["headline"]
    core = a["core_suite"]
    spatial = bundle["spatial"]
    robustness = bundle["robustness"]
    sim = bundle["simulator"]
    diag = core["baseline_diagnostics"]
    fd = robustness["first_difference_investigation"]
    counts = lisa_counts(spatial)
    ceiling = sim["rent_ceiling_binding"]
    mc = sim["monte_carlo"]
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Working Paper · v7.0.2</p>
<h1>Municipal rents, multifamily permits, spatial inference, and measurement error in Massachusetts</h1>
<p class="meta"><strong>Wilfred Assolloh</strong>, Bunker Hill Community College<br/>
wilfred.assolloh@bhcc.edu · 26 December 2026</p>
<h2>Abstract</h2>
<p>This paper asks what explains municipal rents and multifamily permits across 351 Massachusetts municipalities,
and what spatial dependence, ACS measurement error, and Section 3A of the Zoning Act imply for causal identification.
This paper reports ACS, BPS, CPI-U, and TIGER evidence for all 351 Massachusetts municipalities.
The ACS 2020–2024 statewide median gross rent is {money(h['state_median_gross_rent'])}
(MOE {money(h['state_median_gross_rent_moe'])}). Cross-sectional rent–income associations are precise.
The two-period first-difference income coefficient is not. Spatial statistics show that municipal rents
and baseline OLS residuals are spatially clustered. All regressions are descriptive associations.</p>
<h2>1. Introduction</h2>
<p>The municipal frame covers every Massachusetts city and town. Observed Census records are kept
separate from hypothetical Policy Lab scenarios. The statewide ACS median is not a household-weighted
municipal median. The ratio of median rent to median renter income is not the B25070 rent-burden distribution.</p>
<h2>2. Literature</h2>
<p>Saiz (2010) estimates metropolitan housing supply elasticities from physical and regulatory constraints and reports
a Boston-area supply elasticity of 0.86. That estimate is a metropolitan benchmark. It is not re-estimated from this
municipal rental panel and is not treated as a town-level elasticity.</p>
<p>Glaeser and Gyourko (2003) distinguish high housing prices caused by construction costs from prices associated with
building restrictions. Glaeser, Gyourko, and Saks (2005) argue that regulation can hold prices well above the marginal
cost of additional housing. Glaeser and Gyourko (2018) review the economic implications of housing supply, including
the gap between market prices and minimum profitable production costs in tightly regulated markets.
Gyourko, Saiz, and Summers (2008) construct the Wharton Residential Land Use Regulatory Index.
Molloy (2020) reviews evidence that housing supply regulation raises average prices and rents.
Hilber and Vermeulen (2016) study supply constraints and house prices in England.
Hsieh and Moretti (2019) analyze housing constraints and spatial misallocation across U.S. metropolitan areas.
Ganong and Shoag (2017) link rising housing prices in high-income places to slower regional income convergence.</p>
<p>Albouy, Ehrlich, and Liu (2016), an NBER working paper, estimate that housing demand is price and income inelastic.
The Policy Lab uses their preferred uncompensated demand elasticity of −0.67 only as a hypothetical benchmark.
The municipal regressions do not re-estimate that elasticity.</p>
<p>Moran (1950) introduced a statistic for continuous stochastic phenomena that later became the standard global measure
of spatial association. Anselin (1995) developed local indicators of spatial association that decompose a global statistic
into observation-level contributions. White (1980) and Breusch and Pagan (1979) provide heteroskedasticity tests.
MacKinnon and White (1985) study finite-sample properties of heteroskedasticity-consistent covariance estimators,
including the HC3 form used here. Cook (1977) defines the influence measure reported in the diagnostics.
Koenker and Bassett (1978) introduce regression quantiles.</p>
<h2>3. Theoretical framework</h2>
<p>Linear equilibrium solves P* = (a − c)/(b + d). Constant-elasticity equilibrium solves
P* = (A/B)^(1/(εs − εd)). The isoelastic comparative statics are ∂ln P*/∂ln As = −1/(εs − εd) and
∂ln P*/∂ln Ad = 1/(εs − εd). A rent ceiling below P* creates a shortage and deadweight loss in the linear model.</p>
<h2>4. Data</h2>
<p>Latest ACS vintage: 2020–2024. Earlier vintage: 2015–2019. Coverage is 351 municipalities.
Median gross rent is missing for {h['municipalities_missing_median_rent']} towns. New municipal covariates include
bachelor’s-or-higher share, unemployment, median year built, average household size, land area, population density,
distance to Boston City Hall, and 2020–2024 BPS permits normalized by 2015–2019 housing stock.</p>
<h2>5. Empirical results</h2>
<p>Each specification has a stated motivation. The baseline log model asks whether rents rise with income after
vacancy and population scale. WLS asks whether renter-population weighting changes that association.
Quantile regression asks whether the association differs across the rent distribution. County fixed effects
ask whether county-level amenities absorb the association. Conley standard errors ask whether inference
changes when residual spatial correlation is allowed. First differences ask whether within-town income
changes line up with rent changes after ACS noise. The Section 3A study asks whether designated communities
changed permitted multifamily supply after enactment.</p>
<p>Descriptive municipal median rent is {money(a['descriptives']['descriptives']['median_gross_rent']['p50'])}
across towns with a published ACS rent. Pearson correlation between municipal median rent and median household income is
{num(a['descriptives']['hypothesis_tests']['rent_income_pearson']['r'], 3)}
(N={a['descriptives']['hypothesis_tests']['rent_income_pearson']['n']}).</p>
<h3>Simple and multiple linear models</h3>
{coef_table(core['simple_linear'])}
{coef_table(core['multiple_linear'])}
<h3>Semi-log model</h3>
{coef_table(core['semilog'])}
<h3>Baseline log-log OLS</h3>
{coef_table(core['log_log_baseline'])}
<h3>WLS weighted by renter-occupied units</h3>
{coef_table(core['wls_renter_weighted'])}
<h3>County fixed effects</h3>
{coef_table(core['county_fixed_effects'], ['const', 'ln_income', 'rental_vacancy_rate', 'permits_per_1k_units_2024', 'renter_share', 'ln_population'])}
<h3>Quantile regression, q = 0.25</h3>
{coef_table(core['quantile_regression']['0.25'])}
<h3>Quantile regression, q = 0.50</h3>
{coef_table(core['quantile_regression']['0.5'])}
<h3>Quantile regression, q = 0.75</h3>
{coef_table(core['quantile_regression']['0.75'])}
<h3>Expanded controls</h3>
{coef_table(core['expanded_controls'])}
<p>With education, density, distance to Boston, housing age, and unemployment included, the ln(income)
coefficient is {num(coef_row(core['expanded_controls'], 'ln_income')['coef'], 3)}
{ci_text(coef_row(core['expanded_controls'], 'ln_income'))}. This attenuation relative to the baseline
specification is an observed result of the expanded control set, not a causal income effect.</p>
<h2>6. Diagnostics</h2>
<p>Breusch–Pagan p={pval(diag['breusch_pagan']['lm_pvalue'])}. White p={pval(diag['white']['lm_pvalue'])}.
Ramsey RESET p={pval(diag['ramsey_reset']['p_value'])}. HC3 standard errors are reported throughout.
The most influential municipality by Cook’s distance is {diag['influential_municipalities'][0]['name']}
(D={num(diag['influential_municipalities'][0]['cooks_d'], 3)}).</p>
<h2>7. Robustness and first differences</h2>
<h3>Unweighted OLS robustness baseline</h3>
{coef_table(robustness['unweighted_ols'])}
<h3>Excluding Boston</h3>
{coef_table(robustness['excluding_boston'])}
<h3>Nonlinear income specification</h3>
{coef_table(robustness['nonlinear_income'])}
<h3>Permits normalized by beginning-period housing stock</h3>
{coef_table(robustness['permits_beginning_stock'])}
<p>Robustness ln(income) coefficients:
unweighted OLS {num(coef_row(robustness['unweighted_ols'], 'ln_income')['coef'], 3)}
{ci_text(coef_row(robustness['unweighted_ols'], 'ln_income'))};
excluding Boston {num(coef_row(robustness['excluding_boston'], 'ln_income')['coef'], 3)};
excluding the top 5 percent of rents {num(coef_row(robustness['excluding_top_5pct_rent'], 'ln_income')['coef'], 3)};
excluding rent CV at least 15 percent {num(coef_row(robustness['excluding_rent_cv_ge_15pct'], 'ln_income')['coef'], 3)}.
Bootstrap 95% CI for baseline ln(income), 1,000 resamples, seed 42:
[{num(robustness['bootstrap_ln_income']['ci95_low'], 3)}, {num(robustness['bootstrap_ln_income']['ci95_high'], 3)}].
Leave-one-county-out estimates are tabulated in the technical appendix.
The first-difference coefficient on Δln(income) is {num(coef_row(fd['baseline_first_difference'], 'd_ln_income')['coef'], 3)}
{ci_text(coef_row(fd['baseline_first_difference'], 'd_ln_income'))}, p={pval(coef_row(fd['baseline_first_difference'], 'd_ln_income')['p_value'])}.
Signal variance is {num(fd['signal_variance_d_ln_income'], 4)}; the ACS MOE noise approximation is
{num(fd['approx_moe_noise_variance_ln_income'], 4)}. The high-precision subsample has N={fd['high_precision_n']}.
Classical measurement error in X attenuates OLS toward zero; classical error in Y inflates standard errors.
ACS uncertainty does not necessarily attenuate every coefficient.</p>
{coef_table(fd['baseline_first_difference'])}
<h2>8. Spatial economics</h2>
<p>Queen-contiguity weights are row-standardized. Towns with no shared boundary use a documented nearest-centroid fallback:
{', '.join(spatial['weights']['isolated_before_fallback']) or 'none'}.
Global Moran’s I for ln(rent) is {num(spatial['moran_ln_rent']['I'], 3)}
(permutation p={spatial['moran_ln_rent']['p_value_permutation']}, N={spatial['moran_ln_rent']['n']}).
Residual Moran’s I is {num(spatial['moran_ols_residuals']['I'], 3)}
(p={spatial['moran_ols_residuals']['p_value_permutation']}). HC3 standard errors do not remove this spatial pattern.
LISA counts at p&lt;0.05: High-High {counts.get('High-High', 0)}, Low-Low {counts.get('Low-Low', 0)},
High-Low {counts.get('High-Low', 0)}, Low-High {counts.get('Low-High', 0)},
Not Significant {counts.get('Not Significant', 0)}.
SAR ρ={num(spatial['sar']['rho'], 3)} (AIC {num(spatial['sar']['aic'], 2)});
SEM λ={num(spatial['sem']['lambda'], 3)} (AIC {num(spatial['sem']['aic'], 2)}).</p>
<h2>9. Policy Lab</h2>
<div class="hypothetical">
<p>Hypothetical scenarios are not empirical forecasts. A binding ceiling at 90 percent of the statewide median
produces shortage {num(ceiling['shortage'], 0)} and deadweight loss {num(ceiling['deadweight_loss'], 0)} in the
calibrated linear model. Analytical and numerical solvers agree within
{sim['analytical_numerical_check']['isoelastic_price_gap']:.2e}. Monte Carlo rent percentiles after a 10 percent
supply expansion: p5 {money(mc['price']['p5'])}, p25 {money(mc['price']['p25'])}, p50 {money(mc['price']['p50'])},
p75 {money(mc['price']['p75'])}, p95 {money(mc['price']['p95'])}. Convergence absolute difference:
{num(mc['convergence']['abs_diff'], 3)}. These percentiles are not regression confidence intervals.</p>
</div>
<h2>9A. Spatial-robust inference</h2>
<p>Primary cross-sectional inference uses Conley (1999) spatial HAC standard errors with a Bartlett kernel
and municipal centroid distances. For ln(income), the coefficient is {num(v7_stats(bundle)['hc3']['coef'], 3)}.
Model A uses the original baseline regressors, N={v7_stats(bundle)['model_a_n']}, and overall median household income (B19013).
HC3 SE is {num(v7_stats(bundle)['hc3']['hc3_se'], 3)}. Conley SEs are
{num(v7_stats(bundle)['conley']['15km']['conley_se'], 3)} at 15 km,
{num(v7_stats(bundle)['conley']['30km']['conley_se'], 3)} at 30 km, and
{num(v7_stats(bundle)['conley']['50km']['conley_se'], 3)} at 50 km.
Model B adds the expanded Census and TIGER controls, N={v7_stats(bundle)['model_b_n']}. Its ln(income) coefficient is
{num(v7_stats(bundle)['hc3_b']['coef'], 3)}, with HC3 SE {num(v7_stats(bundle)['hc3_b']['hc3_se'], 3)} and Conley SEs
{num(v7_stats(bundle)['conley_b']['15km']['conley_se'], 3)}, {num(v7_stats(bundle)['conley_b']['30km']['conley_se'], 3)},
and {num(v7_stats(bundle)['conley_b']['50km']['conley_se'], 3)}. HC3 from Model A is not compared with Conley from Model B.
SAR ρ={num(bundle['spatial']['sar']['rho'], 3)} and SEM λ={num(bundle['spatial']['sem']['lambda'], 3)} remain reported
as spatial-model comparisons.</p>
<h2>9B. MBTA Communities Act</h2>
<p>The official EOHLC table classifies {v7_stats(bundle)['n_3a']} Section 3A communities. The remaining
{v7_stats(bundle)['n_not']} municipalities include Boston, which is exempt from Section 3A.
Mass.gov returned HTTP 403 from the build environment, so the pipeline retrieved the official Mass.gov
documents from Internet Archive copies and records both URLs.
The TWFE DiD for asinh(5+ unit permits), Section 3A versus other towns after 2021, is
{num(v7_stats(bundle)['did']['coef'], 3)} (clustered SE {num(v7_stats(bundle)['did']['cluster_se'], 3)},
p={pval(v7_stats(bundle)['did']['p_value'])}; Conley 30 km SE {num(v7_stats(bundle)['did']['conley_30km_se'], 3)}).
The total-permit DiD is {num(v7_stats(bundle)['did_total']['coef'], 3)}
(p={pval(v7_stats(bundle)['did_total']['p_value'])}).
The multifamily pre-trend Wald χ²(5) is {num(v7_stats(bundle)['event']['pretrend_wald_chi2'], 3)}
(p={pval(v7_stats(bundle)['event']['pretrend_wald_p'])}); the finite-sample F is
{num(v7_stats(bundle)['event']['pretrend_f_stat'], 3)} (p={pval(v7_stats(bundle)['event']['pretrend_f_p'])}).
The post-2021 coefficient does not demonstrate that the law failed. It means this early enactment-based
specification does not detect a statistically significant differential change in multifamily permitting through 2024.
The 35-mile robustness estimate is
{num(bundle['mbta']['did']['section_3a_within_35_miles__asinh_multifamily']['coefficient']['coef'], 3)}
(p={pval(bundle['mbta']['did']['section_3a_within_35_miles__asinh_multifamily']['coefficient']['p_value'])}).
These early permit results do not show a multifamily supply increase. Deadlines, anticipation, and
zoning-to-permit lags limit causal interpretation.</p>
<h2>9C. ACS measurement uncertainty and SIMEX</h2>
<p>Reliability ratios are {num(v7_stats(bundle)['lambda_hh'], 3)} for cross-sectional ln(median household income, B19013),
{num(v7_stats(bundle)['lambda_income'], 3)} for ln(median renter household income, B25119),
{num(v7_stats(bundle)['lambda_rent'], 3)} for ln(rent), and {num(v7_stats(bundle)['lambda_fd'], 3)} for
first-differenced ln(renter income). The multivariate OLS models use B19013. The bivariate SIMEX regressions
are separate specifications. A 1,000-draw MOE propagation for the bivariate B25119 regression, seed 42, has mean coefficient
{num(v7_stats(bundle)['mc_mean'], 3)} and mean attenuation {num(v7_stats(bundle)['mc_attenuation'], 3)}.
Cook and Stefanski (1994) SIMEX extrapolates the bivariate B25119 coefficient from
{num(v7_stats(bundle)['simex_naive'], 3)} to {num(v7_stats(bundle)['simex_extrap'], 3)}, and the bivariate B19013
coefficient from {num(v7_stats(bundle)['simex_hh_naive'], 3)} to {num(v7_stats(bundle)['simex_hh_extrap'], 3)}.
{v7_stats(bundle)['simex_fd_flag']}</p>
<h2>10. Discussion</h2>
<p>The cross-sectional association between municipal median rent and median household income is precise in the
baseline log-log model, the renter-weighted WLS model, and the median quantile regression. The expanded specification
that adds education, density, distance to Boston, housing age, and unemployment produces a much smaller and
statistically imprecise income coefficient. That change is reported as a robustness result. It does not identify
which covariate is responsible, and it is not a causal decomposition.</p>
<p>The first-difference income coefficient remains imprecise after restricting to higher-precision towns and after
renter weighting. The within-town income-change variance is close to the ACS margin-of-error noise approximation,
so the panel has limited independent signal for that coefficient. Spatial residual association remains after HC3
estimation, which is why Moran’s I, SAR, and SEM are reported alongside the OLS tables.</p>
<p>Section 16 clarifications apply throughout. The household-weighted municipal median is not the statewide median
gross rent of {money(h['state_median_gross_rent'])} (MOE {money(h['state_median_gross_rent_moe'])}).
The ratio of median rent to median renter income is not the B25070 household rent-burden distribution.
Classical measurement error in a regressor attenuates OLS toward zero. Classical measurement error in the dependent
variable inflates standard errors without biasing coefficients. ACS uncertainty does not necessarily attenuate every
coefficient. Metropolitan elasticity estimates are not municipal rental-market estimates. Hypothetical Policy Lab
scenarios are not empirical forecasts.</p>
<h2>11. Limitations and conclusion</h2>
<p>ACS five-year averages, margins of error, imputed permits, island fallback weights, and a two-period design limit
causal interpretation. The municipal record covers all 351 cities and towns. Missing rents remain missing.
No causal claim is made.</p>
<h2>Author contributions and disclosure</h2>
<p>Wilfred Assolloh, Bunker Hill Community College, is the sole author.</p>
<p>{DISCLOSURE}</p>
<h2>References</h2>
{bibliography_html()}
"""
    return html_page("Main Working Paper", body, CSS)


def build_appendix(bundle: dict) -> str:
    q = bundle["quality"]
    audit = bundle["audit"]
    dictionary = bundle["dictionary"]
    robustness = bundle["robustness"]
    spatial = bundle["spatial"]
    sim = bundle["simulator"]
    core = bundle["analysis"]["core_suite"]
    latest = bundle["latest"]
    cv_counts = latest["median_gross_rent_cv_class"].value_counts(dropna=False).to_dict()
    audit_rows = "".join(
        f"<tr><td>{row['name']}</td><td>{num(row['population'], 0)}</td><td>{num(row['renter_occupied'], 0)}</td></tr>"
        for row in audit["municipalities"]
    )
    dict_rows = "".join(
        f"<tr><td>{row['name']}</td><td>{row['label']}</td><td>{row['table_or_code']}</td></tr>"
        for row in dictionary["variables"]
    )
    loco_rows = "".join(
        "<tr>"
        f"<td>{COUNTY_NAMES.get(str(row['excluded_county_fips']).zfill(3), row['excluded_county_fips'])}</td>"
        f"<td>{row['nobs']}</td>"
        f"<td>{num(row['ln_income_coef'], 3)}</td>"
        f"<td>[{num(row['ci95_low'], 3)}, {num(row['ci95_high'], 3)}]</td>"
        "</tr>"
        for row in robustness["leave_one_county_out"]
    )
    fallback_rows = "".join(
        f"<tr><td>{row['geoid']}</td><td>{row['neighbor_geoid']}</td><td>{num(row['distance_miles'], 2)}</td></tr>"
        for row in spatial["weights"]["fallback_links"]
    )
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Technical Appendix · v7.0.2</p>
<h1>Technical appendix</h1>
<p class="meta"><strong>Wilfred Assolloh</strong>, Bunker Hill Community College<br/>
wilfred.assolloh@bhcc.edu · 26 December 2026</p>
<h2>A. Data dictionary</h2>
<table><thead><tr><th>Variable</th><th>Label</th><th>Code</th></tr></thead><tbody>{dict_rows}</tbody></table>
<h2>B. Missing median-rent audit</h2>
<p>{audit['note']}</p>
<table><thead><tr><th>Municipality</th><th>Population</th><th>Renter units</th></tr></thead><tbody>{audit_rows}</tbody></table>
<h2>C. CV reliability distribution</h2>
<p>High: {cv_counts.get('High', 0)}. Moderate: {cv_counts.get('Moderate', 0)}.
Low: {cv_counts.get('Low', 0)}. Missing: {cv_counts.get('Missing', 0)}.
Classes use SE = MOE/1.645 and CV = SE/estimate: High CV &lt; 15%, Moderate 15% ≤ CV &lt; 30%, Low CV ≥ 30%.</p>
<p>ACS 2024 coverage: {q['n_municipalities_latest']} municipalities. Missing median gross rent: {q['missing_latest']['median_gross_rent']}.</p>
<h2>D. Diagnostics</h2>
{coef_table(core['log_log_baseline'])}
<p>Breusch–Pagan p={pval(core['baseline_diagnostics']['breusch_pagan']['lm_pvalue'])}.
White p={pval(core['baseline_diagnostics']['white']['lm_pvalue'])}.
Ramsey RESET p={pval(core['baseline_diagnostics']['ramsey_reset']['p_value'])}.</p>
<table><thead><tr><th>Term</th><th>VIF</th></tr></thead><tbody>
{''.join(f"<tr><td>{row['term']}</td><td>{num(row['vif'], 3)}</td></tr>" for row in core['baseline_diagnostics']['vif'])}
</tbody></table>
<table><thead><tr><th>Municipality</th><th>Cook D</th><th>Leverage</th></tr></thead><tbody>
{''.join(f"<tr><td>{row['name']}</td><td>{num(row['cooks_d'], 3)}</td><td>{num(row['leverage'], 3)}</td></tr>" for row in core['baseline_diagnostics']['influential_municipalities'])}
</tbody></table>
<h2>D2. Additional specifications</h2>
{coef_table(core['wls_renter_weighted'])}
{coef_table(core['quantile_regression']['0.5'])}
<p>SAR coefficients: {', '.join(f"{name}={num(val, 3)}" for name, val in zip(spatial['sar']['coefficient_names'], spatial['sar']['coefficients'], strict=False))}.
SEM coefficients: {', '.join(f"{name}={num(val, 3)}" for name, val in zip(spatial['sem']['coefficient_names'], spatial['sem']['coefficients'], strict=False))}.</p>
<h2>E. Leave-one-county-out</h2>
<table><thead><tr><th>Excluded county</th><th>N</th><th>ln(income)</th><th>95% CI</th></tr></thead><tbody>{loco_rows}</tbody></table>
<h2>E2. Expanded-control diagnostics</h2>
<p>White p={pval(core['expanded_diagnostics']['white']['lm_pvalue'])}.
Ramsey RESET p={pval(core['expanded_diagnostics']['ramsey_reset']['p_value'])}.</p>
<table><thead><tr><th>Term</th><th>VIF</th></tr></thead><tbody>
{''.join(f"<tr><td>{row['term']}</td><td>{num(row['vif'], 3)}</td></tr>" for row in core['expanded_diagnostics']['vif'])}
</tbody></table>
<p>Residual summary for the baseline model: N={core['baseline_diagnostics']['residual_summary']['n']},
mean {num(core['baseline_diagnostics']['residual_summary']['mean'], 4)},
SD {num(core['baseline_diagnostics']['residual_summary']['sd'], 4)},
min {num(core['baseline_diagnostics']['residual_summary']['min'], 3)},
max {num(core['baseline_diagnostics']['residual_summary']['max'], 3)}.</p>
<h2>F. Spatial weights</h2>
<p>{' '.join(spatial['notes'])}</p>
<p>Global Moran’s I, ln(rent): {num(spatial['moran_ln_rent']['I'], 3)}, p={spatial['moran_ln_rent']['p_value_permutation']}.
Residual Moran’s I: {num(spatial['moran_ols_residuals']['I'], 3)}, p={spatial['moran_ols_residuals']['p_value_permutation']}.
SAR ρ={num(spatial['sar']['rho'], 3)}, log-likelihood {num(spatial['sar']['log_likelihood'], 2)}, AIC {num(spatial['sar']['aic'], 2)}.
SEM λ={num(spatial['sem']['lambda'], 3)}, log-likelihood {num(spatial['sem']['log_likelihood'], 2)}, AIC {num(spatial['sem']['aic'], 2)}.</p>
<p>Queen contiguity from TIGER polygons, row-standardized. Isolated towns before fallback: {len(spatial['weights']['isolated_before_fallback'])}.</p>
<table><thead><tr><th>GEOID</th><th>Fallback neighbor</th><th>Miles</th></tr></thead><tbody>{fallback_rows}</tbody></table>
<h2>G. Solver validation and Monte Carlo</h2>
<p>Isoelastic analytical-numerical price gap: {sim['analytical_numerical_check']['isoelastic_price_gap']:.3e}.
Linear gap: {sim['analytical_numerical_check']['linear_price_gap']:.3e}. Required tolerance: 1e-9.
Monte Carlo draws: {sim['monte_carlo']['draws']}, seed {sim['monte_carlo']['seed']}.
First-half median price {money(sim['monte_carlo']['convergence']['first_half_median_price'], 2)};
full median {money(sim['monte_carlo']['convergence']['full_median_price'], 2)};
absolute difference {num(sim['monte_carlo']['convergence']['abs_diff'], 3)}.</p>
<h2>G2. First-difference investigation</h2>
{coef_table(robustness['first_difference_investigation']['baseline_first_difference'])}
<p>Signal variance of Δln(income): {num(robustness['first_difference_investigation']['signal_variance_d_ln_income'], 4)}.
Approximate MOE noise variance: {num(robustness['first_difference_investigation']['approx_moe_noise_variance_ln_income'], 4)}.
High-precision subsample N={robustness['first_difference_investigation']['high_precision_n']}.</p>
{coef_table(robustness['first_difference_investigation']['renter_weighted_fd'])}
<h2>G3. Robustness income coefficients</h2>
<table><thead><tr><th>Specification</th><th>ln(income)</th><th>95% CI</th><th>N</th></tr></thead><tbody>
<tr><td>Unweighted OLS</td><td>{num(coef_row(robustness['unweighted_ols'], 'ln_income')['coef'], 3)}</td><td>{ci_text(coef_row(robustness['unweighted_ols'], 'ln_income'))}</td><td>{robustness['unweighted_ols']['nobs']}</td></tr>
<tr><td>WLS</td><td>{num(coef_row(robustness['wls_renter_weighted'], 'ln_income')['coef'], 3)}</td><td>{ci_text(coef_row(robustness['wls_renter_weighted'], 'ln_income'))}</td><td>{robustness['wls_renter_weighted']['nobs']}</td></tr>
<tr><td>Excluding Boston</td><td>{num(coef_row(robustness['excluding_boston'], 'ln_income')['coef'], 3)}</td><td>{ci_text(coef_row(robustness['excluding_boston'], 'ln_income'))}</td><td>{robustness['excluding_boston']['nobs']}</td></tr>
<tr><td>Excluding top 5% rents</td><td>{num(coef_row(robustness['excluding_top_5pct_rent'], 'ln_income')['coef'], 3)}</td><td>{ci_text(coef_row(robustness['excluding_top_5pct_rent'], 'ln_income'))}</td><td>{robustness['excluding_top_5pct_rent']['nobs']}</td></tr>
<tr><td>Excluding rent CV ≥ 15%</td><td>{num(coef_row(robustness['excluding_rent_cv_ge_15pct'], 'ln_income')['coef'], 3)}</td><td>{ci_text(coef_row(robustness['excluding_rent_cv_ge_15pct'], 'ln_income'))}</td><td>{robustness['excluding_rent_cv_ge_15pct']['nobs']}</td></tr>
</tbody></table>
<h2>H. MBTA Communities panel</h2>
<p>Section 3A communities: {bundle['mbta']['n_section_3a']}. Other municipalities: {bundle['mbta']['n_not_section_3a']}.
Panel rows: {bundle['mbta']['panel_rows']}. BPS matched municipalities by year:
{', '.join(f"{year}={report['matched_municipalities']}" for year, report in bundle['mbta']['bps_coverage'].items())}.
Source category PDF: {bundle['mbta_classes']['classification']['source']['category_pdf_mass_gov']}.
Archive copy used for retrieval: {bundle['mbta_classes']['classification']['source']['category_pdf_archive']}.</p>
<h2>I. Conley kernel</h2>
<p>The Bartlett weight is 1 − d/c when distance d is below cutoff c, and 0 otherwise. The own-observation weight is 1.
Distances are Haversine kilometers between municipal centroids. Positive-definiteness:
Model A 15/30/50 km:
{bundle['econometric']['models']['model_a_baseline']['conley']['15km']['positive_definite']}/
{bundle['econometric']['models']['model_a_baseline']['conley']['30km']['positive_definite']}/
{bundle['econometric']['models']['model_a_baseline']['conley']['50km']['positive_definite']}.
Model B 15/30/50 km:
{bundle['econometric']['models']['model_b_expanded']['conley']['15km']['positive_definite']}/
{bundle['econometric']['models']['model_b_expanded']['conley']['30km']['positive_definite']}/
{bundle['econometric']['models']['model_b_expanded']['conley']['50km']['positive_definite']}.</p>
<h2>J. Reliability and SIMEX</h2>
<table><thead><tr><th>Series</th><th>Reliability ratio</th><th>N</th></tr></thead><tbody>
{''.join(f"<tr><td>{name}</td><td>{num(row['reliability_ratio'], 3)}</td><td>{row['n']}</td></tr>" for name, row in bundle['measurement']['reliability_ratios'].items())}
</tbody></table>
<table><thead><tr><th>ζ</th><th>Cross-section SIMEX mean coefficient</th></tr></thead><tbody>
{''.join(f"<tr><td>{zeta}</td><td>{num(coef, 3)}</td></tr>" for zeta, coef in zip(bundle['measurement']['simex_cross_section']['zeta'], bundle['measurement']['simex_cross_section']['mean_coef'], strict=False))}
</tbody></table>
<p>{bundle['measurement']['simex_first_difference']['flag']}</p>
<h2>K. Replication</h2>
<p>git clone https://github.com/Wilfred1x/massachusetts-housing-economics-lab.git<br/>
cd massachusetts-housing-economics-lab<br/>
python -m pip install -e ".[dev]"<br/>
python -m scripts.run_pipeline<br/>
python -m ruff check scripts tests paper<br/>
python -m pytest<br/>
python -m paper.publications.build_publications<br/>
cd web-react &amp;&amp; npm install &amp;&amp; npm test &amp;&amp; npm run build</p>
<p>The pipeline writes processed municipal files, the missing-rent audit, the data dictionary, the robustness suite,
and the spatial results. Publication scripts read only those processed outputs.</p>
<p>{DISCLOSURE}</p>
"""
    return html_page("Technical Appendix", body, CSS + "\ntable { page-break-inside: auto; }\n")


def write_pdf(html: str, dest: Path) -> None:
    HTML(string=html, base_url=str(HTML_DIR)).write_pdf(dest)


def set_run_font(run, size=11, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold


def add_p(doc: Document, text: str, bold: bool = False, size: int = 11, center: bool = False):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)
    return p


def add_table(doc: Document, headers: list[str], rows: list[list[str]]):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    for i, header in enumerate(headers):
        table.rows[0].cells[i].text = header
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row):
            table.rows[r].cells[c].text = value
    return table


def stamp_docx(doc: Document, title: str) -> None:
    props = doc.core_properties
    props.author = "Wilfred Assolloh"
    props.title = title
    props.comments = ""
    props.subject = "Massachusetts Housing Economics Lab"
    props.created = STAMP
    props.modified = STAMP
    props.last_modified_by = "Wilfred Assolloh"
    props.category = ""
    props.keywords = ""


def coef_rows(model: dict) -> list[list[str]]:
    rows = []
    for row in model["coefficients"]:
        if str(row["term"]).startswith("county_"):
            continue
        ci = ci_text(row) if row.get("ci95_low") is not None else ""
        rows.append([row["term"], num(row["coef"], 4), num(row["std_err"], 4), ci, pval(row["p_value"])])
    return rows


def build_brief_docx(bundle: dict, dest: Path) -> None:
    a = bundle["analysis"]
    h = a["headline"]
    spatial = bundle["spatial"]
    sim = bundle["simulator"]
    wls = coef_row(a["core_suite"]["wls_renter_weighted"], "ln_income")
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Executive Research Brief, v7.0.2", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "wilfred.assolloh@bhcc.edu", center=True)
    add_p(
        doc,
        f"ACS 2020–2024 statewide median gross rent is {money(h['state_median_gross_rent'])} "
        f"(MOE {money(h['state_median_gross_rent_moe'])}). The unweighted municipal median rent is "
        f"{money(h['municipal_unweighted_median_rent'])}. These two figures are not the same statistic. "
        f"{h['municipalities_missing_median_rent']} municipalities have missing ACS median rent.",
    )
    add_p(doc, f"WLS ln(income) coefficient {num(wls['coef'], 3)}, 95% CI {ci_text(wls)}.")
    add_p(
        doc,
        f"Global Moran's I on ln(rent) is {num(spatial['moran_ln_rent']['I'], 3)}. "
        f"SAR rho is {num(spatial['sar']['rho'], 3)}; SEM lambda is {num(spatial['sem']['lambda'], 3)}.",
    )
    add_p(
        doc,
        f"Monte Carlo rent p5 {money(sim['monte_carlo']['price']['p5'])}, "
        f"p50 {money(sim['monte_carlo']['price']['p50'])}, "
        f"p95 {money(sim['monte_carlo']['price']['p95'])}. These are not regression confidence intervals.",
    )
    add_p(doc, f"Live application: {LIVE_APP}")
    add_p(doc, f"Working paper: {PAPER_PDF}")
    add_p(doc, f"Technical appendix: {APPENDIX_PDF}")
    add_p(doc, f"Repository: {REPO}")
    add_p(doc, f"Release: {RELEASE}")
    add_p(doc, DISCLOSURE)
    stamp_docx(doc, "Massachusetts Housing Economics Lab: Executive Research Brief")
    doc.save(dest)


def build_paper_docx(bundle: dict, dest: Path) -> None:
    a = bundle["analysis"]
    h = a["headline"]
    core = a["core_suite"]
    spatial = bundle["spatial"]
    doc = Document()
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Municipal rents, income, spatial association, and permitted supply in Massachusetts", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "wilfred.assolloh@bhcc.edu", center=True)
    add_p(doc, "Working Paper, v7.0.2", bold=True, size=12, center=True)
    add_p(
        doc,
        f"ACS 2024 statewide median gross rent is {money(h['state_median_gross_rent'])}. "
        f"WLS ln(income) is {num(coef_row(core['wls_renter_weighted'], 'ln_income')['coef'], 3)}. "
        f"Moran's I on ln(rent) is {num(spatial['moran_ln_rent']['I'], 3)}.",
    )
    add_p(doc, "Baseline log-log OLS", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "SE", "95% CI", "p-value"], coef_rows(core["log_log_baseline"]))
    add_p(doc, "WLS", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "SE", "95% CI", "p-value"], coef_rows(core["wls_renter_weighted"]))
    add_p(doc, "Author contributions and disclosure", bold=True, size=12)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College, is the sole author.")
    add_p(doc, DISCLOSURE)
    add_p(doc, "References", bold=True, size=12)
    for item in BIBLIOGRAPHY:
        add_p(doc, item, size=10)
    stamp_docx(doc, "Massachusetts Housing Economics Lab: Main Working Paper")
    doc.save(dest)


def build_appendix_docx(bundle: dict, dest: Path) -> None:
    audit = bundle["audit"]
    sim = bundle["simulator"]
    doc = Document()
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Technical Appendix, v7.0.2", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "wilfred.assolloh@bhcc.edu", center=True)
    add_p(doc, f"Missing median gross rent municipalities: {audit['n_missing_median_gross_rent']}.")
    add_table(
        doc,
        ["Municipality", "Population", "Renter units"],
        [[row["name"], num(row["population"], 0), num(row["renter_occupied"], 0)] for row in audit["municipalities"]],
    )
    add_p(
        doc,
        f"Analytical-numerical isoelastic gap: {sim['analytical_numerical_check']['isoelastic_price_gap']:.3e}.",
    )
    add_p(doc, "python -m scripts.run_pipeline; python -m paper.publications.build_publications")
    add_p(doc, DISCLOSURE)
    stamp_docx(doc, "Massachusetts Housing Economics Lab: Technical Appendix")
    doc.save(dest)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def pdf_pages(path: Path) -> int:
    import subprocess

    out = subprocess.check_output(["pdfinfo", str(path)], text=True)
    for line in out.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":")[1].strip())
    raise RuntimeError(f"No page count for {path}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    bundle = load_bundle()
    docs = {
        "executive_research_brief": build_brief(bundle),
        "main_working_paper": build_paper(bundle),
        "technical_appendix": build_appendix(bundle),
    }
    for name, html in docs.items():
        html_path = HTML_DIR / f"{name}.html"
        html_path.write_text(html, encoding="utf-8")
        write_pdf(html, OUT / f"{name}.pdf")
    build_brief_docx(bundle, OUT / "executive_research_brief.docx")
    build_paper_docx(bundle, OUT / "main_working_paper.docx")
    build_appendix_docx(bundle, OUT / "technical_appendix.docx")

    meta = {"generated": "2026-12-27", "version": "7.0.2", "documents": {}}
    for name in docs:
        pdf = OUT / f"{name}.pdf"
        docx = OUT / f"{name}.docx"
        shutil.copy2(pdf, PUBLIC / pdf.name)
        shutil.copy2(docx, PUBLIC / docx.name)
        shutil.copy2(pdf, DOWNLOADS / pdf.name)
        shutil.copy2(docx, DOWNLOADS / docx.name)
        meta["documents"][name] = {
            "pdf": f"downloads/{pdf.name}",
            "docx": f"downloads/{docx.name}",
            "pages": pdf_pages(pdf),
            "pdf_sha256": sha256(pdf),
            "docx_sha256": sha256(docx),
        }
    (OUT / "publications_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (PUBLIC / "publications_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
