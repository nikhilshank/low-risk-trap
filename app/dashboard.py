"""The low-risk trap, as one page:  streamlit run app/dashboard.py

Everything shown comes from results/. The app only reads files; it never runs an optimizer.
"""
import importlib

import altair as alt
import pandas as pd
import streamlit as st

import dashboard_data as data

# Streamlit rereads this file on every visit, but keeps imported modules in memory. If a new version is
# deployed while nobody has the page open, it would run this file against the old module and crash.
importlib.reload(data)

GITHUB_URL = "https://github.com/nikhilshank/low-risk-trap"
LINKEDIN_URL = "https://www.linkedin.com/in/nikhil--shankar"

ORANGE, BLUE, GREY, INK, MUTED = "#f47230", "#257de0", "#8a8a8a", "#191919", "#666666"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
RISKS = {"The fix": "log", "Textbook": "net"}
TARGETS = {"None": "none", "Low": "low", "Medium": "medium", "High": "high"}

st.set_page_config(page_title="The low-risk trap", page_icon="📉", layout="centered")
# Phones: metric tiles would stack one per row and fill the screen, so keep them side by side and smaller.
st.html("""<style>
.block-container {max-width: 780px; padding-top: 3rem;}
.tiles {display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.25rem; margin: .5rem 0 1rem;}
.tiles .label, .tiles .note {color: #666; font-size: .85rem; line-height: 1.3;}
.tiles .value {font-size: 1.9rem; font-weight: 600; line-height: 1.35;}
.scroll {overflow-x: auto;}
.scroll table {width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums;}
.scroll th, .scroll td {padding: .5rem .4rem; border-bottom: 1px solid #e7e7e7; text-align: right;}
.scroll th {color: #666; font-weight: 500; font-size: .85rem;}
.scroll th:first-child, .scroll td:first-child {text-align: left;}
.footer {border-top: 1px solid #e7e7e7; margin-top: 2rem; padding-top: 1rem; color: #666; font-size: .9rem;}
.footer a {color: #1a66bd;}
@media (max-width: 640px) {
  .block-container {padding: 2.5rem 1rem 2rem;}
  h1 {font-size: 2rem !important;} h2 {font-size: 1.45rem !important;}
  .tiles {gap: .75rem;} .tiles .value {font-size: 1.35rem;} .tiles .label, .tiles .note {font-size: .75rem;}
  .scroll td {font-size: .9rem;}
}
</style>""")

load_trap = st.cache_data(data.load_trap)
load_values = st.cache_data(data.load_values, max_entries=12)
load_holdings = st.cache_data(data.load_holdings)
load_summary = st.cache_data(data.load_summary)
load_alpha = st.cache_data(data.load_alpha)


def tiles(items):
    """A row of (label, value, note) headline numbers."""
    st.html('<div class="tiles">' + "".join(
        f'<div><div class="label">{a}</div><div class="value">{b}</div><div class="note">{c}</div></div>'
        for a, b, c in items) + "</div>")


def show(chart, height):
    st.altair_chart(chart.properties(height=height).configure_view(strokeWidth=0).configure_axis(
        gridColor="#ececec", domainColor="#d0d0d0", tickColor="#d0d0d0", labelColor=MUTED, titleColor=MUTED,
        titleFontWeight="normal", labelFontSize=12, titleFontSize=12).configure_legend(
        orient="top", title=None, labelFontSize=12, labelColor=INK, labelLimit=260), width="stretch")


def colors(names, values):
    return alt.Scale(domain=names, range=values)


def trap_section():
    st.header("1. The trap")
    d = load_trap()
    stx = d.set_index("ticker").loc["STX"]
    held = {r: data.weight_on(r, "STX", "2008-12-31") for r in ("net", "log")}
    st.markdown(
        "Many textbook models call a stock risky if its yearly return is hard to predict. "
        "At the end of 2008, that measure looked at Seagate, a disk-drive maker that had just collapsed, "
        "and called it one of the safest stocks around.")
    tiles([("Seagate in 2008", f"{stx.past_year:.0%}".replace("-", "−"), "change in price"),
           ("Textbook safety rank", f"#{stx.textbook_rank}", f"of {len(d)}, 1 = safest"),
           ("Rank with the fix", f"#{stx.fix_rank}", f"of {len(d)}, 1 = safest")])

    base = alt.Chart(d).encode(
        x=alt.X("log_vol", title="How much the stock really moves →", axis=alt.Axis(format="%", tickCount=5)),
        y=alt.Y("net_sd", title="Textbook risk →", axis=alt.Axis(format="%", tickCount=5)))
    names = ["Fell more than 50% in 2008", "Other stocks"]
    dots = base.mark_circle(size=60, opacity=.8, stroke="white", strokeWidth=.7).encode(
        color=alt.Color("group", scale=colors(names, [ORANGE, BLUE]), legend=alt.Legend(columns=1)),
        tooltip=[alt.Tooltip("ticker", title="Stock"), alt.Tooltip("past_year", title="Past year", format=".0%"),
                 alt.Tooltip("textbook_rank", title="Textbook safety rank"),
                 alt.Tooltip("fix_rank", title="Safety rank with the fix")])
    label = base.transform_filter(alt.datum.ticker == "STX").mark_text(
        align="left", dx=9, dy=12, fontWeight="bold", color=INK, fontSize=13).encode(text=alt.value("Seagate"))
    ring = base.transform_filter(alt.datum.ticker == "STX").mark_point(size=130, color=INK, strokeWidth=1.8)
    crashed, quarter = d[d.past_year < data.CRASH], len(d) / 4
    low, low_fixed = (crashed.textbook_rank <= quarter).sum(), (crashed.fix_rank <= quarter).sum()
    st.markdown(f"**{low} of the {len(crashed)} crashed stocks rank among the safest quarter. "
                f"With the fix, {low_fixed} does.**")
    show(dots + ring + label, 380)
    st.caption(f"Each dot is one of {len(d)} US stocks on December 31, 2008. Lower means the textbook measure "
               "thinks it is safer. Tap or hover over a dot for its name.")
    st.markdown(
        f"So a portfolio of up to 20 stocks, built only to minimize textbook risk, put **{held['net']:.0%}** of its "
        f"money in Seagate. The same portfolio built with the fix put in **{held['log']:.0%}**.")
    short = data.short_history()
    st.markdown(
        f"Those portfolios learn from two years of prices. With only one year, the textbook version "
        f"put **{short['net']:.0%}** of its money in stocks that had just fallen more than 50%. "
        f"The fix never held more than **{short['log']:.1%}** in such stocks, in any year.")
    with st.expander("Why does this happen?"):
        st.markdown(
            "The textbook measure counts risk in dollars gained or lost per dollar invested, around what the model "
            "*expects* the stock to grow to. After a crash, the model expects the stock to keep shrinking. "
            "A small expected value leaves little room for swings, so the risk number shrinks too.\n\n"
            "The fix measures percentage-style moves (log returns) instead. Those do not shrink when the "
            "expected value does.")
        st.latex(r"\mathrm{Var}(G) = \mathbb{E}[G]^2\,(e^{\sigma^2} - 1)")
        st.caption("G is the stock's growth over the year. After a crash, the first term is tiny.")


def explorer_section():
    st.header("2. Try it yourself")
    st.markdown("Build a low-risk portfolio and compare it with the simplest alternative: "
                "the same amount in every stock (**equal weight**). It picks new stocks once a year.")
    left, right = st.columns(2)
    risk_label = left.segmented_control("Risk measure", list(RISKS), default="The fix", required=True)
    k = right.segmented_control("Most stocks it can hold", [5, 10, 20], default=20, required=True)
    left, right = st.columns(2)   # a second row, so phones stack the controls in reading order
    target_label = left.selectbox(
        "Return target", list(TARGETS),
        help="None: only minimize risk. Low: expect at least as much return as the lowest-risk mix of all stocks. "
             "Medium and High ask for more, by 0.5 and 1 times that mix's risk.")
    month = MONTHS.index(right.selectbox("Start month", MONTHS, index=11,
                                         help="The month it starts, and picks new stocks every year.")) + 1
    risk, target = RISKS[risk_label], TARGETS[target_label]
    color, label = (BLUE if risk == "log" else ORANGE), f"Your pick ({risk_label.lower()})"

    summary = load_summary()
    mine = data.pick(summary, month, risk, k, target).iloc[0]
    equal = data.pick(summary, month, "equal", 0, "none").iloc[0]
    start, end = pd.Timestamp(mine.start), pd.Timestamp(mine.end)
    tiles([("$1 became", f"${mine.final_value:.2f}", f"equal weight ${equal.final_value:.2f}"),
           ("Typical yearly swing", f"{mine.realized_vol:.1%}", f"equal weight {equal.realized_vol:.1%}"),
           ("Worst fall", f"−{-mine.max_drawdown:.0%}", f"equal weight −{-equal.max_drawdown:.0%}")])
    total, calmer, richer = data.scoreboard(summary)
    st.markdown(f"**Calmer, not richer.** Of all {total} settings here, {calmer} had smaller swings than equal weight "
                f"and {richer or 'none'} ended with more money. Picking the best-looking setting afterwards is "
                "hindsight, not evidence.")

    growth, drawdown = data.growth_and_drawdown(load_values(month), data.series_name(risk, k, target), label)
    scale = colors([label, "Equal weight"], [color, GREY])
    st.markdown("**Growth of $1**")
    show(line_chart(growth, "value", "$.2f", scale, alt.Scale(type="log", nice=False),
                    alt.Axis(values=[.5, 1, 2, 5, 10, 20], format="$.2~f")), 300)
    st.caption(f"{start:%B %d, %Y} to {end:%B %d, %Y}, before trading costs. Each step up the axis is a "
               "multiplication, so equal heights mean equal percentage gains."
               + (" The start-month chart on GitHub begins these months in 2008, so its numbers differ."
                  if start.year == 2007 and month != 12 else ""))
    st.markdown("**How far below its previous peak**")
    show(line_chart(drawdown, "drawdown", ".0%", scale, alt.Scale(), alt.Axis(format="%", tickCount=5)), 220)
    st.caption("Zero means a new high. Drawn weekly; the worst fall above uses daily prices.")

    st.markdown("**Three bad years**")
    crisis_table(mine, equal)
    st.caption("Return is for the calendar year. Worst fall is the largest drop from a peak within that year."
               + (f" *2008 starts on {start:%B %d}, because there is not enough earlier price history."
                  if start.year == 2008 else ""))
    holdings_view(month, risk, k, target)


def line_chart(table, column, fmt, scale, y_scale, axis):
    """Two lines, plus a vertical guide that shows both values at the date under the pointer."""
    near = alt.selection_point(nearest=True, on="pointermove", fields=["date"], empty=False)
    base = alt.Chart(table).encode(x=alt.X("date:T", title=None, axis=alt.Axis(format="%Y", tickCount=6, grid=False)))
    lines = base.mark_line(strokeWidth=2).encode(
        y=alt.Y(column, title=None, scale=y_scale, axis=axis),
        color=alt.Color("portfolio", scale=scale))
    names = scale.domain
    guide = base.transform_pivot("portfolio", value=column, groupby=["date"]).mark_rule(color="#b0b0b0").encode(
        opacity=alt.condition(near, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Week ending", format="%b %d, %Y")]
        + [alt.Tooltip(f"{n}:Q", format=fmt) for n in names]).add_params(near)
    return lines + guide


def crisis_table(mine, equal):
    def pct(x):
        return f"{x:+.0%}".replace("-", "−")
    rows = "".join(
        f"<tr><td>{y}{'*' if y == 2008 and str(mine.start) > '2008' else ''}</td>"
        f"<td><b>{pct(mine[f'return_{y}'])}</b></td><td>{pct(equal[f'return_{y}'])}</td>"
        f"<td><b>{pct(mine[f'worst_fall_{y}'])}</b></td><td>{pct(equal[f'worst_fall_{y}'])}</td></tr>"
        for y in (2008, 2020, 2022))
    st.html('<div class="scroll"><table><tr><th></th><th colspan="2">Return</th><th colspan="2">Worst fall</th></tr>'
            "<tr><th>Year</th><th>Your pick</th><th>Equal wt.</th><th>Your pick</th><th>Equal wt.</th></tr>"
            f"{rows}</table></div>")


def holdings_view(month, risk, k, target):
    st.markdown("**What it held**")
    held = data.pick(load_holdings(), month, risk, k, target)
    dates = sorted(held.date.unique())
    default = next(i for i, d in enumerate(dates) if d >= "2008-06")
    date = st.selectbox("Stocks picked on", dates, index=default,
                        format_func=lambda d: f"{pd.Timestamp(d):%B %d, %Y}")
    h = held[held.date == date].copy()
    names = ["Had just fallen more than 50%", "Other stocks"]
    h["group"] = h.crashed.map({True: names[0], False: names[1]})
    h = h.sort_values("weight", ascending=False)
    h["share"] = [f"{w:.1%}" if w >= .001 else "<0.1%" for w in h.weight]
    base = alt.Chart(h).encode(y=alt.Y("ticker", sort=list(h.ticker), title=None, axis=alt.Axis(ticks=False, domain=False)))
    bars = base.mark_bar(size=13, cornerRadiusEnd=4).encode(
        x=alt.X("weight", axis=None, scale=alt.Scale(domain=[0, h.weight.max() * 1.15])),
        color=alt.Color("group", scale=colors(names, [ORANGE, BLUE])),
        tooltip=[alt.Tooltip("ticker", title="Stock"), alt.Tooltip("weight", title="Share", format=".1%"),
                 alt.Tooltip("group", title="Past 12 months")])
    text = base.mark_text(align="left", dx=5, color=INK, fontSize=12).encode(
        x="weight", text="share")
    show(bars + text, 24 * len(h) + 20)
    st.caption(f"{len(h)} stocks. {h.weight[h.crashed].sum():.0%} of the money was in stocks that had fallen more "
               "than 50% over the previous 12 months.")


def factor_section():
    st.header("3. Skill, or a known style?")
    a = load_alpha()
    trap, fix, equal, gap = (a.loc[n] for n in ["Net-return risk", "Log-return risk", "Equal weight", "Net minus log"])
    st.markdown(
        "Some kinds of stocks, such as profitable companies or recent winners, have moved together "
        "for decades. If a strategy's returns just come from holding those kinds, that is a style, not skill. "
        "So I removed the part explained by the overall market and five known styles, "
        "and looked at what was left.")
    st.markdown("**Extra return per year that known styles do not explain**")
    names = ["Textbook (trap)", "The fix", "Equal weight"]
    d = pd.DataFrame([trap, fix, equal]).assign(name=names)
    base = alt.Chart(d).encode(y=alt.Y("name", sort=names, title=None, axis=alt.Axis(ticks=False, domain=False)),
                               color=alt.Color("name", scale=colors(names, [ORANGE, BLUE, GREY]), legend=None),
                               tooltip=[alt.Tooltip("name", title="Portfolio"),
                                        alt.Tooltip("alpha", title="Best estimate", format=".1%"),
                                        alt.Tooltip("alpha_low", title="Range from", format=".1%"),
                                        alt.Tooltip("alpha_high", title="Range to", format=".1%")])
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=INK, strokeWidth=1).encode(x="x")
    ranges = base.mark_rule(strokeWidth=3).encode(
        x=alt.X("alpha_low", title=None, scale=alt.Scale(domain=[-.03, .09]), axis=alt.Axis(format="%", tickCount=5)), x2="alpha_high")
    dots = base.mark_circle(size=130, opacity=1).encode(x="alpha")
    text = base.mark_text(dy=-15, fontSize=12).encode(x="alpha", text=alt.Text("alpha", format=".1%"),
                                                      color=alt.value(INK))
    show(zero + ranges + dots + text, 200)
    st.caption("Dot: best estimate. Line: 95% range. If the line crosses zero, the extra return could be nothing. "
               "Default 20-stock, no-target, December versions, 2008 to 2025.")
    st.markdown(
        f"- **The fix shows no skill I can detect.** Its extra return is {fix.alpha:.1%} a year, but the range runs "
        f"from {fix.alpha_low:.1%} to {fix.alpha_high:.1%}. It acts like a portfolio with about "
        f"{fix['beta_Mkt-RF']:.1f} of the market's ups and downs, leaning toward profitable companies.\n"
        f"- **Equal weight shows {equal.alpha:.1%}, and that is a warning.** It picks nothing, so it cannot have "
        "skill. The likely cause is the data: these are companies that survived to be in today's S&P 500. "
        "It probably flatters every number on this page.\n"
        f"- **The trap was partly a bet on recent losers.** Compared with the fix, it leaned toward stocks that had "
        f"been falling (a momentum score of {gap.beta_Mom:.2f}, where zero is neutral). "
        "That backs up the story in part 1.")


def limits_section():
    cost = data.yearly_cost(25)
    st.header("What this cannot tell you")
    st.markdown(
        "- **Failed companies are missing.** The stocks are today's S&P 500 members, which flatters every strategy, "
        "and rebounds from crashes most of all.\n"
        "- **There was only one 2008.** The trap matters most right after a crash that big, and this history "
        "has one.\n"
        "- **Costs and taxes are left out.** Real results would be lower. I tested costs separately: if "
        f"trading costs 0.25% of every dollar traded, the 20-stock fix loses about {cost.fix:.1%} a year and equal "
        f"weight {cost.equal_weight:.1%}. Taxes are not tested.\n"
        "- **This is a research project, not investment advice.**")


def footer():
    st.html(f'<div class="footer">Built by Nikhil Shankar &nbsp;·&nbsp; '
            f'<a href="{GITHUB_URL}" target="_blank" rel="noopener">Code on GitHub</a> &nbsp;·&nbsp; '
            f'<a href="{LINKEDIN_URL}" target="_blank" rel="noopener">LinkedIn</a></div>')


st.title("The low-risk trap")
st.markdown("Ask a computer for the safest stock portfolio, and it may hand you stocks that just crashed. "
            "Here is why, how to fix it, and what the fix is really worth.")
trap_section()
explorer_section()
factor_section()
limits_section()
footer()
