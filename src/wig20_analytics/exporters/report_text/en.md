---
title: WIG20 Financial Health Report
subtitle: Ten years and the year to date across the twenty members of the WIG20 index
eyebrow: Executive report · Edition {fy}
author: Igor Mieszczakowski · BI Developer & Data Analyst
author_links: github.com/mieszczak14 · linkedin.com/in/igor-mieszczakowski
date_line: Data through {data_through}
disclaimer_title: Disclaimer
disclaimer: This report is for information only and is not investment advice. Figures come from public company filings and market data as of {data_through}. The analysis code is open source under the MIT licence.
toc: Contents
figure: Figure
table: Table
source: Source
source_default: Company filings (ESEF and annual reports), GPW Benchmark, Yahoo Finance (prices, used locally and not redistributed), NBP, Eurostat, GUS; WIG20 Analytics {package_version}
header: WIG20 Financial Health Report
page: Page
---

# Executive summary

This report assesses the financial health of the companies in the WIG20 index over ten years and the year to date. It covers {n_corporates} non-financial corporates and {n_financials} financial institutions, using consolidated IFRS statements through fiscal year {fy} and market data through {data_through}.

[[kpis]]

The tiles above summarise fiscal {fy}. Corporate medians use the {n_corp_fy} of {n_corporates} corporates that have filed figures for that year, and the gaps are listed in the methodology chapter. Corporates and financials are analysed separately, because a bank, an insurer or a debt collector cannot be read through EBITDA, net debt or the current ratio.

The main findings are these.

- Median corporate ROE recovered to {roe_med} in {fy} from {roe_med_prev} in {fy_prev}, but it is still below the {roe_med_peak} reached in {roe_med_peak_year}. The ten-year low was {roe_med_low} in {roe_med_low_year}.
- Financials now out-earn corporates at the median: {fin_roe_med} against {roe_med}, up from {fin_roe_med_first} in {first_fy}. Banks, with a median net interest margin of {bank_nim_med}, drive the change.
- Value creation is uneven. {n_roic_above_wacc} of {n_roic_spread} corporates with a measurable spread earn more than their cost of capital, and the median spread is {roic_minus_wacc_med}. {spread_bottom_name} is furthest below, at {spread_bottom}.
- Balance sheets are conservative. Median net debt / EBITDA is {net_debt_to_ebitda_med}, {n_net_cash} corporates hold net cash, and the number above three times is {n_nd_ebitda_above_3}. {nd_ebitda_top_name} is the most indebted at {nd_ebitda_top}.
- IFRS 16 matters most for companies that lease heavily. On a lease-adjusted basis the median EBITDA margin falls from {ebitda_margin_med} to {ebitda_margin_med_la}, and median net debt / EBITDA falls from {net_debt_to_ebitda_med} to {net_debt_to_ebitda_med_la}.
- The early-warning radar flags {ew_max_name} most often, with {ew_max} of seven signals. {n_ew_3plus} corporates raise three or more signals, and {n_ew_zero} raise none.
- {ytd_top_name} leads the year to date at {ytd_top}. {n_ytd_positive} of {n_companies} members are up, and the Beta ETF WIG20TR, a proxy for the index total return, has gained {etf_ytd}.

[[figure:exec_roe_trend]] Median ROE of corporates and financials by fiscal year

The corporate median opened the period near {roe_med_first}, peaked at {roe_med_peak} in {roe_med_peak_year} and fell to {roe_med_low} in {roe_med_low_year}, the pandemic year. It recovered between 2021 and 2023 to just under the earlier peak, dropped to {roe_med_prev} in {fy_prev} and stands at {roe_med} in {fy}. A median that swings this far over a decade means corporate returns follow the cycle closely.

Financials took a different path. Apart from the dip in 2020, their median stayed close to {fin_roe_med_first} until 2022, then climbed to {fin_roe_med} in {fy}. In {fy_prev} and {fy} the typical financial earned more on equity than the typical corporate, which had not happened in any earlier year of the series.

> Returns are healthy at the median and uneven underneath. {n_roic_above_wacc} of {n_roic_spread} corporates beat their cost of capital, while a few capital-heavy energy and resource groups do not, and {spread_bottom_name} sits at {spread_bottom} against its WACC.

[[pagebreak]]

# Market: ten years and the year to date

The WIG20 holds the {n_companies} largest and most liquid companies on the Warsaw Stock Exchange. Weights below are the {weights_date} snapshot of the index, and returns are total returns, so they include dividends.

[[figure:market_weights]] Index weights by company, coloured by track

The chart ranks the members by weight and colours them by the two tracks used throughout the report: corporates in indigo and financials in slate. {weight_top_name} has the largest weight at {weight_top}, and the three largest weights together add up to {weight_top3}. Financials hold {weight_financials} of the index between them.

For an analysis of financial health this concentration matters. A handful of names and the banking sector decide how the index behaves, so the headline index return is a weak guide to the typical member.

[[figure:market_ytd]] Year-to-date total return by company against the Beta ETF WIG20TR

~ Total return includes dividends. The dashed line marks the Beta ETF WIG20TR (ETFBW20TR), which serves here as a proxy for the index total return.

The Beta ETF WIG20TR has returned {etf_ytd} since the start of the year. {n_ytd_positive} of {n_companies} members are up, and {ytd_top_name} leads with {ytd_top}, while {ytd_bottom_name} is at the bottom with {ytd_bottom}. The median member returned {ytd_median}, below the proxy, which suggests that the heavier members did better than the typical one.

Red bars mark the members with a negative return. A year-to-date ranking says little about the quality of a business, since it measures how expectations changed over a few months. The later chapters therefore judge health on filed numbers and treat the market data as context.

[[figure:market_cagr]] Annualised total return since 2016 or since listing

The ten-year view reorders the table. Benefit Systems, CD Projekt and Dino Polska lead, with annualised returns well above the Beta ETF bar. ORLEN and Tauron sit just above it, and most banks sit above it as well. {n_cagr_below_etf} members trail it: PGE, Pepco Group, Modivo and Allegro by a wide margin, Alior Bank and KRUK narrowly. The ETF bar itself runs only from {etf_start_year}, when the fund's price history starts, so it covers a shorter window than the full-period bars.

Lighter bars mark companies that listed after 2016, so their returns run from their debut. Dino Polska debuted in 2017, Allegro in 2020 and Pepco Group in 2021. Their figures cover a shorter and, for the two recent listings, a rougher stretch, and they should not be compared one to one with the full-period bars.

[[table:market_table]] The twenty index members: track, index weight, year-to-date and one-year return

Because the data run to {data_through}, the one-year and year-to-date windows overlap for nearly their whole length, and the two columns differ mainly where a share moved sharply around the turn of the year. A company that stands out in both columns has had a lasting move, which is a firmer signal than a single window.

All figures describe today's members. Companies that left the index during the decade are missing, which tends to flatter ten-year averages, and companies that joined later enter at their debut. Ten-year medians and returns therefore describe survivors, not the whole history of the index.

> The index is concentrated: the three largest weights add up to {weight_top3}, and financials account for {weight_financials}. What the WIG20 does says as much about a few names and the banking sector as about the typical company.

[[pagebreak]]

# Corporates

The {n_corporates} corporates are the non-financial members: energy, mining, construction, retail, e-commerce and games. Their statements are read through EBITDA, leverage, liquidity and cash flow, on a reported basis and, where it matters, on a lease-adjusted basis.

## Health matrix

The heat map puts eight measures side by side for fiscal {fy}: ROE, EBITDA margin, the ROIC less WACC spread, net debt / EBITDA, interest cover, the current ratio, free cash flow relative to EBITDA and the Altman Z'' score. Colour shows rank within the peer group. A red cell therefore means weaker than the other corporates, and it does not by itself signal distress.

[[figure:health_matrix]] Health matrix for the latest fiscal year: eight measures ranked within the peer group

~ n/m marks ROE that is not meaningful, a dash marks a value that cannot be computed, and net cash marks negative net debt. Benefit Systems and Modivo have no figures for the year.

No company is strong on every measure and none is weak on all of them. Grupa Kęty has the most even profile: its only clearly soft cell is net debt / EBITDA, and that ratio is modest in absolute terms. CD Projekt leads on margin, liquidity and Altman Z'', although its free cash flow is negative because its capex includes capitalised game development.

PGE and Pepco Group sit at the bottom of the matrix. PGE ranks last on ROE, ROIC less WACC and interest cover and near the bottom on Z'', and Pepco Group combines an n/m ROE with a weak current ratio and the lowest Z''. Some cells are blank for structural reasons. Budimex has no ROIC, because its net cash exceeds its equity, and Pepco Group has no net debt figure for the year.

[[table:corp_table]] Key metrics for corporates in the latest fiscal year

The median corporate earns an ROE of {roe_med} and an EBITDA margin of {ebitda_margin_med}. Median net debt / EBITDA is {net_debt_to_ebitda_med}, or {net_debt_to_ebitda_med_la} when leases are stripped out, and median interest cover is {interest_cover_med}.

Leverage is low across the group. {n_net_cash} corporates hold net cash, {nd_ebitda_top_name} carries the most debt at {nd_ebitda_top} of EBITDA, and the number above three times is {n_nd_ebitda_above_3}. Liquidity is the thinner side: the median current ratio is {current_ratio_med}, barely above one. Retailers run on supplier credit by design, so that ratio needs to be read together with cash flow.

The Altman Z'' column places {z_safe} companies in the safe zone, {z_grey} in the grey zone and {z_distress} in the distress zone. The number of companies without a score is {z_na}, because the filing does not tag a line the score needs, such as retained earnings.

## Profitability over ten years

[[figure:corp_roe_sm]] ROE by corporate against the median of corporates

~ The dashed line is the median of corporates for each fiscal year. Lines break where ROE is flagged n/m or the filing is missing.

The small multiples show how steady each company's returns have been. Budimex, Grupa Kęty and Dino Polska stay above the median for most of the decade, and LPP joined them after 2020. Dino Polska's ROE has declined every year since 2022 and now sits close to the median.

PGE and Tauron spend most of the period below it. PGE is under the median in every year, and its ROE is negative in {fy_prev} and {fy}. Tauron went through a loss in 2020 and has closed most of the gap in {fy}.

The volatile cases follow their industries. ORLEN peaked in 2022 and has earned close to nothing on equity in the last two years, a path typical of a fuel producer after a year of unusually wide margins. KGHM peaked in 2021 and recorded a loss in 2023, which fits a metals business exposed to commodity prices and impairments. CD Projekt's spike in 2020 and quick return to the median are typical of a games developer whose earnings follow release dates. Allegro lost money in 2022 and has recovered each year since. These explanations are context from the industries, and this report does not decompose the drivers.

Some lines are short. Modivo's record is broken by n/m years and ends after 2022, Pepco Group's ROE is n/m in the last two years, and Allegro and Pepco Group listed in 2020 and 2021. The median in any year therefore rests on a group of changing size.

## IFRS 16 and leases

Since 2019 IFRS 16 has put nearly every lease on the balance sheet. Rent leaves operating costs, so EBITDA rises, and the lease liability joins debt. A retailer with a large store network looks both more profitable and more indebted than it did under IAS 17.

To keep companies comparable, every metric in this report exists in two variants. The Reported variant takes the filings as they stand. The Lease-adjusted variant, ex-IFRS 16, treats lease payments as an operating cost and lease liabilities as non-debt, which is how the business looked under IAS 17. Notes rarely tag right-of-use depreciation and lease interest, so the adjustment uses two proxies: the cash repayment of lease liabilities, and lease liabilities multiplied by the cost of debt.

[[figure:ifrs16]] Net debt / EBITDA, reported against lease-adjusted

{ifrs16_gap_name} shows by far the widest gap, from {ifrs16_gap_rep} to {ifrs16_gap_la}. For LPP most of its reported net debt is lease liabilities on a large store network, and its ratio falls from the second highest among the corporates to the middle of the group once leases are removed. ORLEN moves from modest net debt to roughly zero, and Budimex's net cash grows. Tauron and Allegro shift a little. Grupa Kęty, KGHM, Dino Polska and CD Projekt barely move, because leases are small next to their earnings.

PGE shows only its reported value, because its cash flow statement repays loans and leases on one line. Pepco Group is missing, since the filing gives no net debt for the year.

[[table:ifrs16_table]] Lease adjustment: EBITDA margin, net debt / EBITDA and ROIC, reported against lease-adjusted

The median EBITDA margin falls from {ebitda_margin_med} to {ebitda_margin_med_la}, and median net debt / EBITDA from {net_debt_to_ebitda_med} to {net_debt_to_ebitda_med_la}. Both fall because the adjustment takes lease cost out of EBITDA and lease liabilities out of debt, and debt falls by more than earnings. Median interest cover rises from {interest_cover_med} to {interest_cover_med_la}, since lease interest leaves finance costs.

Median ROIC hardly moves, {roic_med} reported against {roic_med_la} lease-adjusted. Operating profit and invested capital shrink together, so the return on what the business actually employs stays similar. The basis column shows how each lease-adjusted row was built, and most rest on the cash-flow proxy, so they are estimates and not tagged figures. For comparing a lessee with a company that owns its assets, the lease-adjusted view is the fairer one. For covenant tests, the definition in the loan agreement decides.

## DuPont five-factor analysis

The DuPont decomposition splits ROE into five factors: the tax burden (net income over pre-tax profit), the interest burden (pre-tax profit over EBIT), the EBIT margin, asset turnover and the equity multiplier. Multiplied, they return ROE exactly. They use total net income and total equity, so the result differs slightly from the headline ROE, which counts only profit and equity attributable to owners.

[[figure:dupont]] Asset turnover against EBIT margin; bubble size is the equity multiplier

The chart shows three different ways to earn a return. CD Projekt has by far the highest margin, the lowest asset turnover and almost no leverage. Dino Polska sits at the opposite end: a thin margin earned on assets that turn faster than anywhere else in the group. Most of the rest cluster in a band of modest margins and moderate turnover.

Bubble size adds the third dimension. Pepco Group has the largest bubble, an equity multiplier far above the group, and this is why its ROE is flagged n/m. PGE sits below the zero line because its EBIT margin is negative.

[[table:dupont_table]] DuPont five-factor decomposition of ROE by corporate

~ The last row is the median of the corporates in the table.

Budimex shows how a high ROE can be built on leverage: its EBIT margin is below the group median, and it is the high equity multiplier that lifts its return. That is common among contractors, who finance part of their operations from client prepayments and payables, but it also means the return depends on a thin equity base. Grupa Kęty reaches a high ROE with a median-level multiplier, above-median margin and fast-turning assets, which is a sturdier mix.

ORLEN pairs a thin EBIT margin with a tax burden far below the other corporates, so a large share of its pre-tax profit goes to tax. Dino Polska earns on volume. A return built on margin and turnover can be repeated year after year, whereas a return built on leverage is more exposed when earnings fall.

## ROIC versus WACC

Return on invested capital is operating profit after tax divided by equity plus net debt. WACC is what that capital costs. A company creates value when ROIC exceeds WACC, and the gap between the two is the spread used here.

[[figure:roic_wacc]] ROIC less WACC spread by corporate, in percentage points

{n_roic_above_wacc} of {n_roic_spread} corporates with a measurable spread earn more than their cost of capital. {spread_top_name} has the widest positive spread at {spread_top}, and {spread_bottom_name} the widest negative at {spread_bottom}. The median spread is {roic_minus_wacc_med}, with median ROIC at {roic_med} against median WACC at {wacc_med}.

KGHM, ORLEN and PGE sit below the line. All are capital-heavy energy or resource groups, where a very large asset base dilutes returns. Tauron, also an energy group, clears its cost of capital. Budimex and Pepco Group have no spread. Budimex's net cash is larger than its equity, which leaves negative invested capital, and Pepco Group has no net debt figure for the year.

[[table:wacc_table]] Cost of capital inputs, WACC and ROIC for corporates

~ Cost of equity = risk-free rate + beta × equity risk premium. WACC weights equity and net debt at book value.

Every company shares the same risk-free rate of {rf}, equity risk premium of {erp} and pre-tax cost of debt of {cost_of_debt}. Differences in WACC therefore come from beta, which runs from {beta_min} to {beta_max}, and from the equity weight. LPP shows how the weights matter. It has the highest beta, but its WACC is below the median, because lease liabilities count as net debt in the reported variant and cut its equity weight.

On the lease-adjusted basis the median WACC rises to {wacc_med_la}, because lease liabilities leave the debt weight, and the median spread is {roic_minus_wacc_med_la} against {roic_minus_wacc_med} on the reported basis. Book-value weights and a single current beta are simplifications, so the spreads are best read as a ranking and not as precise values.

## Free cash flow

Free cash flow here is cash from operations less capital expenditure, shown as a share of EBITDA. The ratio says how much of operating earnings is left after the business has paid to maintain and grow itself.

[[figure:fcf]] Free cash flow as a share of EBITDA

The median conversion is {fcf_conversion_med}, or {fcf_conversion_med_la} when lease payments are deducted. Together the corporates with data generated {fcf_total_bn} billion zloty of free cash flow, and {fcf_top_name} alone accounts for {fcf_top_share} of it. {n_fcf_negative} corporates have negative free cash flow: KGHM, whose capex exceeded its operating cash flow in the year, and CD Projekt, whose capex includes capitalised game development.

Pepco Group and ORLEN convert most of their EBITDA into free cash flow, while Tauron and PGE convert little, which is typical for utilities that spend heavily on networks and generation. One year is a weak guide, because capital spending is uneven and working capital swings. A very high conversion can reflect timing at least as much as quality.

> Most corporates are financially sound, with low leverage, positive cash flow and a return above their cost of capital. The exceptions are concentrated in capital-heavy energy and resource groups and in Pepco Group, whose balance sheet leaves very little equity.

[[pagebreak]]

# Financials

The {n_financials} financial members are the {n_banks} banks, PZU (insurance) and KRUK (debt collection). A bank has no EBITDA in the usual sense, and leverage is its business model: deposits are its debt and loans are its operating assets. Net debt / EBITDA and the current ratio would mislead, so this chapter uses ROE, net interest margin, cost/income, cost of risk, loans to deposits and regulatory capital (Tier 1).

## Banks

[[figure:fin_roe_sm]] ROE by financial institution against the median of financials

~ The dashed line is the median of the financials for each fiscal year. Lines break where a year is missing.

Until 2022 the median financial earned close to {fin_roe_med_first} on equity, apart from the dip in 2020. From 2023 returns climbed across the banks, and by {fy} the five banks sit in a narrow band: {bank_roe_top_name} leads with {bank_roe_top} and {bank_roe_bottom_name} trails at {bank_roe_bottom}.

The years in between were more scattered. Alior Bank and PKO Bank Polski had a negative ROE in 2020 (for PKO a restated loss), and mBank in 2021 and 2022. Provisions for legal risk on foreign-currency mortgages affected several Polish banks over those years, and the pandemic raised credit costs everywhere, but the filings in this dataset do not break the results down. PZU stayed above the median in most years, and KRUK recovered strongly after its 2020 low.

Some records are incomplete. Alior Bank has no figures before 2019 and none for 2023, and Bank Pekao has no ROE point for 2023.

[[figure:fin_nim_ci]] Net interest margin against cost/income for banks; bubble size is ROE

~ Cost/income uses net interest plus net fee income as the income base, so it will not match the ratios banks publish themselves.

The banks reach similar returns by different routes. Alior Bank has the widest net interest margin, with an above-median cost ratio. Bank Pekao runs the highest cost/income ratio and Erste Bank Polska the lowest, while mBank has the thinnest margin but cost control close to the best. The bubbles are almost the same size, so ROE ends up in a narrow band even though the mix of margin and cost differs.

[[table:bank_table]] Banks: ROE, net interest margin, cost/income, cost of risk, loans to deposits and Tier 1

The median bank earns an ROE of {bank_roe_med} on a net interest margin of {bank_nim_med} and a cost/income ratio of {bank_ci_med}. Cost of risk, the credit loss charge relative to loans, is {bank_cor_med} at the median, which is low.

Deposits fund the loans in full: the median loans-to-deposits ratio is {bank_ltd_med}, and no bank lends out more than it takes in. The median Tier 1 ratio is {bank_tier1_med}. Capital ratios look comfortable, although this report does not compare them with each bank's individual requirement. The weak point is the margin, which depends on the rate cycle discussed in the macro chapter.

## Insurance and debt collection

[[table:nonbank_table]] PZU and KRUK: return, underwriting and leverage measures

PZU earns an ROE of {pzu_roe}. Its combined ratio of {pzu_combined} is below one hundred per cent, so underwriting is profitable before any investment income, and its Solvency II ratio of {pzu_solvency} is far above the regulatory minimum. For an insurer these two measures say more about health than any leverage ratio. PZU has been above the median of the financials in most years, and in the last two years the gap has closed.

KRUK posts an ROE of {kru_roe}, above the best bank at {bank_roe_top}. Its leverage, measured as net debt to cash EBITDA, is {kru_nd_cash_ebitda}, well above the corporate median of {net_debt_to_ebitda_med}. A debt purchaser funds portfolio purchases with bonds and bank debt, so higher leverage belongs to the model, and cash EBITDA reflects the collections that service that debt. KRUK's record starts in 2018, because filings for 2016 and 2017 could not be sourced.

> Financials earn a median {fin_roe_med} on equity, supported by wide margins and low credit losses. The same wide margins are what a falling rate cycle puts at risk.

[[pagebreak]]

# Early-warning radar

The radar turns the corporate metrics into seven yes-or-no signals per company for fiscal {fy}. They are: Altman Z'' in the distress zone, net debt / EBITDA above three times, interest cover below three times, a current ratio below one, negative free cash flow, a negative or n/m ROE, and ROIC below WACC. Missing data never raises a signal. The count is a screen that shows where to look first, and it is not a rating.

[[figure:altman_zones]] Corporates by Altman Z'' zone, by fiscal year

The Altman Z'' score combines working capital, retained earnings, operating profit and the ratio of equity to liabilities into one number with three zones: safe above {altman_safe}, distress below {altman_distress} and grey in between. The safe group was largest in the first two years of the series and has shrunk since, with the grey zone growing to take its place. The distress group peaked in 2019 and 2020, was empty in 2023 and has returned in {fy_prev} and {fy}.

In {fy} the counts are {z_safe} safe, {z_grey} grey and {z_distress} distress, and {z_na} not scored. The rise in distress counts in 2019 may partly reflect IFRS 16, which enlarged balance sheets and liabilities and which the model was never calibrated for. The population also changes, as Allegro enters in 2020 and Pepco Group in 2021, and light bars mark companies that cannot be scored.

[[table:ew_table]] Early-warning signals by corporate

~ Signals are computed on the reported basis. A blank means the metric cannot be computed, and a blank never counts as a signal.

{ew_max_name} raises the most signals, {ew_max} of seven. It trips the distress, interest cover, liquidity, ROE and value signals and is clean only on leverage and cash flow. Even that leverage figure flatters, because PGE's EBITDA adds back impairments, while operating profit and ROIC do not.

Pepco Group comes next, with the distress zone, interest cover below three times, a current ratio below one and an n/m ROE. Its free cash flow is strong, and leverage and spread cannot be judged without net debt. {n_ew_3plus} corporates raise three or more signals, and {n_ew_zero} raise none.

Liquidity is the most frequent signal, raised by {n_ew_liquidity} of {n_corp_fy} companies. Retailers account for most of those cases, and they run on supplier credit by design, so the signal there reflects the business model more than stress. Interest cover is raised {n_ew_cover} times, which is the more serious flag, because it says earnings barely service the debt. The leverage signal is raised {n_nd_ebitda_above_3} times, and negative free cash flow {n_fcf_negative} times.

The Altman Z'' model was estimated decades ago on non-financial, mostly manufacturing firms, and it is a screen, not a forecast. Asset-light and cash-rich businesses such as CD Projekt score very high, and lease-heavy retailers can score low without being close to default. Financial institutions are excluded, because the model's inputs do not fit their balance sheets.

> {n_ew_3plus} corporates raise three or more signals, and {ew_max_name} raises the most. Elsewhere the signals are isolated and mostly reflect business models, such as retail liquidity and game-development capex, and not financial stress.

[[pagebreak]]

# Macro backdrop

Interest rates, inflation and growth feed both halves of the analysis. They set the cost of capital for the corporates and shape the margin of the banks.

[[figure:macro_rates]] NBP reference rate, Polish ten-year yield and HICP inflation

The NBP raised the reference rate from late 2021 to a peak of {nbp_rate_peak}, held it there while HICP inflation peaked at {hicp_peak} in {hicp_peak_period}, and has cut it since. The rate now stands at {nbp_rate} after the decision of {nbp_rate_period}, and the latest inflation reading in the dataset is {hicp} for {hicp_period}.

The ten-year yield did not follow the policy rate down. At {pl10y} in {pl10y_period} it sits well above the {nbp_rate} reference rate. For valuation the long end is what counts: the risk-free rate in the model for fiscal {fy} is the yearly average of the ten-year yield, {rf}. A yield at today's level would feed a higher cost of equity in the next edition, all else equal, and that raises the bar for ROIC.

For banks, the reference rate drives the margin. The jump in bank ROE after 2022 followed the tightening cycle. As the policy rate falls from its {nbp_rate_peak} peak toward {nbp_rate}, asset yields tend to reprice faster than deposit costs, so margin pressure is the main risk to the earnings shown in the financials chapter.

[[figure:macro_gdp]] Real GDP growth, year on year, by quarter

Growth contracted in the pandemic year of 2020, rebounded sharply in 2021 and 2022, and dipped just below zero in the first half of 2023. Since 2024 it has been steady, with the latest reading at {gdp} for {gdp_period}. The trough in growth coincides with the trough in median corporate ROE in {roe_med_low_year}, and the weaker ROE in {fy_prev} follows the slowdown of 2023, although a link between the two would need company-level work.

Sectors react differently. Banks gain from higher rates, and utilities are exposed to regulation of energy prices, a recurring factor since the 2022 inflation shock. This report does not quantify these effects.

> Rates link the two halves of the report: the ten-year yield sets the cost of equity for corporates, and the NBP reference rate drives bank margins.

[[pagebreak]]

# Methodology and data quality

Every metric exists in two variants: Reported, as filed, and Lease-adjusted (ex-IFRS 16). Medians exclude blanks and n/m values, so the group behind a median changes with listings and data gaps. Data run through {data_through}, and the figures come from curated tables that are checked against the recalculated Excel Master workbook.

## Cost of capital assumptions

WACC follows the capital asset pricing model. The cost of equity is the risk-free rate plus beta times the equity risk premium. The risk-free rate is the calendar-year average of the Polish ten-year yield, {rf} for fiscal {fy}. The equity risk premium, {erp}, comes from Damodaran's country-risk datasets for Poland, which add a country premium to a mature-market premium.

Beta is estimated once per company from weekly returns over five years against the Beta ETF WIG20TR and is applied to every year, with values from {beta_min} to {beta_max}. The cost of debt is the NBP reference rate plus a fixed credit spread, which is an author assumption, and it comes to {cost_of_debt} in {fy}. It is taxed at the statutory rate, and the weights are the book values of equity and positive net debt.

[[table:assumptions_table]] Cost of capital assumptions

~ The Beta ETF WIG20TR (ETFBW20TR) is the market proxy for beta because the free price source keeps no history for the index itself.

The simplifications bias the result in known directions. Book weights understate WACC for companies that trade above book value, since equity is the more expensive source and its weight is too low. One current beta imposes today's risk estimate on earlier years, and a fixed spread ignores differences in credit quality. For these reasons the spreads are most useful as a ranking.

## Metric definitions

Corporate ratios use year-end balances; the bank margin and cost of risk use the average of opening and closing balances. ROE is profit attributable to owners over equity attributable to owners. ROIC is EBIT taxed at the statutory rate, divided by equity plus net debt, and it is undefined when invested capital is not positive. Free cash flow is cash from operations less capex, and interest cover is EBIT over finance costs. Altman Z'' uses the form for non-manufacturers and emerging markets.

EBITDA is operating profit plus depreciation and amortisation as tagged. A year with large impairments can therefore show a high net debt / EBITDA. PGE is the exception, because its filings give only a depreciation line that includes impairment, so impairments are added back and its EBITDA is higher. CD Projekt's depreciation and capex include game development.

[[table:formulas_table]] Metric definitions

The definitions follow the filings, so differences in how companies tag their statements show up as differences in ratios. That is why the lease-adjusted rows carry a basis flag and gaps stay blank. Each bank's cost/income uses core income, net interest plus net fees, because it is the one income definition every bank tags in the same way.

ROE is flagged n/m when equity falls below a twentieth of total assets or when ROE is beyond one hundred per cent in either direction. The number of such cases in {fy} is {nm_count}, and the current case is {nm_name} with an ROE of {nm_roe}. It is excluded from medians and left blank in charts.

## Coverage and data quality

[[figure:coverage]] Data coverage by company and fiscal year

The dataset holds {coverage_have} of {coverage_possible} possible company-years, a coverage of {coverage_pct}, counted from each company's listing or from {first_fy}. Some issuers do not publish a consolidated ESEF package that a script can fetch. For most of those years the headline lines were typed in by hand from the annual report, with the page number kept next to each value, and what could not be sourced stays empty.

The red cells are those gaps: Alior Bank for 2016 to 2018 and 2023, KRUK for 2016 and 2017, Benefit Systems for 2024 and 2025, Modivo for 2023 to 2025 and PGE for 2023. Light cells mark years before a listing, as for Allegro and Pepco Group. Medians for the affected years rest on fewer companies, and company-level trends should be read with those holes in mind.

[[table:dq_table]] Data-quality checks by severity

The number of checks that end in error is {dq_error}, so no check blocked a figure in this report. Warnings total {dq_warning}. Of these, {dq_missing} flag missing fundamentals, which are the gaps and partial years above, and {dq_ltm_incomplete} flag incomplete trailing-twelve-month figures, where the interim reports lack a line the calculation needs.

The {dq_info} informational notes record the mix of data sources and tax reconciliations and need no action.

## Known limits

- Survivorship bias. The analysis runs on today's index members, so the ten-year view excludes companies that left the index, and companies listed later start at their debut.
- Index proxy. The index total return is represented by the Beta ETF WIG20TR, whose return differs from the index by fees and tracking error.
- WACC. Weights are book values, and one current five-year beta is applied to every year. Spreads are best read as a ranking.
- Lease adjustment. It rests on two proxies, the cash repayment of lease liabilities and lease liabilities times the cost of debt, because ESEF notes rarely tag right-of-use depreciation or lease interest. PGE's lease-adjusted rows for 2024 and 2025 lack EBITDA and every ratio built on it, because its cash flow statement repays loans and leases on one line.
- Partly filled lease-adjusted rows. Where a filing does not tag right-of-use assets, as for Allegro, Budimex, CD Projekt and KGHM in several years, ROA, asset turnover and Altman Z'' stay empty. Where loans and leases share one balance-sheet line, as for Budimex, KGHM, PGE and Tauron in several years, lease-adjusted net debt, leverage and ROIC stay empty too.
- EBITDA. It is operating profit plus tagged depreciation and amortisation, so years with large impairments can overstate leverage. PGE adds impairments back, and CD Projekt's depreciation and capex include development projects.
- ROE definitions. ROE uses profit and equity attributable to owners, while the DuPont ROE uses total net income and total equity so that the factors multiply out exactly.
- Hand-typed years. Gaps remain for Alior Bank, Benefit Systems, Modivo, PGE and KRUK as shown in the coverage map, and for part of Bank Pekao's results in 2022 and 2023 and Alior Bank's net income in 2022.
- LPP changed its financial year in 2019, so its 2019 figures cover thirteen months, from January 2019 to January 2020, and 2020 is only partly populated.

[[pagebreak]]

# Appendix: lease-adjusted metrics

The table repeats the corporate metrics for the latest fiscal year on the lease-adjusted (ex-IFRS 16) basis. It is meant to be read next to the reported figures in the corporates chapter. A blank cell means that the filing lacks a line the adjustment needs or that the ratio is not defined.

[[table:appendix_la_table]] Lease-adjusted metrics for corporates in the latest fiscal year

The lease-adjusted medians are an EBITDA margin of {ebitda_margin_med_la}, net debt / EBITDA of {net_debt_to_ebitda_med_la}, interest cover of {interest_cover_med_la}, a current ratio of {current_ratio_med_la}, ROIC of {roic_med_la} and WACC of {wacc_med_la}. The median Altman Z'' is {altman_z2_med_la} against {altman_z2_med} on the reported basis, and it rests on fewer companies, since several filings do not tag right-of-use assets.

Lessees look less profitable and less indebted at the same time, so the lease-adjusted view is the fairer one when comparing them with companies that own their assets. The broad conclusions hold on either basis: the median spread over the cost of capital stays positive, and KGHM and ORLEN still earn less than their cost of capital.
