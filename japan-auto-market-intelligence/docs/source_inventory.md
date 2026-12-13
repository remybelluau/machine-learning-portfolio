# Source inventory

Checked on 13 December 2026 by opening each page or file. "Not tested" means the content was not verified yet.

**Ease of collection:** A = direct Excel or CSV file, B = PDF or web page to parse, C = manual work or blocked access.

## Sources for version 1

| Source | Content | Period available | Granularity | Format | Language | Ease |
|---|---|---|---|---|---|---|
| [Toyota](https://global.toyota/en/company/profile/production-sales-figures/) | Sales, production, exports, electrified sales (HEV, MHEV, PHEV, FCEV, BEV). Toyota, Daihatsu and Hino on separate rows | Monthly from January 2018 (by country: January 2019) to October 2026; annual from 2007 | Month × country | Excel, 2 files to join | EN, JA | A |
| [Honda](https://global.honda/en/investors/financial_data/monthly.html) | Production, exports, sales in Japan (registered and kei) | Monthly from January 2013 to October 2026 | Month × region | Excel | EN, JA | A |
| Honda, same file | Sales by country and electrified sales by region | Monthly from January 2025 only; annual from 2019 | Month × region | Excel | EN, JA | A |
| [Nissan](https://www.nissan-global.com/EN/IR/PERFORMANCE/RESULT/) | Sales, production, exports | Monthly: Excel from January 2025, PDF from April 2017 (each PDF also gives the year before) | Month × region | Excel, PDF | EN | A for recent months, B for history |
| [JADA, by fuel](https://www.jada.or.jp/pages/342/) (燃料別登録台数) | New passenger car registrations in Japan: petrol, HV, PHV, diesel, EV, FCV | Monthly from January 2022 to November 2026; annual from 2021 | Month × maker × fuel | Excel | JA | A |

## Hydrogen sources (H2-Power) and sources for later versions

| Source | Content | Checked | Format | Language | Ease |
|---|---|---|---|---|---|
| [JADA, other tables](https://www.jada.or.jp/pages/338/) | By maker, by brand, by model ranking, medium and heavy trucks | Files listed from 2022; content not tested | Excel, PDF | JA | A |
| [Zenkeijikyo](https://www.zenkeijikyo.or.jp/statistics/4kaku) (全軽自協) | Kei car sales by maker and by type. No split by fuel on the pages checked | Monthly from 2008 at least | Excel, web page | JA | A |
| [JAMA database](https://jamaserv.jama.or.jp/newdb/) | Production and exports by vehicle type. The page states that only the total of all makers is shown | Entry page only | Web form | JA, EN | B |
| [Japan customs](https://www.customs.go.jp/toukei/info/tsdl_e.htm) and [e-Stat](https://www.e-stat.go.jp/api/) | Exports by product code and country | Portal opens; HS 8703 codes not tested | CSV, API | EN, JA | B |
| [NeV, sales](https://www.cev-pc.or.jp/tokei/hanbaidaisu.html) and [vehicles in use](https://www.cev-pc.or.jp/tokei/hoyuudaisu.html) | EV, PHEV and FCV in Japan, kei EV included | Fiscal years 2020 to 2025 | Web page | JA | B |
| [NeV, hydrogen stations](https://www.cev-pc.or.jp/suiso_station/) | Stations in operation: 139 on 11 November 2026 | Current figure only | Web page | JA | B |
| [Toyota press release, 2011](https://global.toyota/en/detail/176665) | Hybrid sales in Japan and abroad, 1997 to 2010 | Year | Web page | EN | A |
| [Hino Profia Z FCV](https://www.hino.co.jp/corp/news/2025/20250917-003984.html) | Heavy hydrogen truck: 6 tanks, 50 kg | - | Web page | JA | A |
| [Tokyo, hydrogen vehicles](https://tokyo-resilience.metro.tokyo.lg.jp/en/news/2244/) | Targets: 5,000 in 2030, 10,000 in 2035 | Year | Web page | EN, JA | B |
| [Driving Hydrogen](https://drivinghydrogen.com/2025/05/30/japan-to-introduce-%C2%A5700-kg-hydrogen-fuel-subsidy-to-kickstart-commercial-uptake/) | About 160 commercial vehicles in 2025, over 17,000 needed in 2030. Press, from Nikkei Asia | - | Web page | EN | C |
| [Ministry of the Environment](https://www.env.go.jp/seisaku/list/ondanka_saisei/lowcarbon-h2-sc/PDF/hydrogen_policies_of_each_country.pdf) | Summary of the 2030 hydrogen targets. To be confirmed in the original METI strategy | Extract read | PDF | JA | B |
| [Mazda](https://www.mazda.com/en/investors/financial/production-sales/) | Production and sales | January 2025 to October 2026 | Excel | EN | A |
| Suzuki, Subaru, Mitsubishi Motors, Isuzu | Production and sales | Websites open; files not tested | | | |
| [OPmobility](https://www.opmobility.com/wp-content/uploads/2026/02/opmobility-2025-annual-results-en-20260225.pdf) | Revenue by segment and by region. C-Power and H2-Power are reported together as "Powertrain": EUR 2,612 million in 2025. No figure for Japan found | 2025 | PDF | EN, FR | B |
| Forvia | Revenue by region and business | Website refuses automated access | PDF | EN, FR | C |
| [European Central Bank](https://data-api.ecb.europa.eu/service/data/EXR/M.JPY+USD.EUR.SP00.A?format=csvdata) | EUR/JPY and EUR/USD; USD/JPY is calculated | Monthly, to November 2026 | CSV | EN | A |
| METI, industrial production index | Japanese industrial production | Website refuses automated access | Excel | EN, JA | C |
| Plants and model launches | To be built by hand from company websites | Not started | | EN, JA | C |

## Data traps found

1. **Toyota group changes in April 2026.** Hino figures stop in March 2026 and the group total then covers Toyota and Daihatsu only. Use the Toyota row (Lexus included), never the group total.
2. **Powertrain data leaves out kei cars.** They are more than a third of new vehicle sales in Japan.
3. **Japanese cars built abroad are counted as imports** in the JADA table by fuel, not under their maker.
4. **Registrations are not production.** JADA gives the mix of cars registered in Japan. A fuel tank is bought where the car is built, so applying this mix to production is an assumption.
5. **Nissan's year-to-date for China starts in January,** not April. Checked: January to May 2026 adds up to the 199,867 published as April to August. Use single months only.
6. **Figures are revised without notice.** Nissan "Others" sales for August 2026 moved from 32,274 to 32,273 between two releases. Every download must be kept with its date.
7. **Nissan publishes no powertrain split** in these files. Only JADA covers it, for Japan.
8. **Definitions differ.** In October 2026 Toyota reports a few more hybrids sold in Japan than JADA, while plug-in and hydrogen cars are identical. The gap probably comes from vehicles outside the JADA scope; to be confirmed.
9. **Nissan changes its scope in China in October 2022:** DFAC, which makes commercial vehicles, leaves the figures.
10. **Toyota file links change** and the older file uses the old .xls format. The regional classification of sales also changed in January 2022.

## Terms of use

| Source | What the site says | Consequence |
|---|---|---|
| [JADA](https://www.jada.or.jp/pages/103/) | No quotation, reproduction, adaptation or distribution without permission, except private use and what copyright law allows | Files and tables stay on the computer, out of this public repository, unless JADA agrees |
| [Toyota](https://global.toyota/en/terms-of-use/) | No duplication or modification that infringes its rights | Original files are not republished |
| [Nissan](https://www.nissan-global.com/EN/ABOUT/) | Content belongs to Nissan; links should point to the home page | Original files are not republished |
| Honda, Zenkeijikyo | Terms for these statistics not found yet | Same caution |

This is a careful reading, not legal advice.

## Scope of version 1

Status: **validated on 13 December 2026.** See the [data dictionary](data_dictionary.md).

| Choice | Decision |
|---|---|
| Carmakers | Toyota (Lexus included, without Daihatsu and Hino), Honda, Nissan |
| Indicators | Production by region, sales in Japan, exports from Japan |
| Regions | Japan, North America, Europe, China, rest of the world |
| Period | January 2019 to the latest month (94 months up to October 2026) |
| Powertrains | Japan only, from JADA, January 2022 to the latest month (59 months up to November 2026), kei cars excluded |
| Forecast | 12 months for volumes; 24 months shown as a scenario |

Left for later: worldwide sales by country (Honda's monthly history starts in 2025), worldwide powertrain mix, kei cars by fuel, hydrogen, customs data and the other carmakers.
