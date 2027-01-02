# Can a small account beat the market with public data?

I'm testing trading ideas to find out, and publishing what I find, including
what I got wrong. 13 projects covering 16 ideas so far. None is a clear yes.

A yes would have to beat the MSCI World after costs, at similar risk, with data
anyone can get, at small size, and on data I didn't search on.

**Not investment advice.** All results are backward-looking unless stated
otherwise. Costs are only included where stated.

## Results

| Project | Result |
|---|---|
| [Uniswap liquidity](factsheets/uniswap.md) | Not confirmed: beat holding in only 19 of 89 pools from March 2022 |
| [Closed-end fund discount (ADX)](factsheets/adx.md) | Some timing value until about 2007, no clear advantage since 2012 |
| [Closed-end fund discounts, broad universe](factsheets/cef_broad.md) | Dropped: 5.4% a year after estimated costs, holding all funds made 7.2% |
| Private lender discounts (BDC) | Open: can't be told apart from noise |
| Spin-offs | Dropped: slightly behind the S&P 500, with a larger drawdown |
| DeFi micro-markets | Rejected: no reliable profit in paper trading, almost no capacity |
| Avoiding new Binance listings | Not confirmed after recalculation |
| Post-earnings drift | Dropped: not adjusted for the market or costs |
| Insider buying, micro-caps | Dropped: no usable signal |
| Altcoins after Bitcoin breakouts | Dropped: main idea failed, data problems |
| Pairs trading | Dropped: no robust edge |
| Trend following | Dropped: no robust edge |
| Breakouts | Dropped: no robust edge |
| Funding rate contrarian | Dropped: no robust edge |
| Price-zone reversals | Dropped: no robust edge |
| Country ETF premium (EWJ) | Dropped: effect was mostly a measurement error |

Projects with a link have code and a fact sheet here. More will be added one
at a time.

## How this was made

I don't have a coding background. AI writes the code. I choose the questions,
set the rules and decide when an idea is dead. If you find a mistake, please
open an issue.

## Folders

| Folder | Contents |
|---|---|
| `factsheets/` | One page per project, each result with its source |
| `projects/` | Code and small result tables |

## Usage

1. `py -m pip install -r requirements.txt`
2. Get the raw data. Sources and order of the scripts are listed in the project folder, for example [projects/uniswap](projects/uniswap/README.md).
3. Run each script from its own folder.

Raw data is not included. A new download may give slightly different numbers, because providers revise their data.

## License

[MIT](LICENSE)
