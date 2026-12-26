# Indicator catalog

**Generated** by `scripts/build_catalog.py` from `config/sources-v3.json` + `aggregate_latest.BRIEF_ALIASES` + `aggregate_latest.BRIEF_CONVERSIONS` plus a manually-curated list of derived/cross-source keys. Re-run after adding indicators:

```bash
python3 scripts/build_catalog.py > docs/indicator-catalog.md
```

**64** scraped indicators × **36** brief aliases × **12** unit conversions × **50** derived = **156** total entries.

Read the data contract for column semantics and query examples: [`data-contract.md`](data-contract.md).

**Not listed below** (LOW-3, Opus review round 2, PR-C): the 5 auction-derived yield ids — `bill_bond_rates`, `tbill_182d_yield`, `tbill_364d_yield`, `tbond_5y_yield`, `tbond_10y_yield` — left `config/sources-v3.json` entirely (landmine 49's two-column trap fix) and are now derived from the `auction_results` table by `aggregate_latest._derive_daily_yields_from_auctions` instead of scraped. Their cadence still lives in `sentinel/cadence.py`'s `_SCRAPER_CADENCE`, not here.

---

| Section | metric_id | Unit | Cadence | Source | Valid range | Description |
|---------|-----------|------|---------|--------|-------------|-------------|
| commodities | `food_atta_packet` | `rate` | daily | moa-services.com | [20.0, 200.0] | Retail price — Atta packaged (BDT/kg) |
| commodities | `food_chicken_farm` | `rate` | daily | moa-services.com | [80.0, 400.0] | Retail price — Farm chicken (BDT/kg) |
| commodities | `food_egg_red` | `rate` | daily | moa-services.com | [20.0, 150.0] | Retail price — Red farm egg (BDT/4 pcs) |
| commodities | `food_lentil_moong` | `rate` | daily | DAM | [50.0, 250.0] | Retail price — Moong lentil (BDT/kg) |
| commodities | `food_oil_soybean` | `rate` | daily | DAM | [80.0, 400.0] | Retail price — Soybean oil (BDT/litre) |
| commodities | `food_onion_local` | `rate` | daily | moa-services.com | [20.0, 400.0] | Retail price — Local onion (BDT/kg) |
| commodities | `food_rice_coarse` | `rate` | daily | moa-services.com | [20.0, 200.0] | Retail price — Aman coarse rice (BDT/kg) |
| commodities | `food_sugar_local` | `rate` | daily | moa-services.com | [50.0, 250.0] | Retail price — Sugar local (BDT/kg) |
| commodities (brief alias) | `dam_chicken` | `rate` | daily | moa-services.com | [80.0, 400.0] | Alias of `food_chicken_farm` — Retail price — Farm chicken (BDT/kg) |
| commodities (brief alias) | `dam_egg` | `rate` | daily | moa-services.com | [20.0, 150.0] | Alias of `food_egg_red` — Retail price — Red farm egg (BDT/4 pcs) |
| commodities (brief alias) | `dam_flour` | `rate` | daily | moa-services.com | [20.0, 200.0] | Alias of `food_atta_packet` — Retail price — Atta packaged (BDT/kg) |
| commodities (brief alias) | `dam_lentil` | `rate` | daily | DAM | [50.0, 250.0] | Alias of `food_lentil_moong` — Retail price — Moong lentil (BDT/kg) |
| commodities (brief alias) | `dam_oil` | `rate` | daily | DAM | [80.0, 400.0] | Alias of `food_oil_soybean` — Retail price — Soybean oil (BDT/litre) |
| commodities (brief alias) | `dam_onion` | `rate` | daily | moa-services.com | [20.0, 400.0] | Alias of `food_onion_local` — Retail price — Local onion (BDT/kg) |
| commodities (brief alias) | `dam_rice_coarse` | `rate` | daily | moa-services.com | [20.0, 200.0] | Alias of `food_rice_coarse` — Retail price — Aman coarse rice (BDT/kg) |
| commodities (brief alias) | `dam_sugar` | `rate` | daily | moa-services.com | [50.0, 250.0] | Alias of `food_sugar_local` — Retail price — Sugar local (BDT/kg) |
| commodities (brief alias) | `food_atta_packet_bdt` | `rate` | daily | moa-services.com | [20.0, 200.0] | Alias of `food_atta_packet` — Retail price — Atta packaged (BDT/kg) |
| commodities (brief alias) | `food_chicken_farm_bdt` | `rate` | daily | moa-services.com | [80.0, 400.0] | Alias of `food_chicken_farm` — Retail price — Farm chicken (BDT/kg) |
| commodities (brief alias) | `food_egg_red_bdt` | `rate` | daily | moa-services.com | [20.0, 150.0] | Alias of `food_egg_red` — Retail price — Red farm egg (BDT/4 pcs) |
| commodities (brief alias) | `food_lentil_moong_bdt` | `rate` | daily | DAM | [50.0, 250.0] | Alias of `food_lentil_moong` — Retail price — Moong lentil (BDT/kg) |
| commodities (brief alias) | `food_oil_soybean_bdt` | `rate` | daily | DAM | [80.0, 400.0] | Alias of `food_oil_soybean` — Retail price — Soybean oil (BDT/litre) |
| commodities (brief alias) | `food_onion_local_bdt` | `rate` | daily | moa-services.com | [20.0, 400.0] | Alias of `food_onion_local` — Retail price — Local onion (BDT/kg) |
| commodities (brief alias) | `food_rice_coarse_bdt` | `rate` | daily | moa-services.com | [20.0, 200.0] | Alias of `food_rice_coarse` — Retail price — Aman coarse rice (BDT/kg) |
| commodities (brief alias) | `food_sugar_local_bdt` | `rate` | daily | moa-services.com | [50.0, 250.0] | Alias of `food_sugar_local` — Retail price — Sugar local (BDT/kg) |
| derived (cross-source) | `bofr` | `percent` | daily | — | — | Bangladesh Overnight Financing Rate — Overnight tenor, from BB's Money Market Reference Rate page. Fanned out from `money_market_ref_rate`; as_of = the page's own date header. |
| derived (cross-source) | `bofr_1w` | `percent` | daily | — | — | Bangladesh Overnight Financing Rate — 1W tenor, from BB's Money Market Reference Rate page. Fanned out from `money_market_ref_rate`. |
| derived (cross-source) | `crr_utilisation_pct` | `percent` | monthly | — | — | Derived (S2): deposits_held_with_bb_crr / deposits_of_the_system × 100 — CRR balance held with BB as a % of total system deposits (NOT the regulated statutory maintenance ratio; no hardcoded policy rate). Computed in aggregate_latest._compute_reserve_utilisation, null/zero-denominator safe. Lands in metric_history under its own id. |
| derived (cross-source) | `dommr` | `percent` | daily | — | — | Dhaka Overnight Money Market Rate — Overnight tenor, from BB's Money Market Reference Rate page. Fanned out from `money_market_ref_rate` (whose scalar headline carries the same value); as_of = the page's own business-day date header, never the run date. Series starts 2026-04-15 (launch). |
| derived (cross-source) | `dommr_1w` | `percent` | daily | — | — | Dhaka Overnight Money Market Rate — 1W tenor, from BB's Money Market Reference Rate page. Fanned out from `money_market_ref_rate`. 1M/3M tenors deliberately not captured (accumulation freezes them for days). |
| derived (cross-source) | `gross_npl_stock` | `amount_bdt_crore` | fiscal_year | — | — | Gross non-performing loans of the banking sector — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `imf_eff_outstanding_sdr_mn` | `amount_sdr_mn` | monthly | — | — | Scraper-only (S5): Bangladesh's Extended Arrangements (EFF) outstanding under the combined ECF/EFF/RSF programme, in SDR Million, pulled directly from the IMF 'Financial Position in the Fund' page by scrapers/imf_eff.py (NO BD egress; no config indicator). Reported natively in SDR — NOT converted to USD (SDR/USD drifts). Lands in metric_history under its own id; as_of = the IMF month-end position date. |
| derived (cross-source) | `imf_general_govt_debt_pct_gdp` | `percent` | fiscal_year | — | — | IMF DataMapper GGXWDG_NGDP general-government gross debt as a percentage of GDP. Bangladesh fiscal years end on 30 June. Estimates and projections are preserved in the local timestamped source-payload archive; IMF observations are not treated as independently audited actuals. |
| derived (cross-source) | `lending_share_sector_agriculture` | `percent` | fiscal_year | — | — | Share of lending — Agriculture — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_capital_market` | `percent` | fiscal_year | — | — | Share of lending — Loans to Capital Market — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_consumer_credit` | `percent` | fiscal_year | — | — | Share of lending — Consumer Credit — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_industrial_mfg` | `percent` | fiscal_year | — | — | Share of lending — Industrial (Manufacturing) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_industrial_services` | `percent` | fiscal_year | — | — | Share of lending — Industrial (Services) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_nbfi` | `percent` | fiscal_year | — | — | Share of lending — Credit to NBFI — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_other` | `percent` | fiscal_year | — | — | Share of lending — Other Loans — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lending_share_sector_trade_commerce` | `percent` | fiscal_year | — | — | Share of lending — Trade and Commerce (Commercial Loans) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `lng_price_usd_mmbtu` | `amount_usd_mmbtu` | monthly | — | — | Scraper-only (S11): Liquefied natural gas (Japan) benchmark from the World Bank 'Pink Sheet' Monthly Prices sheet, in USD per mmbtu — the sheet's native unit (carried in the id). Pulled directly from the CMO monthly .xlsx by scrapers/world_bank_pink_sheet.py via stdlib zip/XML (NO BD egress, no new dependency, no config indicator). Lands in metric_history under its own id; as_of = the latest reporting month's end. |
| derived (cross-source) | `loans_outstanding_band_1_10cr` | `amount_bdt_crore` | fiscal_year | — | — | Outstanding loans — Tk 1-10 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `loans_outstanding_band_gt50cr` | `amount_bdt_crore` | fiscal_year | — | — | Outstanding loans — above Tk 50 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `loans_outstanding_band_lt1cr` | `amount_bdt_crore` | fiscal_year | — | — | Outstanding loans — under Tk 1 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `nbr_fytd_collected_cr` | `amount_bdt_crore` | monthly | — | — | NBR fiscal-year-to-date collection — sourced canonically from tax_revenue (BB PDF, deterministic parse, 5% anomaly threshold). News corroborators (TBS, Daily Star) retired 2026-05-25. |
| derived (cross-source) | `nbr_fytd_cross_check` | `string` | monthly | — | — | Cross-check status for nbr_fytd_collected_cr — now always 'single_source_tax_revenue' since the news corroborator path was retired 2026-05-25. Strings only land in latest.json — NOT in metric_history (writer filters strings). |
| derived (cross-source) | `npl_rate_band_10_20cr` | `percent` | fiscal_year | — | — | NPL rate — loans Tk 10-20 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_1_10cr` | `percent` | fiscal_year | — | — | NPL rate — loans Tk 1-10 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_20_30cr` | `percent` | fiscal_year | — | — | NPL rate — loans Tk 20-30 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_30_40cr` | `percent` | fiscal_year | — | — | NPL rate — loans Tk 30-40 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_40_50cr` | `percent` | fiscal_year | — | — | NPL rate — loans Tk 40-50 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_gt50cr` | `percent` | fiscal_year | — | — | NPL rate — loans above Tk 50 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_band_lt1cr` | `percent` | fiscal_year | — | — | NPL rate — loans under Tk 1 crore — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_cmsme_cottage` | `percent` | fiscal_year | — | — | NPL rate — cottage industry — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_cmsme_medium` | `percent` | fiscal_year | — | — | NPL rate — medium enterprise — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_cmsme_overall` | `percent` | fiscal_year | — | — | NPL rate — CMSME overall — static press-sourced series (bb_via_press_static), no scheduled writer. |
| derived (cross-source) | `npl_rate_sector_agriculture` | `percent` | fiscal_year | — | — | NPL rate — Agriculture — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_capital_market` | `percent` | fiscal_year | — | — | NPL rate — Loans to Capital Market — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_consumer_credit` | `percent` | fiscal_year | — | — | NPL rate — Consumer Credit — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_industrial_mfg` | `percent` | fiscal_year | — | — | NPL rate — Industrial (Manufacturing) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_industrial_services` | `percent` | fiscal_year | — | — | NPL rate — Industrial (Services) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_nbfi` | `percent` | fiscal_year | — | — | NPL rate — Credit to NBFI — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_other` | `percent` | fiscal_year | — | — | NPL rate — Other Loans — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sector_trade_commerce` | `percent` | fiscal_year | — | — | NPL rate — Trade and Commerce (Commercial Loans) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sub_construction` | `percent` | fiscal_year | — | — | NPL rate — construction loans — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sub_housing_finance` | `percent` | fiscal_year | — | — | NPL rate — housing finance — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sub_rmg` | `percent` | fiscal_year | — | — | NPL rate — RMG — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `npl_rate_sub_smc_industries` | `percent` | fiscal_year | — | — | NPL rate — other industries (small, medium and cottage) — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). |
| derived (cross-source) | `palm_oil_price_usd_mt` | `amount_usd_mt` | monthly | — | — | Scraper-only (S11): Palm oil benchmark from the World Bank 'Pink Sheet' Monthly Prices sheet, in USD per metric ton — the sheet's native unit (carried in the id). Pulled by scrapers/world_bank_pink_sheet.py via stdlib zip/XML (NO BD egress, no new dependency, no config indicator). as_of = the latest reporting month's end. |
| derived (cross-source) | `rev_gdp_ratio` | `percent` | fiscal_year | — | — | Scraper-only: General government revenue as % of GDP for Bangladesh, from the IMF DataMapper 'rev' indicator, pulled directly by scrapers/fiscal_gdp_ratios.py (NO BD egress; no config indicator — the dead 'news'-stub config entry was removed). One row per year stamped <year>-12-31; latest ~8.3% (2024). Lands in metric_history under its own id. |
| derived (cross-source) | `slr_utilisation_pct` | `percent` | monthly | — | — | Derived (S2): excess_liquid_asset_total_minimum / deposits_of_the_system × 100 — excess liquid assets over the statutory SLR minimum as a % of total system deposits (NOT the regulated maintenance ratio). Computed in aggregate_latest._compute_reserve_utilisation, null/zero-denominator safe. |
| derived (cross-source) | `tax_gdp_ratio` | `percent` | fiscal_year | — | — | Scraper-only: Tax revenue as % of GDP for Bangladesh, from the World Bank API indicator GC.TAX.TOTL.GD.ZS, pulled directly by scrapers/fiscal_gdp_ratios.py (NO BD egress; no config indicator — the dead 'news'-stub config entry was removed). One row per year stamped <year>-12-31. The World Bank series is intentionally stale (stops at 2021 = 7.64%); the true vintage is stamped, NOT the run date. |
| derived (cross-source) | `total_bank_advances` | `amount_bdt_crore` | fiscal_year | — | — | Total loans and advances of the banking sector — from BB FSR Table 2.3 via scrapers/bb_npl_structure.py (annual). Series mixes sources on different bases: the press seed at 2026-03-31 records Tk 17.84 lakh crore (1,784,000 crore) while FSR vintages differ (e.g. 1,820,430 crore at 2025-12-31) — the source column distinguishes them. |
| derived (cross-source) | `wheat_price_usd_mt` | `amount_usd_mt` | monthly | — | — | Scraper-only (S11): Wheat (US SRW) benchmark from the World Bank 'Pink Sheet' Monthly Prices sheet, in USD per metric ton — the sheet's native unit (carried in the id). Pulled by scrapers/world_bank_pink_sheet.py via stdlib zip/XML (NO BD egress, no new dependency, no config indicator). as_of = the latest reporting month's end. |
| equities | `dse_sector_heat` | `sector_dict` | daily | DSE | [-50.0, 50.0] | DSE Sector Heat (8 sectors, % avg) |
| external_sector | `bop_summary` | `amount_usd_bn` | monthly | BB | [-20.0, 20.0] | BOP Summary |
| external_sector | `categorywise_export` | `amount_usd_bn` | fiscal_year | BB | [0.0, 60.0] | Categorywise Export |
| external_sector | `categorywise_fy_import_breakdown` | `amount_usd_bn` | fiscal_year | BB | [0.0, 100.0] | Categorywise FY Import Breakdown |
| external_sector | `fy_export` | `amount_usd_bn` | fiscal_year | BB | [0.0, 60.0] | FY Export |
| external_sector | `fy_import_lc` | `amount_usd_bn` | fiscal_year | BB | [0.0, 100.0] | FY Import LC |
| external_sector | `fy_remittance` | `amount_usd_bn` | fiscal_year | BB | [0.0, 50.0] | FY Remittance |
| external_sector | `monthly_export` | `amount_usd_bn` | monthly | BB | [0.0, 10.0] | Monthly Export |
| external_sector | `monthly_import` | `amount_usd_bn` | monthly | BB | [0.0, 10.0] | Monthly Import |
| external_sector | `monthly_import_lc_opening` | `amount_usd_mn` | monthly | BB | [0.0, 20000.0] | Monthly Import LC Opening |
| external_sector | `monthly_import_lc_settlement` | `amount_usd_mn` | monthly | BB | [0.0, 20000.0] | Monthly Import LC Settlement |
| external_sector | `monthly_remittance` | `amount_usd_bn` | monthly | BB | [0.0, 5.0] | Monthly Remittance |
| external_sector | `remittance_by_country` | `amount_usd_bn` | monthly | BB | [0.0, 10.0] | Remittance by country |
| external_sector (brief conversion) | `remit_fy_mn` | `amount_usd_bn` | fiscal_year | BB | — | Conversion of `fy_remittance` × 1000.0 — FY Remittance |
| external_sector (brief conversion) | `remit_monthly_mn` | `amount_usd_bn` | monthly | BB | — | Conversion of `monthly_remittance` × 1000.0 — Monthly Remittance |
| forex_and_reserves | `fx_reserve_gross_and_bpm6` | `amount_usd_bn` | monthly | BB | [0.0, 100.0] | FX Reserve Gross and BPM6 |
| forex_and_reserves | `usd_bdt_exchange_rate` | `rate` | daily | BB | [80.0, 200.0] | USD/BDT Exchange Rate |
| government_finance | `bank_borrowing_for_deficit_financing` | `amount_bdt_crore` | monthly | BB | [-50000.0, 400000.0] | Bank Borrowing for Deficit Financing |
| government_finance | `debt_domestic_stock_cr` | `amount_bdt_crore` | quarterly | mof.gov.bd | [500000.0, 3000000.0] | Domestic Debt Outstanding Stock (MoF Debt Bulletin; FY25 ~Tk11.95tn). Stock level, NOT the deficit-financing flow domestic_borrowing_for_budget_deficit. |
| government_finance | `debt_external_stock_cr` | `amount_bdt_crore` | quarterly | mof.gov.bd | [300000.0, 3000000.0] | External Debt Outstanding Stock (MoF Debt Bulletin; FY25 ~Tk9.49tn). Stock level, NOT the deficit-financing flow foreign_borrowing_for_budget_deficit. |
| government_finance | `debt_gdp_ratio` | `percent` | quarterly | mof.gov.bd | [10.0, 100.0] | MoF Public Debt-to-GDP Ratio |
| government_finance | `domestic_borrowing_for_budget_deficit` | `amount_bdt_crore` | monthly | BB | [-50000.0, 400000.0] | Domestic Borrowing for Budget Deficit |
| government_finance | `foreign_borrowing_for_budget_deficit` | `amount_bdt_crore` | monthly | BB | [-50000.0, 200000.0] | Foreign Borrowing for Budget Deficit |
| government_finance | `nbr_customs_collected_cr` | `amount_bdt_crore` | monthly | TBS | [10000.0, 800000.0] | NBR FYTD Customs Collection (BDT crore) |
| government_finance | `nbr_it_collected_cr` | `amount_bdt_crore` | monthly | TBS | [10000.0, 800000.0] | NBR FYTD Income Tax Collection (BDT crore) |
| government_finance | `nbr_vat_collected_cr` | `amount_bdt_crore` | monthly | TBS | [10000.0, 800000.0] | NBR FYTD VAT Collection (BDT crore) |
| government_finance | `non_bank_borrowing_for_deficit_financing` | `amount_bdt_crore` | monthly | BB | [-50000.0, 200000.0] | Non-bank borrowing for Deficit Financing |
| government_finance | `non_nbr_tax_revenue` | `amount_bdt_crore` | monthly | mof.gov.bd | [0.0, 60000.0] | Non-NBR Tax Revenue (MoF MFR, FYTD) |
| government_finance | `non_tax_revenue` | `amount_bdt_crore` | monthly | mof.gov.bd | [0.0, 100000.0] | Non-Tax Revenue |
| government_finance | `tax_revenue` | `amount_bdt_crore` | monthly | BB | [0.0, 500000.0] | Tax Revenue |
| government_finance (brief alias) | `nbr_fytd_collected_cr` | `amount_bdt_crore` | monthly | BB | [0.0, 500000.0] | Alias of `tax_revenue` — Tax Revenue |
| government_finance (brief conversion) | `fiscal_bank_borrow_trn` | `amount_bdt_crore` | monthly | BB | — | Conversion of `bank_borrowing_for_deficit_financing` × 1e-05 — Bank Borrowing for Deficit Financing |
| government_finance (brief conversion) | `fiscal_foreign_borrow_trn` | `amount_bdt_crore` | monthly | BB | — | Conversion of `foreign_borrowing_for_budget_deficit` × 1e-05 — Foreign Borrowing for Budget Deficit |
| government_finance (brief conversion) | `fiscal_govt_borrow_trn` | `amount_bdt_crore` | monthly | BB | — | Conversion of `domestic_borrowing_for_budget_deficit` × 1e-05 — Domestic Borrowing for Budget Deficit |
| government_finance (brief conversion) | `fiscal_nbr_collected_trn` | `amount_bdt_crore` | monthly | BB | — | Conversion of `tax_revenue` × 1e-05 — Tax Revenue |
| government_finance (brief conversion) | `nbr_customs_bn` | `amount_bdt_crore` | monthly | TBS | — | Conversion of `nbr_customs_collected_cr` × 0.01 — NBR FYTD Customs Collection (BDT crore) |
| government_finance (brief conversion) | `nbr_it_bn` | `amount_bdt_crore` | monthly | TBS | — | Conversion of `nbr_it_collected_cr` × 0.01 — NBR FYTD Income Tax Collection (BDT crore) |
| government_finance (brief conversion) | `nbr_vat_bn` | `amount_bdt_crore` | monthly | TBS | — | Conversion of `nbr_vat_collected_cr` × 0.01 — NBR FYTD VAT Collection (BDT crore) |
| inflation | `food_inflation` | `percent` | monthly | BB | [0.0, 50.0] | Food Inflation |
| inflation | `general_inflation` | `percent` | monthly | BB | [0.0, 50.0] | General Inflation |
| inflation | `non_food_inflation` | `percent` | monthly | BB | [0.0, 50.0] | Non-Food Inflation |
| inflation | `point_to_point_inflation` | `percent` | monthly | BB | [0.0, 50.0] | Point to Point Inflation |
| inflation (brief alias) | `macro_cpi_food` | `percent` | monthly | BB | [0.0, 50.0] | Alias of `food_inflation` — Food Inflation |
| inflation (brief alias) | `macro_cpi_headline` | `percent` | monthly | BB | [0.0, 50.0] | Alias of `general_inflation` — General Inflation |
| inflation (brief alias) | `macro_cpi_nonfood` | `percent` | monthly | BB | [0.0, 50.0] | Alias of `non_food_inflation` — Non-Food Inflation |
| macro | `current_account_balance` | `amount_usd_bn` | monthly | BB | [-20.0, 20.0] | Current Account Balance |
| macro | `gdp_growth_fy_pct` | `percent` | fiscal_year | BB | [-50.0, 50.0] | GDP Growth Rate |
| monetary_aggregates | `broad_money` | `amount_bdt_crore` | monthly | BB | [0.0, 30000000.0] | Broad Money |
| monetary_aggregates | `currency_outside_bank` | `amount_bdt_crore` | monthly | BB | [0.0, 5000000.0] | Currency Outside Bank |
| monetary_aggregates | `deposits_held_with_bb_crr` | `amount_bdt_crore` | monthly | BB | [0.0, 5000000.0] | Deposits held with BB (CRR) |
| monetary_aggregates | `deposits_of_the_system` | `amount_bdt_crore` | monthly | BB | [0.0, 30000000.0] | Deposits of the system |
| monetary_aggregates | `excess_liquid_asset_total_minimum` | `amount_bdt_crore` | quarterly | BB | [0.0, 5000000.0] | Excess Liquid Asset (Total-Minimum) |
| monetary_aggregates | `m2_growth_yoy_pct` | `percent` | monthly | BB | [-10.0, 40.0] | M2 (Broad Money) Growth YoY |
| monetary_aggregates | `money_multiplier` | `ratio` | monthly | BB | [1.0, 20.0] | Money Multiplier |
| monetary_aggregates | `nsc_outstanding` | `amount_bdt_crore` | monthly | BB | [0.0, 5000000.0] | NSC outstanding |
| monetary_aggregates | `private_sector_credit` | `amount_bdt_crore` | monthly | BB | [0.0, 100000000.0] | Private Sector Credit |
| monetary_aggregates | `private_sector_credit_yoy_pct` | `percent` | monthly | BB | [-30.0, 50.0] | Private Sector Credit Growth YoY |
| monetary_aggregates | `reserve_money` | `amount_bdt_crore` | weekly | BB | [0.0, 10000000.0] | Reserve Money |
| monetary_aggregates (brief alias) | `banking_broad_money` | `amount_bdt_crore` | monthly | BB | [0.0, 30000000.0] | Alias of `broad_money` — Broad Money |
| monetary_aggregates (brief alias) | `banking_deposits` | `amount_bdt_crore` | monthly | BB | [0.0, 30000000.0] | Alias of `deposits_of_the_system` — Deposits of the system |
| monetary_aggregates (brief alias) | `banking_excess_liquid` | `amount_bdt_crore` | quarterly | BB | [0.0, 5000000.0] | Alias of `excess_liquid_asset_total_minimum` — Excess Liquid Asset (Total-Minimum) |
| monetary_aggregates (brief alias) | `banking_money_multiplier` | `ratio` | monthly | BB | [1.0, 20.0] | Alias of `money_multiplier` — Money Multiplier |
| monetary_aggregates (brief alias) | `banking_reserve_money` | `amount_bdt_crore` | weekly | BB | [0.0, 10000000.0] | Alias of `reserve_money` — Reserve Money |
| monetary_aggregates (brief alias) | `macro_credit_growth` | `percent` | monthly | BB | [-30.0, 50.0] | Alias of `private_sector_credit_yoy_pct` — Private Sector Credit Growth YoY |
| monetary_aggregates (brief conversion) | `fiscal_nsc_outstanding` | `amount_bdt_crore` | monthly | BB | — | Conversion of `nsc_outstanding` × 1e-05 — NSC outstanding |
| money_market | `banking_sector_crar` | `percent` | quarterly | BB | [-50.0, 30.0] | Banking Sector CAR (Capital Adequacy Ratio) |
| money_market | `call_money_rate` | `percent` | daily | BB | [0.0, 25.0] | Call money rate |
| money_market | `gross_npl_ratio` | `percent` | quarterly | BB | [0.0, 50.0] | Gross NPL Ratio (Banking Sector) |
| money_market | `gsec_auction` | `amount_bdt_crore` | daily | BB | [0.0, 50000.0] | Next GSEC Auction Notional |
| money_market | `interbank_repo_data` | `amount_bdt_crore` | daily | BB | [0.0, 100000.0] | Interbank Repo Data |
| money_market | `money_market_ref_rate` | `percent` | daily | BB | [0.0, 25.0] | Money Market Reference Rate (DOMMR/BOFR) |
| money_market | `policy_rate_repo` | `percent` | monthly | BB | [3.0, 15.0] | Policy Rate (Repo) |
| money_market | `policy_rate_sdf` | `percent` | monthly | BB | [3.0, 12.0] | Policy Rate Corridor — SDF (floor) |
| money_market | `policy_rate_slf` | `percent` | monthly | BB | [4.0, 16.0] | Policy Rate Corridor — SLF (ceiling) |
| money_market | `treasury_bill_outstanding` | `amount_bdt_mn` | monthly | BB | [0.0, 10000000.0] | Treasury Bill Outstanding |
| money_market | `treasury_bond_outstanding` | `amount_bdt_mn` | monthly | BB | [0.0, 50000000.0] | Treasury Bond Outstanding |
| money_market (brief alias) | `banking_call_money_rate` | `percent` | daily | BB | [0.0, 25.0] | Alias of `call_money_rate` — Call money rate |
| money_market (brief alias) | `banking_car_pct` | `percent` | quarterly | BB | [-50.0, 30.0] | Alias of `banking_sector_crar` — Banking Sector CAR (Capital Adequacy Ratio) |
| money_market (brief alias) | `banking_npl_pct` | `percent` | quarterly | BB | [0.0, 50.0] | Alias of `gross_npl_ratio` — Gross NPL Ratio (Banking Sector) |
| money_market (brief alias) | `gsec_next_auction_cr` | `amount_bdt_crore` | daily | BB | [0.0, 50000.0] | Alias of `gsec_auction` — Next GSEC Auction Notional |
| money_market (brief conversion) | `tbill_outstanding_cr` | `amount_bdt_crore` | monthly | BB | — | Conversion of `treasury_bill_outstanding` × 0.1 — Treasury Bill Outstanding |
| money_market (brief conversion) | `tbond_outstanding_cr` | `amount_bdt_crore` | monthly | BB | — | Conversion of `treasury_bond_outstanding` × 0.1 — Treasury Bond Outstanding |

