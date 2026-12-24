// The write-up. Built by scripts/build_writeup.py, which reads every number from results/.
// Do not type a number into the text: add it to the script and print it here as #n.name.
#let n = json(bytes(sys.inputs.values))
#let orange = rgb(n.orange)
#let blue = rgb(n.blue)
#let muted = rgb(n.muted)
#let repo = "https://github.com/nikhilshank/low-risk-trap"

#set document(title: "The Low-Risk Trap", author: "Nikhil Shankar")
#set page(paper: "us-letter", margin: (x: 0.8in, top: 0.55in, bottom: 0.6in), numbering: "1", footer-descent: 0.2in)
#set text(font: "Libertinus Serif", size: 9.8pt, fill: rgb(n.ink), lang: "en")
#set par(justify: true, leading: 0.56em, spacing: 0.75em)
#set heading(numbering: "1")
#show heading: it => block(above: 1em, below: 0.55em, text(size: 11.5pt, it))
#show link: it => text(fill: blue.darken(25%), it)
#show figure.caption: it => block(width: 100%, align(left, text(size: 8.8pt)[*#it.supplement #it.counter.display()*. #it.body]))
#show table: set par(justify: false)
#set table(stroke: none, inset: (x: 5pt, y: 3.4pt))
#let rule = table.hline(stroke: 0.7pt)
#let thin = table.hline(stroke: 0.4pt + muted)

#align(center)[
  #text(size: 17pt, weight: "bold")[The Low-Risk Trap: Why Minimum-Variance \ Portfolios Buy Crashed Stocks]
  #v(1pt)
]

#align(center)[
  Nikhil Shankar · Northwestern University (Industrial Engineering & Management Sciences) · #n.date \
  #link(repo)[Code on GitHub] #h(0.6em) | #h(0.6em)
  #link("https://low-risk-trap.streamlit.app")[Live dashboard] #h(0.6em) | #h(0.6em)
  #link("https://www.linkedin.com/in/nikhil--shankar")[LinkedIn]
]

#let key(number, body) = [
  #text(size: 17pt, weight: "bold", number) \
  #text(size: 9pt, body)
]
#block(width: 100%, stroke: 0.8pt + blue, fill: blue.lighten(94%), radius: 3pt, inset: 9pt, above: 1.1em)[
  #set par(justify: false, leading: 0.5em)
  *Ask an optimizer for the safest stock portfolio and it may buy stocks that just crashed. A textbook risk formula is
  why. Measuring risk in log returns fixes it and lowers volatility. It does not beat equal weighting.*
  #v(2pt)
  #grid(columns: (1fr, 1fr, 1.25fr, 1fr), column-gutter: 13pt,
    key(n.stx_net_rank + "th safest")[of #n.stocks stocks: the textbook rank of Seagate just after it fell #n.stx_fall.
      By how much its price moves, it ranks #n.stx_log_rank;th.],
    key(n.stx_trap)[of the minimum-variance portfolio went into Seagate that day. The fixed version bought none.],
    key(n.trap_vol + " → " + n.fix_vol)[yearly volatility before and after the fix, #n.first to #n.last. The fix was
      calmer in #n.months_wins of #n.months_total possible start months.],
    key(n.grid_clear + " of " + n.grid)[optimized portfolios had a Sharpe ratio (return per unit of risk)
      distinguishable from equal weight's.],
  )
]

= The trap: after a crash, a falling stock looks safe

#grid(columns: (1fr, 3.35in), column-gutter: 14pt)[
  A minimum-variance portfolio is the mix of stocks with the lowest estimated variance. I build one every December
  from two years of daily prices, holding at most #n.most_held of #n.stocks large US stocks. At the end of #n.crash_year it put
  #n.stx_trap of its money in Seagate, a disk-drive maker that had just lost #n.stx_fall of its value.

  Textbook models measure risk as the variance of the yearly net return. Let $G$ be what \$1 grows to in a year, and
  $sigma$ the volatility of its log returns, the size of its percentage moves. If $G$ is lognormal,
  $ "Var"(G) = bb(E)[G]^2 (e^(sigma^2) - 1). $

  The second factor grows with how much the stock moves. The first, expected growth squared, is the problem. The model
  extends Seagate's slide and expects \$1 to become #n.stx_growth. Swings around a small number are small in dollars,
  so the variance shrinks.

  Seagate's $sigma$ was #n.stx_log, against #n.jnj_log for Johnson & Johnson. Its textbook risk was #n.stx_net against
  #n.jnj_net (@scatter). The formula is correct, but the forecast fed into it is
  rough: from two years of prices, its standard error is #n.stx_error points of yearly log return.
][
  #figure(image(bytes(sys.inputs.figure), format: "svg", width: 100%),
    caption: [Each mark is a stock at the end of #n.crash_year. Seagate moves far more than Johnson & Johnson, yet the textbook
      measure (vertical) rates them about the same.])<scatter>
]

= The fix: measure risk in log returns

The fix minimizes the covariance of log returns instead. These measure percentage moves, so a low growth forecast cannot
make a stock look safe. Nothing else changes. At its #n.years December rebalances, the fix never held a stock that had just
fallen more than #n.crash. The trap once had #n.trap_crashed in them, about as much as equal weight (#n.equal_crashed), which ignores risk.

= Main results: the fix is the calmest portfolio and ends with the least money

Three baselines hold all #n.stocks stocks. *Equal weight* puts the same amount in each. *Risk parity* has each stock add the
same risk. *Hierarchical risk parity* (HRP) groups stocks that move together and favors the calmer groups.

#figure(kind: table, caption: figure.caption(position: top)[Results from #n.years yearly rebalances, #n.first to #n.last,
  after trading costs of #n.cost basis points (#n.cost_example).],
  table(columns: (2fr, 1fr, 1.1fr, 1fr, 1.2fr, 1fr), align: (left, right, right, right, right, right),
    rule, table.header[][*Volatility*][*Sharpe ratio*][*Worst year*][*Max drawdown*][*\$1 became*],
    thin, ..n.table.flatten(), rule))<results>

#text(size: 8.8pt)[Volatility: annualized from monthly returns. Sharpe ratio: mean yearly return over its standard
deviation, with a zero risk-free rate. Max drawdown: largest fall from a peak.]

The trap ended richer than the fix because of one year. In #n.rebound crashed stocks rebounded, and it gained #n.trap_2009 against
#n.fix_2009. Without #n.rebound it ends behind, #n.trap_no2009 to #n.fix_no2009 before costs. That
explains the gap, but it is hindsight, not a point for the fix.

#pagebreak()
#set par(spacing: 0.95em)

= Robustness: the claim holds in most tests and fails with a five-year lookback

#let row(test, id, note) = (test, [#n.at(id + "_gap") (#n.at(id + "_int"))], [#n.at(id + "_wins") of #n.months_total], note,
  strong(n.at(id + "_held")))
#figure(kind: table, caption: figure.caption(position: top)[The claim: the fix is less volatile than the trap (or than
  the baseline named). Gaps are in percentage points for the December start, with #n.level intervals. *Yes* means calmer in
  every start month and an interval above zero; *Partly* means one of the two; *No* means
  neither. The lookback is how many years of prices each decision uses.],
  text(size: 9pt, table(columns: (1.55fr, 1.15fr, 0.75fr, 2.8fr, 0.55fr), align: left, inset: (x: 4pt, y: 3.3pt),
    rule, table.header[*Test*][*Gap (interval)*][*Calmer in*][*What happened*][*Held?*], thin,
    ..row([#n.months_total start months], "months", [Gaps run from #n.gap_low to #n.gap_high points. The months overlap.]),
    ..row([#n.look1_years;-year lookback], "look1", [The trap once put #n.short_crashed in crashed stocks.]),
    ..row([#n.look2_years;-year lookback], "look2", [The default setting, so the same run as above.]),
    ..row([#n.look3_years;-year lookback], "look3", [Older prices dilute the crash, and the gap shrinks.]),
    ..row([#n.look5_years;-year lookback], "look5", [Prices begin in #n.data_start, so this test starts after the crash.]),
    ..row([Without #n.rebound], "no2009", [Most of the December gap was the rebound year.]),
    ..row([Costs of #n.costs basis points], "cost10", [Same gap each time. At #n.cost_high, the fix loses #n.fix_lost a year.]),
    ..row([Quarterly rebalancing], "quarterly", [The trap gets jumpier. The fix gets no calmer.]),
    ..row([Turnover limit, yearly], "limit", [At most #n.limit_size traded a year slows the trap down.]),
    ..row([Turnover limit, quarterly], "limitq", [Same limit. The gap could be zero.]),
    ..row([Baseline: HRP], "hrp", [HRP ended with more money and traded less.]),
    ..row([Baseline: risk parity], "parity", [So did risk parity.]),
    [Fama-French + momentum], table.cell(colspan: 2)[Momentum #n.mom (#n.mom_int)],
    [The trap leans to recent losers, as section 1 predicts.], strong(n.mom_held),
    rule)))<tests>

= What this shows: lower risk, no evidence of skill

*The fix has no alpha I can detect.* Alpha is the yearly return that known investment styles do not explain. I regressed
#n.factor_months monthly returns on the five Fama-French factors (market, size, value, profitability, investment) plus
momentum. The fix's alpha is #n.fix_alpha, with a #n.level interval of #n.fix_alpha_int. It acts like a portfolio with
#n.fix_beta of the market's exposure. The trap differs mainly in its lean toward recent losers. That lean remains without
#n.rebound (momentum exposure #n.mom_no2009, standard error #n.mom_no2009_se).

*No Sharpe ratio here can be told apart from equal weight's.* I ran #n.sharpe_tests comparisons across settings,
baselines and trading rules (some overlap), and #n.sharpe_clear had an interval that excludes zero. For the fix, the
difference in monthly data is #n.fix_sharpe_gap (#n.fix_sharpe_int). An interval that wide cannot rule out a real difference in either direction.

*The advantage is concentrated around #n.crash_year.* From #n.late_start on, the December gap is #n.late2_gap points (#n.late2_int). It
stays clear only with a one-year lookback, at #n.late1_gap points (#n.late1_int). Volatility also
counts gains. Leaving out #n.rebound, a year the trap gained #n.trap_2009, cuts the full-period gap from #n.months_gap to
#n.no2009_gap points. The fix barely reduced the worst loss: the two drawdowns in @results are nearly equal.

*Survivorship bias flatters every return in this paper.* The stocks are today's S&P 500 members, so companies that failed
are missing. Equal weight is the control: it picks nothing, yet shows an alpha of #n.equal_alpha (#n.equal_alpha_int).
That cannot be skill. The missing failures are the likely cause, and they flatter the trap and the fix too.

*Costs are a flat rate per dollar traded.* Real costs rise in a crisis, which is exactly when the trap buys crashed
stocks. Taxes are left out.

= Methods: public data, exact formulas, no lookahead

*Data.* Yahoo Finance adjusted closes for current S&P 500 members with prices since mid-#n.data_start. I dropped two
stocks, Johnson Controls and Expedia. Their adjusted prices miss a spin-off, which shows up as a one-day crash that no
shareholder suffered.

*Risk estimates.* I treat daily log returns as normal, with Ledoit-Wolf shrinkage to steady the covariances. Growth over
a year is then lognormal, and its mean and covariance have exact formulas. Nothing is simulated.

*Solver.* Choosing at most #n.most_held stocks is a mixed-integer problem. My solver swaps one stock at a time, solves the
weights exactly for each set, and restarts from many sets. I compared it with Gurobi, a commercial solver, on the original
#n.gurobi_stocks;-stock course data. In all #n.gurobi_cases cases where Gurobi hit a #n.gurobi_limit;-second limit, it found equal or
lower risk in about #n.gurobi_ours seconds. That data is not public, so this one check cannot be rerun from the
repository. The backtests use fewer restarts, and the search does not prove a portfolio is optimal.

*Intervals.* The #n.level intervals on volatility and Sharpe ratios come from a block bootstrap: I redraw the monthly
returns #n.draws times in #n.block;-month blocks. Those on alpha and momentum use Newey-West standard errors.

*No lookahead.* Each decision receives only prices up to its date. Automated tests scramble every later price and confirm
that the inputs and the portfolios do not change.

#v(1fr)
#line(length: 100%, stroke: 0.4pt + muted)
#text(size: 9pt)[This work grew out of a Northwestern course project with Bill Chen and Marco Hartono. I rebuilt and
extended it independently.]
