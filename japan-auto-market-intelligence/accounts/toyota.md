# Toyota: account sheet

*Data to October 2026. Page written by [src/accounts.py](../src/accounts.py): do not edit it by hand.*

## In short

|  | Last 12 months | Change in one year |
| --- | ---: | ---: |
| Production, worldwide | 9,723,609 | -2.8% |
| Sales in Japan | 1,555,669 | +3.9% |
| Exports from Japan | 2,061,202 | +0.7% |

![Toyota: monthly production and forecast](toyota.png)

## Where are the cars built?

| Region of production | Last 12 months | Change in one year | Next 12 months (central) | Expected change |
| --- | ---: | ---: | ---: | ---: |
| Japan | 3,326,968 | +0.5% | 3,374,994 | +1.4% |
| North America | 2,157,437 | -2.9% | 2,270,184 | +5.2% |
| Europe | 784,622 | -2.2% | 771,390 | -1.7% |
| China | 1,395,606 | -13.3% | 1,395,160 | 0.0% |
| Rest of the world | 2,058,976 | -0.1% | 2,076,694 | +0.9% |

Total for the next 12 months: **9,888,422 vehicles**, from 8,397,940 (low scenario) to 11,378,908
(high scenario).

## What does it mean for fuel systems?

| Part | Last 12 months (estimate) | Next 12 months (central) | Change |
| --- | ---: | ---: | ---: |
| Fuel tank | 9,019,937 | 9,078,473 | +0.6% |
| Pressurised fuel tank | 254,003 | 280,324 | +10.4% |

**Hydrogen.** Toyota hydrogen cars sold in Japan in 2030: 135 (low), 433 (central), 1,440 (high). The volumes to watch are those of trucks. See the [H2-Power notebook](../notebooks/05_h2power_hydrogen.ipynb).

## Points to discuss

1. **China: production fell by 13.3%** over 12 months (-213,293 vehicles).
   *Ask:* Which models and plants are concerned? Are the volumes in the contracts still right?
2. **Cars without a fuel tank, Japan: 2.2% of sales** (April to October 2026), against 0.2% one year before.
   *Ask:* Which models come next, and which ones keep a petrol engine?
3. **Cars without a fuel tank, outside Japan: 5.0% of sales** (April to October 2026), against 2.2% one year before.
   *Ask:* Which models come next, and which ones keep a petrol engine?

## Before you quote a figure

- **Forecasts:** in our test, the total of 12 months was wrong by 7.3% on average. An expected change smaller than that is not a signal.
- Toyota gives one share of electric cars for all the markets outside Japan. Daihatsu and Hino are not included.
- Tanks are the demand of the carmaker, for all suppliers. The last 12 months are estimated with the share of electric cars of today. SCR systems are not estimated here.

---
Sources: monthly files of Toyota. A region gets a point when its production changes by 5% or more and it makes at
least 3% of the total, or when the expected change is larger than the usual error of the forecast; a market when its share of electric or plug-in cars moves by 1 point or more;
exports when their share moves by 2 points or more. The questions are suggestions, written in advance for each rule.
