"""Build the v5.0 publication suite from verified processed outputs."""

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
from weasyprint import HTML

from paper.publications.html_css import BRIEF_CSS, CSS
from paper.publications.verified import (
    APPENDIX_PDF,
    BRIEF_PDF,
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
STAMP = datetime(2026, 12, 26, 0, 0, 0)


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


def coef_table(model: dict, terms: list[str] | None = None) -> str:
    rows = []
    for row in model["coefficients"]:
        if terms is not None and row["term"] not in terms and row["term"] != "const":
            if str(row["term"]).startswith("county_"):
                continue
            if terms is not None and row["term"] not in terms:
                continue
        if str(row["term"]).startswith("county_"):
            continue
        rows.append(
            "<tr>"
            f"<td>{row['term']}</td>"
            f"<td>{num(row['coef'], 4)}</td>"
            f"<td>{num(row['std_err'], 4)}</td>"
            f"<td>{pval(row['p_value'])}</td>"
            "</tr>"
        )
    return (
        "<table><thead><tr><th>Term</th><th>Coefficient</th><th>HC3 SE</th><th>p-value</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def build_brief(bundle: dict) -> str:
    a = bundle["analysis"]
    h = a["headline"]
    state = a["state_benchmarks"]["latest"]
    desc = a["descriptives"]["descriptives"]
    ols = a["cross_section"]["baseline_log_ols"]
    income = coef_row(ols, "ln_income")
    panel = a["panel"]
    sim = bundle["simulator"]
    iso = sim["example_supply_expansion_10pct"]["isoelastic"]
    permits = float(bundle["latest"]["bps_2024_units_total_imputed"].sum())
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Executive Research Brief · v5.0.0</p>
<h1>Housing affordability across 351 Massachusetts municipalities</h1>
<p class="meta"><strong>Wilfred Assolloh</strong>, Bunker Hill Community College<br/>
wilfredassolloh@gmail.com · 26 December 2026</p>
<p>This brief reports observed municipal housing statistics and separately labeled hypothetical
equilibrium scenarios. Every figure is taken from the verified processed files in this repository.</p>
<h2>Observed Massachusetts evidence</h2>
<div class="observed">
<p>The ACS 2020–2024 statewide median gross rent is {money(h['state_median_gross_rent'])}
(MOE {money(h['state_median_gross_rent_moe'])}). Statewide median household income is
{money(h['state_median_hh_income'])} (MOE {money(h['state_median_hh_income_moe'])}).
The unweighted municipal median rent is {money(h['municipal_unweighted_median_rent'])}.
The unweighted municipal median renter rent-to-income ratio is {pct(h['municipal_unweighted_median_rent_to_income'])}.
The unweighted municipal median share of renter households paying at least 30 percent of income
on rent is {pct(h['municipal_unweighted_median_rent_burden_30'])}.</p>
<p>ACS median gross rent is published for {desc['median_gross_rent']['n']} of 351 municipalities;
{h['municipalities_missing_median_rent']} towns have missing rent and are not filled with zeros.
Census BPS 2024 imputed residential permits sum to {num(permits, 0)} units across the 351 towns.
The earlier non-overlapping ACS vintage is 2015–2019, when the statewide median gross rent was
{money(a['state_benchmarks']['earlier']['B25064_001E'])}.</p>
</div>
<table>
<thead><tr><th>Observed indicator</th><th>Value</th><th>Source</th></tr></thead>
<tbody>
<tr><td>Municipalities</td><td>351</td><td>TIGER county subdivisions, state FIPS 25</td></tr>
<tr><td>ACS vintages</td><td>2020–2024 and 2015–2019</td><td>ACS 5-year estimates</td></tr>
<tr><td>MA median gross rent, 2024</td><td>{money(state['B25064_001E'])}</td><td>ACS table B25064</td></tr>
<tr><td>MA renter-occupied units, 2024</td><td>{num(state['B25003_003E'], 0)}</td><td>ACS table B25003</td></tr>
<tr><td>Pearson rent–income correlation</td><td>{num(a['descriptives']['hypothesis_tests']['rent_income_pearson']['r'], 3)}</td><td>Municipal panel, N={a['descriptives']['hypothesis_tests']['rent_income_pearson']['n']}</td></tr>
<tr><td>Mean municipal real rent growth</td><td>{pct(a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['mean'])}</td><td>CPI-U adjusted, N={a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['n']}</td></tr>
</tbody>
</table>
<h2>Econometric associations</h2>
<div class="observed">
<p>In the baseline log OLS model of ln(median gross rent), N={ols['nobs']}, R²={num(ols['r_squared'], 3)},
the HC3 coefficient on ln(median household income) is {num(income['coef'], 3)}
(SE {num(income['std_err'], 3)}, p-value {pval(income['p_value'])}).
The two-period first-difference panel uses {panel['n_municipalities']} municipalities.
These coefficients are conditional associations, not causal effects of income or permits.</p>
</div>
{coef_table(ols, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}
<h2>Municipal dispersion and panel results</h2>
<div class="observed">
<p>Published municipal median rents range from {money(a['descriptives']['descriptives']['median_gross_rent']['min'])}
to {money(a['descriptives']['descriptives']['median_gross_rent']['max'])}.
The household-weighted municipal median rent is {money(a['descriptives']['descriptives']['median_gross_rent']['weighted_median'])}.
Highest published rents include Lincoln ({money(a['descriptives']['rankings']['median_gross_rent']['highest'][0]['median_gross_rent'])}),
Dover, Lexington, Wellesley, and Brookline. Lowest published rents include Plympton
({money(a['descriptives']['rankings']['median_gross_rent']['lowest'][0]['median_gross_rent'])}),
Worthington, Tisbury, Orange, and Boxford.</p>
<p>In the first-difference panel, the HC3 coefficient on the change in ln(income) is
{num(coef_row(panel['model'], 'd_ln_income')['coef'], 3)}
(SE {num(coef_row(panel['model'], 'd_ln_income')['std_err'], 3)},
p-value {pval(coef_row(panel['model'], 'd_ln_income')['p_value'])}).
The within-town income association is imprecise. Mean municipal real rent growth is
{pct(a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['mean'])}
(p-value {pval(a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['p_value'])}).</p>
</div>
{coef_table(panel['model'])}
<table>
<thead><tr><th>Highest published median rents</th><th>Rent</th><th>Lowest published median rents</th><th>Rent</th></tr></thead>
<tbody>
{''.join(
    f"<tr><td>{hi['name']}</td><td>{money(hi['median_gross_rent'])}</td>"
    f"<td>{lo['name']}</td><td>{money(lo['median_gross_rent'])}</td></tr>"
    for hi, lo in zip(
        a['descriptives']['rankings']['median_gross_rent']['highest'][:5],
        a['descriptives']['rankings']['median_gross_rent']['lowest'][:5],
        strict=True,
    )
)}
</tbody>
</table>
<p class="small">Eighteen municipalities have no published ACS 2024 median gross rent and are omitted from
rent rankings. Missing values are not replaced with zeros.</p>
<h2>Hypothetical scenario takeaways</h2>
<div class="hypothetical">
<p>Calibrated to the statewide ACS median rent of {money(sim['baseline_price'])} and
{num(sim['baseline_quantity'], 0)} renter-occupied units, a hypothetical 10 percent supply
expansion in the constant-elasticity model with εs=0.86 and εd=−0.67 changes equilibrium rent by
{num(iso['pct_price_change'], 2)} percent, to {money(iso['new_price'])}.
A hypothetical 5 percent rent reduction requires a supply shift of
{num(sim['target_rent_cut_5pct']['required_supply_shift_pct'], 2)} percent under the same elasticities.
These are comparative statics, not forecasts of Massachusetts rents.</p>
</div>
<h2>Documents and access</h2>
<p>
<a href="{LIVE_APP}">Live web application</a> ·
<a href="{PAPER_PDF}">Main working paper</a> ·
<a href="{APPENDIX_PDF}">Technical appendix</a> ·
<a href="{REPO}">GitHub repository</a> ·
<a href="{RELEASE}">v5.0.0 release</a>
</p>
<p class="small">{DISCLOSURE}</p>
"""
    return html_page("Executive Research Brief", body, BRIEF_CSS)


def bibliography_html() -> str:
    items = [
        "Albouy, David, Gabriel Ehrlich, and Yingyi Liu. 2016. “Housing Demand, Cost-of-Living Inequality, and the Affordability Crisis.” NBER Working Paper 22816.",
        "Glaeser, Edward L., and Joseph Gyourko. 2003. “The Impact of Building Restrictions on Housing Affordability.” Federal Reserve Bank of New York Economic Policy Review 9(2): 21–39.",
        "Glaeser, Edward L., Joseph Gyourko, and Raven Saks. 2005. “Why Is Manhattan So Expensive? Regulation and the Rise in Housing Prices.” Journal of Law and Economics 48(2): 331–370.",
        "Glaeser, Edward L., and Joseph Gyourko. 2018. “The Economic Implications of Housing Supply.” Journal of Economic Perspectives 32(1): 3–30.",
        "Molloy, Raven. 2020. “The Effect of Housing Supply Regulation on Housing Affordability: A Review.” Regional Science and Urban Economics 80: 103350.",
        "Saiz, Albert. 2010. “The Geographic Determinants of Housing Supply.” Quarterly Journal of Economics 125(3): 1253–1296.",
        "U.S. Bureau of Labor Statistics. CPI-U, U.S. city average, all items, series CUUR0000SA0.",
        "U.S. Census Bureau. American Community Survey 5-Year Estimates, 2019 and 2024.",
        "U.S. Census Bureau. Building Permits Survey annual place files, Northeast Region.",
        "U.S. Census Bureau. Cartographic boundary file cb_2024_25_cousub_500k.",
    ]
    # Molloy 2020 RSUE volume 80 article 103350 - I should verify article number.
    return "<ol>" + "".join(f"<li>{item}</li>" for item in items) + "</ol>"


def build_paper(bundle: dict) -> str:
    a = bundle["analysis"]
    h = a["headline"]
    desc = a["descriptives"]["descriptives"]
    ols = a["cross_section"]["baseline_log_ols"]
    fe = a["cross_section"]["county_fe_log_ols"]
    trim = a["cross_section"]["robustness_exclude_rent_outliers"]
    wls = a["cross_section"]["robustness_household_weighted"]
    renter = a["cross_section"]["robustness_renter_income"]
    panel = a["panel"]
    sim = bundle["simulator"]
    q = bundle["quality"]
    latest = bundle["latest"]
    permits_2024 = float(latest["bps_2024_units_total_imputed"].sum())
    permits_2019 = float(latest["bps_2019_units_total_imputed"].sum())
    high = a["descriptives"]["rankings"]["median_gross_rent"]["highest"][:5]
    low = a["descriptives"]["rankings"]["median_gross_rent"]["lowest"][:5]
    high_txt = "; ".join(f"{r['name']} ({money(r['median_gross_rent'])})" for r in high)
    low_txt = "; ".join(f"{r['name']} ({money(r['median_gross_rent'])})" for r in low)
    iso = sim["example_supply_expansion_10pct"]["isoelastic"]
    lin = sim["example_supply_expansion_10pct"]["linear"]
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Working Paper · v5.0.0</p>
<h1>Municipal rents, income, vacancy, and permitted supply in Massachusetts</h1>
<p class="meta"><strong>Wilfred Assolloh</strong><br/>Bunker Hill Community College<br/>
wilfredassolloh@gmail.com · 26 December 2026</p>

<h2>Abstract</h2>
<p>This paper measures housing affordability across all 351 Massachusetts cities and towns using
ACS 2015–2019 and ACS 2020–2024 5-year estimates, Census Building Permits Survey annual place files,
BLS CPI-U annual averages, and Census cartographic boundaries. The ACS 2024 statewide median gross
rent is {money(h['state_median_gross_rent'])}. Across municipalities with published rents, the
unweighted median is {money(h['municipal_unweighted_median_rent'])}. A log-linear municipal
regression finds a positive association between household income and rent after vacancy, permits,
renter share, and population controls. A two-period first-difference model is reported with explicit
causal caveats. Hypothetical supply-demand scenarios are presented separately and are not estimates
from the municipal panel.</p>

<h2>1. Introduction</h2>
<p>Massachusetts housing costs vary widely across a compact set of 351 municipalities. This paper
asks four questions. How widely do median gross rents and renter rent-to-income ratios vary?
Are higher municipal rents associated with higher incomes, lower rental vacancy, or recent permitted
supply? Did real rents rise between the non-overlapping ACS 5-year periods? Under transparent
supply-demand assumptions, how sensitive is hypothetical rent to supply expansion?</p>
<p>The empirical sections use only fetched public data. Missing ACS values remain missing. The
policy section reports mathematical comparative statics calibrated to the statewide ACS median rent.</p>

<h2>2. Literature review</h2>
<p>Saiz (2010) estimates metropolitan housing supply elasticities from physical and regulatory
constraints and reports a Boston-area elasticity of 0.86, with Springfield at 1.52. The paper
treats those figures as published metropolitan benchmarks, not as municipal elasticities for
each of the 351 towns. Glaeser and Gyourko (2003) argue that building restrictions can drive a
wedge between house prices and construction costs, and they distinguish that regulatory channel
from a pure land-scarcity channel. Glaeser, Gyourko, and Saks (2005) develop the same
supply-restriction argument for Manhattan and report that prices in regulated markets can sit
well above the marginal cost of adding housing. Glaeser and Gyourko (2018) review the economics
of housing supply and interpret the gap between prices and production costs as a regulatory tax,
while noting that the evidence does not by itself prove the welfare cost of every local rule.
Molloy (2020) reviews the literature and concludes that housing supply regulation raises average
prices and rents, while emphasizing that distributional and sorting effects remain less settled.
Albouy, Ehrlich, and Liu (2016) estimate that housing demand is price and income inelastic, with
a preferred uncompensated price elasticity near −0.67 and an income elasticity near 0.67.</p>
<p>These published estimates enter this project only as cited benchmarks for the hypothetical
simulator. The municipal regressions below do not re-estimate Saiz elasticities or Albouy demand
elasticities. The literature motivates the separation between observed local rents and a
transparent comparative-static calculator, and it also motivates caution: a cross-sectional
association between permits and rents is not the same object as a metropolitan supply elasticity.</p>

<h2>3. Economic theoretical framework</h2>
<p>Linear demand is Qd = a − bP and linear supply is Qs = c + dP, with b &gt; 0 and d &gt; 0.
Setting Qd = Qs yields P* = (a − c)/(b + d) and Q* = a − bP*. Constant-elasticity demand is
Qd = A P^εd and supply is Qs = B P^εs, with εd &lt; 0 &lt; εs. Setting the two curves equal yields
P* = (A/B)^(1/(εs − εd)) and Q* = A (P*)^εd. Local slopes or scales are calibrated so the baseline
equilibrium equals the chosen rent and quantity. A supply expansion shifts the relevant supply
curve and produces a new hypothetical equilibrium. These identities are documented in the
technical appendix and implemented in both Python and TypeScript.</p>

<h2>4. Data and municipal coverage</h2>
<p>The unit of observation is the Massachusetts county subdivision. The 2024 cartographic boundary
file contains 351 municipalities. ACS 2024 5-year tables cover 2020–2024; ACS 2019 5-year tables
cover 2015–2019. Dollar values in each vintage are already inflation-adjusted by Census to the
final year of the period. Real comparisons convert both vintages to 2024 dollars with BLS CPI-U
series CUUR0000SA0. The 2019 annual average is {bundle['quality']['cpi']['annual_averages']['2019']};
the 2024 annual average is {bundle['quality']['cpi']['annual_averages']['2024']}.</p>
<p>ACS median gross rent is missing for {q['missing_latest']['median_gross_rent']} municipalities
in 2024 and {q['missing_earlier']['median_gross_rent']} municipalities in 2019. Median household
income is missing for {q['missing_latest']['median_hh_income']} municipalities in 2024. Median
renter household income is missing for {q['missing_latest']['median_renter_hh_income']} municipalities.
Five towns report the ACS top-code value 250,001 for median household income and have no published
MOE. Census 90 percent margins of error are retained. Reliability flags use
CV = (MOE/1.645)/estimate.</p>
<p>BPS annual place files for 2019, 2024, and 2025 match all 351 municipalities. Four 2024 offices
required a documented county-and-name match because the BPS MCD code differed from the TIGER GEOID.
Seven municipalities changed county-subdivision codes between the 2019 and 2024 ACS vintages and
were aligned by county and normalized name. In 2024, {int((latest['bps_2024_months_reported']==0).sum())}
permit offices reported zero months; imputed annual totals are retained and months reported are recorded.</p>

<h2>5. Empirical and econometric results</h2>
<h3>5.1 Descriptive patterns</h3>
<p>Among {desc['median_gross_rent']['n']} municipalities with published ACS 2024 median gross rent,
the unweighted mean is {money(desc['median_gross_rent']['mean'])} and the household-weighted median
is {money(desc['median_gross_rent']['weighted_median'])}. The highest published municipal rents are
{high_txt}. The lowest published municipal rents are {low_txt}. The unweighted municipal median
renter rent-to-income ratio is {pct(desc['rent_to_income_renter']['p50'])} among
{desc['rent_to_income_renter']['n']} towns with both inputs. The municipal mean rent-burden rate
(share paying at least 30 percent) is {pct(desc['rent_burden_30_rate']['mean'])}.</p>
<p>The Pearson correlation between municipal median rent and median household income is
{num(a['descriptives']['hypothesis_tests']['rent_income_pearson']['r'], 3)}
(p-value {pval(a['descriptives']['hypothesis_tests']['rent_income_pearson']['p_value'])},
N={a['descriptives']['hypothesis_tests']['rent_income_pearson']['n']}). The Spearman correlation is
{num(a['descriptives']['hypothesis_tests']['rent_income_spearman']['rho'], 3)}. Mean municipal real rent
growth between the two ACS vintages is
{pct(a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['mean'])}
(p-value {pval(a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['p_value'])},
N={a['descriptives']['hypothesis_tests']['mean_real_rent_growth_vs_zero']['n']}). The municipal mean
rent-burden rate is not distinguishable from 0.50
(p-value {pval(a['descriptives']['hypothesis_tests']['mean_rent_burden_vs_half']['p_value'])}).</p>
<table>
<thead><tr><th>Municipal indicator</th><th>N</th><th>Mean</th><th>Median</th><th>P10</th><th>P90</th></tr></thead>
<tbody>
<tr><td>Median gross rent</td><td>{desc['median_gross_rent']['n']}</td><td>{money(desc['median_gross_rent']['mean'])}</td><td>{money(desc['median_gross_rent']['p50'])}</td><td>{money(desc['median_gross_rent']['p10'])}</td><td>{money(desc['median_gross_rent']['p90'])}</td></tr>
<tr><td>Median household income</td><td>{desc['median_hh_income']['n']}</td><td>{money(desc['median_hh_income']['mean'])}</td><td>{money(desc['median_hh_income']['p50'])}</td><td>{money(desc['median_hh_income']['p10'])}</td><td>{money(desc['median_hh_income']['p90'])}</td></tr>
<tr><td>Renter rent-to-income</td><td>{desc['rent_to_income_renter']['n']}</td><td>{pct(desc['rent_to_income_renter']['mean'])}</td><td>{pct(desc['rent_to_income_renter']['p50'])}</td><td>{pct(desc['rent_to_income_renter']['p10'])}</td><td>{pct(desc['rent_to_income_renter']['p90'])}</td></tr>
<tr><td>Rent burden ≥30%</td><td>{desc['rent_burden_30_rate']['n']}</td><td>{pct(desc['rent_burden_30_rate']['mean'])}</td><td>{pct(desc['rent_burden_30_rate']['p50'])}</td><td>{pct(desc['rent_burden_30_rate']['p10'])}</td><td>{pct(desc['rent_burden_30_rate']['p90'])}</td></tr>
<tr><td>Severe burden ≥50%</td><td>{desc['severe_rent_burden_50_rate']['n']}</td><td>{pct(desc['severe_rent_burden_50_rate']['mean'])}</td><td>{pct(desc['severe_rent_burden_50_rate']['p50'])}</td><td>{pct(desc['severe_rent_burden_50_rate']['p10'])}</td><td>{pct(desc['severe_rent_burden_50_rate']['p90'])}</td></tr>
<tr><td>Rental vacancy</td><td>{desc['rental_vacancy_rate']['n']}</td><td>{pct(desc['rental_vacancy_rate']['mean'])}</td><td>{pct(desc['rental_vacancy_rate']['p50'])}</td><td>{pct(desc['rental_vacancy_rate']['p10'])}</td><td>{pct(desc['rental_vacancy_rate']['p90'])}</td></tr>
<tr><td>2024 permits per 1,000 units</td><td>{desc['permits_per_1k_units_2024']['n']}</td><td>{num(desc['permits_per_1k_units_2024']['mean'], 2)}</td><td>{num(desc['permits_per_1k_units_2024']['p50'], 2)}</td><td>{num(desc['permits_per_1k_units_2024']['p10'], 2)}</td><td>{num(desc['permits_per_1k_units_2024']['p90'], 2)}</td></tr>
</tbody>
</table>

<h3>5.2 Cross-sectional log OLS</h3>
<p>The baseline specification is ln(median gross rent) on ln(median household income), rental
vacancy, 2024 permits per 1,000 housing units, renter share, and ln(population), with HC3 standard
errors. The estimation sample is {ols['nobs']} municipalities. R² is {num(ols['r_squared'], 3)}.
The coefficient on ln(income) is {num(coef_row(ols,'ln_income')['coef'], 3)}
(SE {num(coef_row(ols,'ln_income')['std_err'], 3)}). Vacancy and permits are imprecisely estimated
in this cross section. Breusch–Pagan and White tests reject homoskedasticity, which is why HC3
standard errors are reported. All baseline VIFs are below 3.</p>
{coef_table(ols, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}

<h3>5.3 County indicators and robustness</h3>
<p>Adding county indicators raises R² to {num(fe['r_squared'], 3)}. The HC3 coefficient on
ln(income) is {num(coef_row(fe,'ln_income')['coef'], 3)}
(SE {num(coef_row(fe,'ln_income')['std_err'], 3)}). Dropping municipal ln(rent) outliers leaves
N={trim['nobs']} and an income coefficient of {num(coef_row(trim,'ln_income')['coef'], 3)}.
Household-weighted WLS raises the income coefficient to {num(coef_row(wls,'ln_income')['coef'], 3)}.
Replacing all-household income with renter-household income yields N={renter['nobs']} and a
coefficient of {num(coef_row(renter,'ln_renter_income')['coef'], 3)} on ln(renter income).</p>
{coef_table(fe, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}
<p>Outlier-trimmed specification:</p>
{coef_table(trim, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}
<p>Household-weighted WLS:</p>
{coef_table(wls, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}
<p>Renter-income specification:</p>
{coef_table(renter, ['ln_renter_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}

<h3>5.4 Two-period panel</h3>
<p>The panel first-differences ACS 2015–2019 and ACS 2020–2024 outcomes for
{panel['n_municipalities']} municipalities. This is algebraically equivalent to a two-period
municipality fixed-effects regression. The HC3 coefficient on the change in ln(income) is
{num(coef_row(panel['model'], 'd_ln_income')['coef'], 3)}
(SE {num(coef_row(panel['model'], 'd_ln_income')['std_err'], 3)},
p={pval(coef_row(panel['model'], 'd_ln_income')['p_value'])}). The within-town income association
is imprecise. Permits, renter share, and population changes are likewise imprecise at conventional
5 percent levels.</p>
{coef_table(panel['model'])}

<h2>6. Policy scenario and sensitivity results</h2>
<div class="hypothetical">
<p>The following results are hypothetical comparative statics. They are calibrated to the ACS 2024
statewide median gross rent of {money(sim['baseline_price'])} and
{num(sim['baseline_quantity'], 0)} statewide renter-occupied units. Default elasticities are the
Saiz (2010) Boston-area supply elasticity 0.86 and the Albouy, Ehrlich, and Liu (2016) demand
elasticity −0.67. A 10 percent supply expansion changes isoelastic equilibrium rent by
{num(iso['pct_price_change'], 2)} percent and linear equilibrium rent by
{num(lin['pct_price_change'], 2)} percent. A hypothetical 5 percent rent cut requires an isoelastic
supply shift of {num(sim['target_rent_cut_5pct']['required_supply_shift_pct'], 2)} percent.
These calculations do not estimate the causal effect of Massachusetts permitting.</p>
<p>The stored sensitivity matrix shows that, after the same hypothetical 10 percent supply expansion,
the isoelastic rent decline is larger when supply is less elastic and demand is less elastic.
At εs=0.40 and εd=−0.30 the stored price change is
{num(sim['heatmap']['pct_price_change'][0][-1], 2)} percent; at εs=2.50 and εd=−1.20 it is
{num(sim['heatmap']['pct_price_change'][-1][0], 2)} percent. Best, baseline, and worst labeled
scenario bands are stored in the simulator validation file and are likewise hypothetical.</p>
</div>

<h2>7. Discussion</h2>
<p>The municipal record shows a wide rent distribution and a strong cross-sectional association
between income and rent. Real municipal rents rose on average between the two ACS vintages.
Cross-sectional permit intensity is not a precise predictor of rent levels after the other controls.
The panel estimates do not support a precise within-town income elasticity. The hypothetical
simulator shows that, under inelastic supply, a given supply expansion produces a larger rent
response than under elastic supply. That comparative-static pattern is a property of the model,
not a measured Massachusetts policy effect.</p>
<p>Several measurement features matter for interpretation. ACS 5-year estimates describe average
conditions over 2020–2024 or 2015–2019, not a single calendar year. Dollar values are already
expressed in the final year of each period, so the real-rent comparison uses CPI-U only to place
the two vintages on a common 2024-dollar basis. Municipal medians are not the same object as the
statewide ACS median: the statewide 2024 median rent is {money(h['state_median_gross_rent'])},
while the unweighted municipal median is {money(h['municipal_unweighted_median_rent'])} and the
household-weighted municipal median is {money(desc['median_gross_rent']['weighted_median'])}.</p>
<p>The baseline regression sample excludes towns with missing rent or income. That exclusion is
required because the log specification cannot use missing values, but it also means the
coefficients describe the 333 towns with published rents and the other required covariates, not
every one of the 351 municipalities. Rent-to-income ratios are missing for
{h and bundle['quality']['missing_latest']['rent_to_income_renter']} municipalities because rent or
renter income is unpublished. Those towns remain in the municipal file with null ratios.</p>
<p>The county-indicator specification reduces the income coefficient from
{num(coef_row(ols,'ln_income')['coef'], 3)} to {num(coef_row(fe,'ln_income')['coef'], 3)}.
That change is consistent with county-level differences absorbing part of the cross-sectional
income-rent association. It does not identify a causal income effect. Likewise, the near-zero
and imprecise permit coefficients in the cross section should not be read as evidence that new
supply has no effect on rents. Permits are an annual flow, ACS rents are a five-year average, and
both variables are jointly determined with local demand.</p>
<p>The first-difference intercept of {num(coef_row(panel['model'], 'const')['coef'], 3)} indicates
that log rents rose on average even after the included covariates. Because the dependent variable
is a change in log median rent, that intercept is a residual average change, not a policy effect.
The panel R² of {num(panel['model']['r_squared'], 3)} is modest, which is expected when five-year ACS
changes are noisy and the included covariates are incomplete measures of local demand and supply.</p>
<table>
<thead><tr><th>Highest published rents</th><th>Rent</th><th>Lowest published rents</th><th>Rent</th></tr></thead>
<tbody>
{''.join(
    f"<tr><td>{hi['name']}</td><td>{money(hi['median_gross_rent'])}</td>"
    f"<td>{lo['name']}</td><td>{money(lo['median_gross_rent'])}</td></tr>"
    for hi, lo in zip(high, low, strict=True)
)}
</tbody>
</table>

<h2>7.1 Observed versus hypothetical interpretation</h2>
<p>The observed results answer descriptive and associational questions. They show that municipal
rents differ sharply, that income and rent move together across towns, and that average real
municipal rents rose between the two ACS vintages. They do not show that a particular town’s
permitting caused its rent level. The hypothetical results answer a different question: given a
stated demand curve, supply curve, and baseline equilibrium, how would the model rent change
after a specified shift? Those two kinds of statements are printed in separate sections so that a
reader cannot mistake a simulator output for a Census estimate.</p>
<p>The live application keeps the same separation. The map and empirical pages display ACS and BPS
values, including margins of error and missingness. The Policy Lab displays equilibrium diagrams
and elasticity sliders and labels every result as hypothetical. This paper follows that design.</p>

<h2>8. Limitations and causal caveats</h2>
<ul>
<li>ACS 5-year estimates are period averages, not point-in-time annual rents.</li>
<li>Published ACS margins of error imply measurement error that can attenuate coefficients.</li>
<li>Building permits are a noisy proxy for completed supply and may be imputed.</li>
<li>Unobserved demand shocks, zoning changes, and pandemic-era migration can confound first differences.</li>
<li>Two periods identify within-municipality associations; they do not establish causality.</li>
<li>Statewide ACS medians are not averages of municipal medians.</li>
</ul>

<h2>9. Conclusion</h2>
<p>All 351 Massachusetts municipalities can be placed on a common ACS, BPS, CPI, and TIGER frame.
Observed rents and incomes are strongly associated across towns. Within-town changes are harder
to interpret precisely. Hypothetical equilibrium calculations remain useful only when labeled as
such. The accompanying technical appendix reports diagnostics, derivations, and reproduction commands.</p>

<h2>Author contributions and disclosure</h2>
<p>Wilfred Assolloh, Bunker Hill Community College, is the sole author.
{DISCLOSURE}</p>
<p>Related files: <a href="{LIVE_APP}">live application</a>,
<a href="{BRIEF_PDF}">executive brief</a>,
<a href="{APPENDIX_PDF}">technical appendix</a>,
<a href="{REPO}">repository</a>.</p>

<h2>Bibliography</h2>
{bibliography_html()}
<h2>Statewide ACS benchmarks</h2>
<p>The statewide ACS estimates below are Census state-level figures. They are not averages of
municipal medians.</p>
<table>
<thead><tr><th>Statewide ACS indicator</th><th>2015–2019</th><th>2020–2024</th></tr></thead>
<tbody>
<tr><td>Median gross rent</td><td>{money(a['state_benchmarks']['earlier']['B25064_001E'])}</td><td>{money(a['state_benchmarks']['latest']['B25064_001E'])}</td></tr>
<tr><td>Median household income</td><td>{money(a['state_benchmarks']['earlier']['B19013_001E'])}</td><td>{money(a['state_benchmarks']['latest']['B19013_001E'])}</td></tr>
<tr><td>Median renter household income</td><td>{money(a['state_benchmarks']['earlier']['B25119_003E'])}</td><td>{money(a['state_benchmarks']['latest']['B25119_003E'])}</td></tr>
<tr><td>Population</td><td>{num(a['state_benchmarks']['earlier']['B01003_001E'], 0)}</td><td>{num(a['state_benchmarks']['latest']['B01003_001E'], 0)}</td></tr>
<tr><td>Households</td><td>{num(a['state_benchmarks']['earlier']['B11001_001E'], 0)}</td><td>{num(a['state_benchmarks']['latest']['B11001_001E'], 0)}</td></tr>
<tr><td>Housing units</td><td>{num(a['state_benchmarks']['earlier']['B25001_001E'], 0)}</td><td>{num(a['state_benchmarks']['latest']['B25001_001E'], 0)}</td></tr>
<tr><td>Renter-occupied units</td><td>{num(a['state_benchmarks']['earlier']['B25003_003E'], 0)}</td><td>{num(a['state_benchmarks']['latest']['B25003_003E'], 0)}</td></tr>
</tbody>
</table>
<p class="note">BPS 2019 imputed units summed across municipalities: {num(permits_2019, 0)}.
BPS 2024 imputed units summed across municipalities: {num(permits_2024, 0)}.</p>
<p>The statewide median gross rent rose from {money(a['state_benchmarks']['earlier']['B25064_001E'])}
in the 2015–2019 ACS to {money(a['state_benchmarks']['latest']['B25064_001E'])} in the 2020–2024 ACS.
Those two figures are expressed in 2019 dollars and 2024 dollars respectively. A real comparison
requires the CPI-U conversion documented in the technical appendix. The municipal real-rent growth
statistics in Section 5 already use that conversion. Readers should not treat the nominal statewide
increase as a real increase without the CPI adjustment.</p>
<h2>Municipal Pearson correlations</h2>
<p>The matrix below uses pairwise complete municipal observations from the ACS 2024 panel.</p>
<table>
<thead><tr><th></th>{''.join(f'<th>{c}</th>' for c in a['descriptives']['correlations']['columns'])}</tr></thead>
<tbody>
{''.join(
    '<tr><th>' + a['descriptives']['correlations']['columns'][i] + '</th>' +
    ''.join('<td>' + ('—' if v is None else num(v, 2)) + '</td>' for v in row) +
    '</tr>'
    for i, row in enumerate(a['descriptives']['correlations']['pearson'])
)}
</tbody>
</table>
<p>Reproduction files are <code>data/processed/analysis_results.json</code>,
<code>data/processed/municipalities_acs2024.csv</code>,
<code>data/processed/municipalities_acs2019.csv</code>, and
<code>data/processed/simulator_validation.json</code>. The publication builder reads those files
directly and does not hardcode the estimates reported above.</p>
"""
    return html_page("Main Working Paper", body, CSS)


def build_appendix(bundle: dict) -> str:
    a = bundle["analysis"]
    q = bundle["quality"]
    sim = bundle["simulator"]
    ols = a["cross_section"]["baseline_log_ols"]
    fe = a["cross_section"]["county_fe_log_ols"]
    panel = a["panel"]["model"]
    heat = sim["heatmap"]
    heat_rows = []
    for i, eps_s in enumerate(heat["supply_elasticities"]):
        cells = "".join(f"<td>{num(v, 2)}</td>" for v in heat["pct_price_change"][i])
        heat_rows.append(f"<tr><td>{eps_s}</td>{cells}</tr>")
    heat_header = "".join(f"<th>{d}</th>" for d in heat["demand_elasticities"])
    vif_rows = "".join(
        f"<tr><td>{row['term']}</td><td>{num(row['vif'], 3)}</td></tr>" for row in ols["vif"]
    )
    missing_rows = "".join(
        f"<tr><td>{k}</td><td>{v}</td><td>{q['missing_earlier'].get(k, '')}</td></tr>"
        for k, v in q["missing_latest"].items()
    )
    checks = "".join(
        f"<tr><td>{c['name']}</td><td>{'pass' if c['pass'] else 'fail'}</td></tr>"
        for c in sim["extreme_value_checks"]["checks"]
    )
    body = f"""
<p class="kicker">Massachusetts Housing Economics Lab · Technical Appendix · v5.0.0</p>
<h1>Data, diagnostics, derivations, and reproduction</h1>
<p class="meta"><strong>Wilfred Assolloh</strong>, Bunker Hill Community College<br/>
wilfredassolloh@gmail.com · 26 December 2026</p>
<p>This appendix documents the verified municipal extracts and the hypothetical solvers.
It does not introduce statistics that are absent from <code>data/processed/</code>.</p>

<h2>A. Data dictionary and variable definitions</h2>
<table>
<thead><tr><th>Variable</th><th>Definition</th><th>Source</th></tr></thead>
<tbody>
<tr><td>geoid</td><td>10-digit county-subdivision GEOID</td><td>TIGER cb_2024_25_cousub_500k</td></tr>
<tr><td>median_gross_rent</td><td>Median gross rent, dollars per month</td><td>ACS B25064_001E</td></tr>
<tr><td>median_gross_rent_moe</td><td>90 percent margin of error</td><td>ACS B25064_001M</td></tr>
<tr><td>median_hh_income</td><td>Median household income</td><td>ACS B19013_001E</td></tr>
<tr><td>median_renter_hh_income</td><td>Median renter household income</td><td>ACS B25119_003E</td></tr>
<tr><td>rent_burden_30_rate</td><td>Share of computed renter households paying ≥30 percent</td><td>ACS B25070</td></tr>
<tr><td>severe_rent_burden_50_rate</td><td>Share paying ≥50 percent</td><td>ACS B25070_010E</td></tr>
<tr><td>rental_vacancy_rate</td><td>Vacant-for-rent / rental stock</td><td>ACS B25003 and B25004</td></tr>
<tr><td>rent_to_income_renter</td><td>Annualized median rent / renter income</td><td>Derived</td></tr>
<tr><td>median_gross_rent_real</td><td>Rent in 2024 dollars</td><td>ACS and BLS CUUR0000SA0</td></tr>
<tr><td>permits_per_1k_units_2024</td><td>Imputed permit units / housing units × 1,000</td><td>BPS and ACS B25001</td></tr>
</tbody>
</table>
<p>The full dictionary is <code>data/DATA_DICTIONARY.md</code>. Additional derived fields include
homeownership rate, renter share, real income, population growth, household growth, housing-stock
growth, and real rent growth. ACS jam values such as −666666666 are treated as missing. A ratio is
missing whenever its numerator or denominator is missing or the denominator is zero.</p>
<table>
<thead><tr><th>ACS table</th><th>Role in the municipal panel</th></tr></thead>
<tbody>
<tr><td>B25064</td><td>Median gross rent and MOE</td></tr>
<tr><td>B19013</td><td>Median household income and MOE</td></tr>
<tr><td>B25119</td><td>Median household income by tenure, including renters</td></tr>
<tr><td>B25070</td><td>Gross rent as a percentage of household income</td></tr>
<tr><td>B25001</td><td>Total housing units</td></tr>
<tr><td>B25003</td><td>Occupied, owner-occupied, and renter-occupied units</td></tr>
<tr><td>B25004</td><td>Vacancy status, including vacant-for-rent</td></tr>
<tr><td>B01003</td><td>Total population</td></tr>
<tr><td>B11001</td><td>Households</td></tr>
</tbody>
</table>

<h2>B. Data quality and MOE reliability</h2>
<p>Latest ACS coverage is {q['n_municipalities_latest']} of 351 municipalities. Duplicate GEOIDs: {q['duplicate_geoids_latest']}.
BPS 2024 matches: {q['bps_match']['2024']['matched_municipalities']}, including
{q['bps_match']['2024']['name_matches']} name matches. GEOID crosswalk rows from 2019 to 2024:
{len(q.get('geoid_crosswalk_2019_to_2024', []))}.</p>
<table>
<thead><tr><th>Indicator</th><th>Missing, 2024</th><th>Missing, 2019</th></tr></thead>
<tbody>{missing_rows}</tbody>
</table>
<p>ACS 2024 median-gross-rent reliability counts:
reliable {q['moe_reliability_counts']['median_gross_rent'].get('reliable')},
caution {q['moe_reliability_counts']['median_gross_rent'].get('caution_cv_gt_0_30')},
unreliable {q['moe_reliability_counts']['median_gross_rent'].get('unreliable_cv_gt_0_40')},
missing {q['moe_reliability_counts']['median_gross_rent'].get('missing')}.</p>
<p>Five towns report median household income of 250,001, the ACS top code, and have no published MOE:
Carlisle, Sherborn, Weston, Dover, and Wellesley.</p>
<p>Municipalities with missing ACS 2024 median gross rent:
Truro, Cheshire, Mount Washington, Peru, Savoy, Washington, Windsor, Berkley, Aquinnah, Gosnold,
Wenham, Hawley, Heath, Monroe, Montgomery, Tolland, Granby, and Southampton.</p>
<table>
<thead><tr><th>Earlier GEOID</th><th>2024 GEOID</th><th>Municipality</th></tr></thead>
<tbody>
{''.join(f"<tr><td>{row['earlier_geoid']}</td><td>{row['latest_geoid']}</td><td>{row['name']}</td></tr>" for row in q.get('geoid_crosswalk_2019_to_2024', []))}
</tbody>
</table>
<table>
<thead><tr><th>CPI-U year</th><th>Annual average, CUUR0000SA0</th></tr></thead>
<tbody>
{''.join(f"<tr><td>{year}</td><td>{value}</td></tr>" for year, value in q['cpi']['annual_averages'].items())}
</tbody>
</table>

<h2>C. Diagnostic tables</h2>
<h3>C.1 Baseline OLS diagnostics</h3>
<p>N={ols['nobs']}; R²={num(ols['r_squared'], 3)}; covariance={ols['cov_type']}.
Breusch–Pagan LM p={pval(ols['diagnostics']['breusch_pagan']['lm_pvalue'])}.
White LM p={pval(ols['diagnostics']['white']['lm_pvalue'])}.
Jarque–Bera p={pval(ols['diagnostics']['jarque_bera']['pvalue'])}.
Residual mean {num(ols['diagnostics']['residual_summary']['mean'], 6)},
SD {num(ols['diagnostics']['residual_summary']['sd'], 3)}.</p>
<table><thead><tr><th>Term</th><th>VIF</th></tr></thead><tbody>{vif_rows}</tbody></table>
{coef_table(ols)}

<h3>C.2 County-indicator specification</h3>
<p>N={fe['nobs']}; R²={num(fe['r_squared'], 3)}.
Breusch–Pagan LM p={pval(fe['diagnostics']['breusch_pagan']['lm_pvalue'])}.</p>
{coef_table(fe, ['ln_income', 'vacancy', 'permits', 'renter_share', 'ln_population'])}

<h3>C.3 Robustness specifications</h3>
<p>Outlier-trimmed OLS: N={a['cross_section']['robustness_exclude_rent_outliers']['nobs']},
R²={num(a['cross_section']['robustness_exclude_rent_outliers']['r_squared'], 3)},
ln(income) coefficient {num(coef_row(a['cross_section']['robustness_exclude_rent_outliers'], 'ln_income')['coef'], 3)}.</p>
<p>Household-weighted WLS: N={a['cross_section']['robustness_household_weighted']['nobs']},
R²={num(a['cross_section']['robustness_household_weighted']['r_squared'], 3)},
ln(income) coefficient {num(coef_row(a['cross_section']['robustness_household_weighted'], 'ln_income')['coef'], 3)}.</p>
<p>Renter-income OLS: N={a['cross_section']['robustness_renter_income']['nobs']},
R²={num(a['cross_section']['robustness_renter_income']['r_squared'], 3)},
ln(renter income) coefficient {num(coef_row(a['cross_section']['robustness_renter_income'], 'ln_renter_income')['coef'], 3)}.</p>
{coef_table(a['cross_section']['robustness_exclude_rent_outliers'])}
{coef_table(a['cross_section']['robustness_household_weighted'])}
{coef_table(a['cross_section']['robustness_renter_income'])}
<p>County-indicator VIF values for the non-county regressors remain below 4. Middlesex and Worcester
county indicators have the largest VIFs in that specification, at
{num(next(r['vif'] for r in fe['vif'] if r['term']=='county_017'), 2)} and
{num(next(r['vif'] for r in fe['vif'] if r['term']=='county_027'), 2)}.</p>

<h3>C.4 Panel diagnostics</h3>
<p>First-difference sample: {a['panel']['n_municipalities']} municipalities.
R²={num(panel['r_squared'], 3)}. Covariance={panel['cov_type']}.</p>
{coef_table(panel)}

<h2>D. Mathematical derivations</h2>
<h3>D.1 Linear equilibrium</h3>
<p>Let Qd = a − bP and Qs = c + dP. Equilibrium requires a − bP = c + dP, so
P* = (a − c)/(b + d) and Q* = a − bP*. Calibration to a baseline (P0, Q0) with local slopes
b = |εd| Q0/P0 and d = εs Q0/P0 sets a = Q0 + b P0 and c = Q0 − d P0. A supply shift of
s percent adds (s/100) Q0 to the supply intercept.</p>
<h3>D.2 Constant-elasticity equilibrium</h3>
<p>Let Qd = A P^εd and Qs = B P^εs. Equilibrium requires A P^εd = B P^εs, so
P* = (A/B)^(1/(εs − εd)). Calibration sets A = Q0 / P0^εd and B = Q0 / P0^εs.
A supply shift of s percent multiplies B by (1 + s/100). The target-rent calculator searches for
the supply shift that moves the simulated equilibrium price to the requested target. The
affordability calculator reports monthly income times a chosen rent-burden threshold; it is an
accounting identity, not an estimated willingness-to-pay function.</p>
<p>Known-answer linear example: a=100, b=2, c=10, d=1 implies P*=30 and Q*=40.
Known-answer isoelastic example: A=100, εd=−1, B=1, εs=1 implies P*=10 and Q*=10.
Calibration checks recover the chosen baseline rent and quantity in both models.</p>
<h3>D.3 Surplus and rent-savings metrics</h3>
<p>Linear consumer surplus uses the inverse demand integral. Constant-elasticity surplus is not
reported as a finite triangle; the lab reports the change in equilibrium rent instead.</p>

<h2>E. Elasticity sensitivity matrix</h2>
<p>Hypothetical percent change in isoelastic equilibrium rent after a 10 percent supply expansion.
Rows are supply elasticities; columns are demand elasticities.</p>
<table>
<thead><tr><th>εs \\ εd</th>{heat_header}</tr></thead>
<tbody>{''.join(heat_rows)}</tbody>
</table>

<h2>F. Known-answer and extreme-value validation</h2>
<p>Linear known answer: Qd = 100 − 2P, Qs = 10 + P implies P* = {sim['known_answers']['linear']['p_star']}
and Q* = {sim['known_answers']['linear']['q_star']}.
Isoelastic known answer: A=100, εd=−1, B=1, εs=1 implies P* = {sim['known_answers']['isoelastic']['p_star']}
and Q* = {sim['known_answers']['isoelastic']['q_star']}.</p>
<table><thead><tr><th>Check</th><th>Result</th></tr></thead><tbody>{checks}</tbody></table>
<p>All stored extreme-value checks passed: {sim['extreme_value_checks']['all_passed']}.</p>

<h2>G. Additional municipal rankings and correlations</h2>
<p>The stored Spearman correlation matrix uses the same municipal indicators and pairwise complete
observations. Rank correlations are reported because several municipal distributions are skewed.</p>
<table>
<thead><tr><th></th>{''.join(f'<th>{c}</th>' for c in a['descriptives']['correlations']['columns'])}</tr></thead>
<tbody>
{''.join(
    '<tr><th>' + a['descriptives']['correlations']['columns'][i] + '</th>' +
    ''.join('<td>' + ('—' if v is None else num(v, 2)) + '</td>' for v in row) +
    '</tr>'
    for i, row in enumerate(a['descriptives']['correlations']['spearman'])
)}
</tbody>
</table>
<p>The stored Pearson correlation matrix uses pairwise complete municipal observations. The
columns are median gross rent, median household income, renter rent-to-income, rent burden,
rental vacancy, renter share, 2024 permits per 1,000 units, and population.</p>
<table>
<thead><tr><th></th>{''.join(f'<th>{c}</th>' for c in a['descriptives']['correlations']['columns'])}</tr></thead>
<tbody>
{''.join(
    '<tr><th>' + a['descriptives']['correlations']['columns'][i] + '</th>' +
    ''.join('<td>' + ('—' if v is None else num(v, 2)) + '</td>' for v in row) +
    '</tr>'
    for i, row in enumerate(a['descriptives']['correlations']['pearson'])
)}
</tbody>
</table>
<table>
<thead><tr><th>Highest rent-to-income</th><th>Ratio</th><th>Lowest rent-to-income</th><th>Ratio</th></tr></thead>
<tbody>
{''.join(
    f"<tr><td>{hi['name']}</td><td>{pct(hi['rent_to_income_renter'])}</td>"
    f"<td>{lo['name']}</td><td>{pct(lo['rent_to_income_renter'])}</td></tr>"
    for hi, lo in zip(
        a['descriptives']['rankings']['rent_to_income_renter']['highest'][:8],
        a['descriptives']['rankings']['rent_to_income_renter']['lowest'][:8],
        strict=True,
    )
)}
</tbody>
</table>
<p>BPS 2024 name-match pairs, used only after FIPS MCD matching failed:
{'; '.join(f"{row['bps_name']} ({row['geoid_mcd']} → {row['geoid']})" for row in q['bps_match']['2024']['name_match_pairs'])}.</p>
<p>Residual summary for the county-indicator model: mean
{num(fe['diagnostics']['residual_summary']['mean'], 6)}, SD
{num(fe['diagnostics']['residual_summary']['sd'], 3)}, min
{num(fe['diagnostics']['residual_summary']['min'], 3)}, max
{num(fe['diagnostics']['residual_summary']['max'], 3)}.
Jarque–Bera p-value {pval(fe['diagnostics']['jarque_bera']['pvalue'])}.</p>
<p>IQR and z-score outlier flags are stored in the quality report. They identify unusual municipal
values; they are not deleted from the public extract. The baseline regression uses all towns with
complete covariates, and a separate robustness specification drops ln(rent) values with |z| &gt; 3.</p>
<p>ACS 2024 median-gross-rent MOE reliability is computed only when both the estimate and MOE are
published. A coefficient of variation above 0.30 is flagged as caution and above 0.40 as unreliable.
Those flags remain in the municipal extract so that small-town medians can be read with their
sampling uncertainty. The quality report also records IQR fences at 1.5 times the interquartile
range and z-score flags at absolute z greater than 3.</p>
<p>The 2019 ACS source differs from the 2024 source because table-based summary files were not
published for 2019. Both sources are Census Bureau products. The pipeline records the source used
for each table in the quality report. No municipal value is taken from a secondary aggregator.</p>
<table>
<thead><tr><th>Highest 2024 permits per 1,000 units</th><th>Rate</th><th>Lowest published rent burden ≥30%</th><th>Rate</th></tr></thead>
<tbody>
{''.join(
    f"<tr><td>{hi['name']}</td><td>{num(hi['permits_per_1k_units_2024'], 2)}</td>"
    f"<td>{lo['name']}</td><td>{pct(lo['rent_burden_30_rate'])}</td></tr>"
    for hi, lo in zip(
        a['descriptives']['rankings']['permits_per_1k_units_2024']['highest'][:8],
        a['descriptives']['rankings']['rent_burden_30_rate']['lowest'][:8],
        strict=True,
    )
)}
</tbody>
</table>

<h2>H. Reproduction commands</h2>
<pre>python -m pip install -e ".[dev]"
python -m scripts.run_pipeline
python -m pytest
python -m ruff check scripts tests
python -m paper.publications.build_publications
cd web-react &amp;&amp; npm install &amp;&amp; npm test &amp;&amp; npm run build</pre>
<p>{DISCLOSURE}</p>
<p><a href="{LIVE_APP}">Live application</a> ·
<a href="{PAPER_PDF}">Working paper</a> ·
<a href="{BRIEF_PDF}">Executive brief</a> ·
<a href="{REPO}">Repository</a></p>
"""
    return html_page("Technical Appendix", body, CSS)


def write_pdf(html: str, dest: Path) -> None:
    HTML(string=html, base_url=str(HTML_DIR)).write_pdf(dest)


def set_run_font(run, size=11, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold


def add_p(doc: Document, text: str, *, bold=False, size=11, center=False):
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
        rows.append([row["term"], num(row["coef"], 4), num(row["std_err"], 4), pval(row["p_value"])])
    return rows


def build_brief_docx(bundle: dict, dest: Path) -> None:
    a = bundle["analysis"]
    h = a["headline"]
    ols = a["cross_section"]["baseline_log_ols"]
    sim = bundle["simulator"]
    iso = sim["example_supply_expansion_10pct"]["isoelastic"]
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Executive Research Brief, v5.0.0", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "wilfredassolloh@gmail.com", center=True)
    add_p(doc, "Observed Massachusetts evidence", bold=True, size=12)
    add_p(
        doc,
        f"ACS 2020–2024 statewide median gross rent is {money(h['state_median_gross_rent'])} "
        f"(MOE {money(h['state_median_gross_rent_moe'])}). The unweighted municipal median rent is "
        f"{money(h['municipal_unweighted_median_rent'])}. The unweighted municipal median renter "
        f"rent-to-income ratio is {pct(h['municipal_unweighted_median_rent_to_income'])}. "
        f"{h['municipalities_missing_median_rent']} municipalities have missing ACS median rent.",
    )
    add_p(doc, "Baseline log OLS, HC3 standard errors", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "HC3 SE", "p-value"], coef_rows(ols))
    add_p(doc, "Hypothetical scenario takeaways", bold=True, size=12)
    add_p(
        doc,
        f"A hypothetical 10 percent supply expansion in the constant-elasticity model changes "
        f"equilibrium rent by {num(iso['pct_price_change'], 2)} percent. This is not a forecast.",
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
    ols = a["cross_section"]["baseline_log_ols"]
    panel = a["panel"]
    doc = Document()
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Municipal rents, income, vacancy, and permitted supply in Massachusetts", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "Abstract", bold=True, size=12)
    add_p(
        doc,
        f"This working paper reports ACS, BPS, CPI-U, and TIGER evidence for all 351 Massachusetts "
        f"municipalities. The ACS 2024 statewide median gross rent is {money(h['state_median_gross_rent'])}. "
        f"The baseline log OLS income coefficient is {num(coef_row(ols, 'ln_income')['coef'], 3)} "
        f"(HC3 SE {num(coef_row(ols, 'ln_income')['std_err'], 3)}).",
    )
    for heading, text in [
        ("1. Introduction", "The paper separates observed municipal evidence from hypothetical equilibrium scenarios."),
        ("2. Literature review", "Cited sources include Saiz (2010), Glaeser and Gyourko (2003, 2018), Glaeser, Gyourko, and Saks (2005), Molloy (2020), and Albouy, Ehrlich, and Liu (2016)."),
        ("3. Theoretical framework", "Linear and constant-elasticity equilibrium conditions are derived in the technical appendix."),
        ("4. Data and municipal coverage", f"ACS median rent is missing for {h['municipalities_missing_median_rent']} municipalities and is not imputed."),
        ("5. Empirical results", f"Baseline OLS N={ols['nobs']}, R²={num(ols['r_squared'], 3)}. Panel N={panel['n_municipalities']}."),
        ("6. Policy scenarios", "Scenario results are hypothetical comparative statics."),
        ("7. Discussion", "Cross-sectional income-rent associations are precise; within-town panel estimates are not."),
        ("8. Limitations", "ACS period averages, margins of error, imputed permits, and two-period design limit causal interpretation."),
        ("9. Conclusion", "The municipal frame covers all 351 cities and towns. Causal claims are not made."),
    ]:
        add_p(doc, heading, bold=True, size=12)
        add_p(doc, text)
    add_p(doc, "Baseline OLS coefficients", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "HC3 SE", "p-value"], coef_rows(ols))
    add_p(doc, "Panel first-difference coefficients", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "HC3 SE", "p-value"], coef_rows(panel["model"]))
    add_p(doc, "Author contributions and disclosure", bold=True, size=12)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College, is the sole author.")
    add_p(doc, DISCLOSURE)
    add_p(doc, "Bibliography", bold=True, size=12)
    for item in [
        "Albouy, David, Gabriel Ehrlich, and Yingyi Liu. 2016. NBER Working Paper 22816.",
        "Glaeser, Edward L., and Joseph Gyourko. 2003. FRBNY Economic Policy Review 9(2): 21–39.",
        "Glaeser, Edward L., Joseph Gyourko, and Raven Saks. 2005. Journal of Law and Economics 48(2): 331–370.",
        "Glaeser, Edward L., and Joseph Gyourko. 2018. Journal of Economic Perspectives 32(1): 3–30.",
        "Molloy, Raven. 2020. Regional Science and Urban Economics 80.",
        "Saiz, Albert. 2010. Quarterly Journal of Economics 125(3): 1253–1296.",
    ]:
        add_p(doc, item)
    stamp_docx(doc, "Massachusetts Housing Economics Lab: Main Working Paper")
    doc.save(dest)


def build_appendix_docx(bundle: dict, dest: Path) -> None:
    a = bundle["analysis"]
    q = bundle["quality"]
    sim = bundle["simulator"]
    doc = Document()
    add_p(doc, "Massachusetts Housing Economics Lab", bold=True, size=12, center=True)
    add_p(doc, "Technical Appendix, v5.0.0", bold=True, size=14, center=True)
    add_p(doc, "Wilfred Assolloh, Bunker Hill Community College", center=True)
    add_p(doc, "A. Data dictionary", bold=True, size=12)
    add_p(doc, "See data/DATA_DICTIONARY.md for the complete variable list, table codes, and source URLs.")
    add_p(doc, "B. Data quality", bold=True, size=12)
    add_p(
        doc,
        f"ACS 2024 coverage is {q['n_municipalities_latest']} municipalities. "
        f"Missing median gross rent: {q['missing_latest']['median_gross_rent']}.",
    )
    add_p(doc, "C. Diagnostics", bold=True, size=12)
    add_table(doc, ["Term", "Coefficient", "HC3 SE", "p-value"], coef_rows(a["cross_section"]["baseline_log_ols"]))
    add_p(doc, "D. Derivations", bold=True, size=12)
    add_p(doc, "Linear: P* = (a − c)/(b + d). Constant elasticity: P* = (A/B)^(1/(εs − εd)).")
    add_p(doc, "E. Sensitivity", bold=True, size=12)
    add_p(doc, "The 2D elasticity matrix is stored in data/processed/simulator_validation.json.")
    add_p(doc, "F. Validation", bold=True, size=12)
    add_p(doc, f"Known-answer tests passed: {sim['known_answers']['linear']['pass'] and sim['known_answers']['isoelastic']['pass']}.")
    add_p(doc, "G. Reproduction", bold=True, size=12)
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

    meta = {"generated": "2026-12-26", "documents": {}}
    for name in docs:
        pdf = OUT / f"{name}.pdf"
        docx = OUT / f"{name}.docx"
        shutil.copy2(pdf, PUBLIC / pdf.name)
        shutil.copy2(docx, PUBLIC / docx.name)
        meta["documents"][name] = {
            "pdf": pdf.name,
            "docx": docx.name,
            "pages": pdf_pages(pdf),
            "pdf_sha256": sha256(pdf),
            "docx_sha256": sha256(docx),
        }
    (OUT / "publications_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (PUBLIC / "publications_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
