#!/usr/bin/env python3
"""Recompute every worked example in the blog posts and trade landing pages under the PR #47 engine.

Port of priceJob() in js/pricing.js at PR #47 head 86eb071:
  labor       = rc(hours * workers * rate * 100)
  drive_labor = rc(drive_hours * workers * rate * 100)
  materials   = rc(material cost * 100)                 at cost; there is no markup
  direct      = labor + drive_labor + materials         overhead base, fuel excluded
  overhead    = rc(direct * overhead% / 100)
  total_cost  = direct + overhead + fuel
  price       = rc(total_cost * 100 / (100 - margin%))  clamped so margin stays under 95%
  profit      = price - total_cost
  set_aside   = rc(profit * 0.9235 * 0.153)             SE tax only, informational, not in price

Amounts are integer cents. rc() is JavaScript Math.round (half up) applied after
toPrecision(15), the same as the browser, so results match to the cent.

For each example the script prints the computed lines and checks that every
figure it returns appears verbatim in the post's HTML, then checks that no
stale strings from the old engine remain. Exit code 1 on any problem.

Usage: python3 scripts/verify_post_examples.py [--summary]
  --summary  print one count per example instead of every figure
"""

import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG = os.path.join(ROOT, "blog")


def page_path(page):
    """Blog posts live in blog/; trade landing pages live at the site root."""
    path = os.path.join(BLOG, page)
    return path if os.path.exists(path) else os.path.join(ROOT, page)

SE_NET_FACTOR = 0.9235
SE_RATE = 0.153


def js_round(x):
    """JavaScript Math.round: nearest integer, halves toward +infinity."""
    f = math.floor(x)
    return f + 1 if x - f >= 0.5 else f


def rc(x):
    """pricing.js rc(): Math.round(Number(x.toPrecision(15)))."""
    return js_round(float("{:.15g}".format(x)))


def cents(dollars):
    return rc(dollars * 100)


MARGIN_CAP = 95


def price_job(hours, workers, rate, materials, overhead, drive, fuel, margin):
    assert 0 <= margin < MARGIN_CAP
    labor = cents(hours * workers * rate)
    drive_labor = cents(drive * workers * rate)
    mat = cents(materials)
    fuel_c = cents(fuel)
    direct = labor + drive_labor + mat
    oh = rc(direct * overhead / 100)
    total = direct + oh + fuel_c
    price = rc(total * 100 / float("{:.12g}".format(100 - margin)))
    if total > 0 and price >= total * 20:
        price = total * 20 - 1
    profit = price - total
    labor_hours = hours * workers
    return {
        "labor": labor,
        "drive_labor": drive_labor,
        "materials": mat,
        "direct": direct,
        "overhead": oh,
        "fuel": fuel_c,
        "total_cost": total,
        "price": price,
        "profit": profit,
        "margin_pct": (profit / price * 100) if price else 0.0,
        "profit_per_labor_hour": rc(profit / labor_hours) if labor_hours else None,
        "set_aside": rc(profit * SE_NET_FACTOR * SE_RATE),
    }


def usd(c):
    neg = c < 0
    s = "${:,.2f}".format(abs(c) / 100)
    return "-" + s if neg else s


def usd0(c):
    """Whole dollars, for prose that rounds (e.g. '$73 an hour')."""
    return "${:,}".format(js_round(c / 100))


# ---------------------------------------------------------------------------
# Examples. Each entry: post file, example name, inputs, and a function that
# returns {label: display string} for every figure the post prints. Every
# display string must appear verbatim in the HTML.
# ---------------------------------------------------------------------------

EXAMPLES = []


def example(post, name, **inputs):
    def deco(fn):
        EXAMPLES.append((post, name, inputs, fn))
        return fn
    return deco


def std_lines(r):
    return {
        "labor": usd(r["labor"]),
        "drive labor": usd(r["drive_labor"]),
        "materials": usd(r["materials"]),
        "direct": usd(r["direct"]),
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
        "profit": usd(r["profit"]),
    }


# ---- how-to-price-leaf-cleanup.html ---------------------------------------
LEAF = "how-to-price-leaf-cleanup.html"
LEAF_BASE = dict(workers=1, rate=40, overhead=15, margin=20)


@example(LEAF, "Solo, dry", hours=3, materials=30, drive=0.75, fuel=12, **LEAF_BASE)
def _(r):
    return std_lines(r)


@example(LEAF, "Two-person crew, dry", hours=1.75, materials=30, drive=0.75, fuel=12,
         **{**LEAF_BASE, "workers": 2})
def _(r):
    return std_lines(r)


@example(LEAF, "Minimum charge job", hours=0.75, materials=0, drive=0.5, fuel=8, **LEAF_BASE)
def _(r):
    return std_lines(r)


@example(LEAF, "Solo, wet", hours=4.25, materials=55, drive=0.75, fuel=12, **LEAF_BASE)
def _(r):
    return std_lines(r)


@example(LEAF, "Solo, dry, overtime $55", hours=3, materials=30, drive=0.75, fuel=12,
         **{**LEAF_BASE, "rate": 55})
def _(r):
    return std_lines(r)


@example(LEAF, "Fall program visit", hours=1.5, materials=15, drive=0.25, fuel=5, **LEAF_BASE)
def _(r):
    return std_lines(r)


@example(LEAF, "Skipped-visit trip fee", hours=0.25, materials=0, drive=0.25, fuel=5, **LEAF_BASE)
def _(r):
    return {"price": usd(r["price"])}


@example(LEAF, "Catch-up visit", hours=2.75, materials=30, drive=0.25, fuel=5, **LEAF_BASE)
def _(r):
    return {"price": usd(r["price"])}


def leaf_derived():
    solo = price_job(hours=3, materials=30, drive=0.75, fuel=12, **LEAF_BASE)
    crew = price_job(hours=1.75, materials=30, drive=0.75, fuel=12, **{**LEAF_BASE, "workers": 2})
    wet = price_job(hours=4.25, materials=55, drive=0.75, fuel=12, **LEAF_BASE)
    visit = price_job(hours=1.5, materials=15, drive=0.25, fuel=5, **LEAF_BASE)
    program_price = 3 * visit["price"]
    program_profit = 3 * visit["profit"]
    discounted_profit = program_profit - 3000
    discounted_margin = discounted_profit / (program_price - 3000) * 100
    return {
        "crew minus solo price": usd(crew["price"] - solo["price"]),
        "crew minus solo cost": usd(crew["total_cost"] - solo["total_cost"]),
        "overhead on extra crew labor": usd(crew["overhead"] - solo["overhead"]),
        "wet minus dry price": usd(wet["price"] - solo["price"]),
        "wet vs dry price, % more": "{:.0f}%".format((wet["price"] / solo["price"] - 1) * 100),
        "wet cost minus dry price (loss)": usd(wet["total_cost"] - solo["price"]),
        "solo travel (drive labor + fuel)": usd0(solo["drive_labor"] + solo["fuel"]),
        "solo drive + fuel + dump": usd(solo["drive_labor"] + solo["fuel"] + solo["materials"]),
        "solo price per shop hour (3.75)": usd0(solo["price"] / 3.75),
        "program price (3 visits)": usd(program_price),
        "program profit (3 visits)": usd(program_profit),
        "program profit after $30 discount": usd(discounted_profit),
        "program margin after $30 discount": "{:.1f}%".format(discounted_margin),
    }


DERIVED = {LEAF: leaf_derived}

# ---- how-to-price-sprinkler-blowouts.html ---------------------------------
SPRINK = "how-to-price-sprinkler-blowouts.html"
SPRINK_BASE = dict(hours=0.5, workers=1, rate=45, materials=21, overhead=15, drive=0.25, fuel=4, margin=20)


def sprink(**over):
    return {**SPRINK_BASE, **over}


@example(SPRINK, "Baseline, 6 zones, solo", **sprink())
def _(r):
    return std_lines(r)


@example(SPRINK, "14 zones (0.83 hr)", **sprink(hours=0.83))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "Scenario B, 6 stops ($42 compressor)", **sprink(materials=42))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "Scenario C, owned compressor cost", **sprink(materials=5))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "Dense route (0 drive, $0 fuel)", **sprink(drive=0, fuel=0))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "Scattered route (0.6 hr, $8 fuel)", **sprink(drive=0.6, fuel=8))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "2-zone minimum (0.33 hr)", **sprink(hours=0.33))
def _(r):
    return {"labor": usd(r["labor"]), "price": usd(r["price"])}


@example(SPRINK, "Two-person crew", **sprink(workers=2))
def _(r):
    return std_lines(r)


@example(SPRINK, "Late season, priced like a route stop", **sprink(hours=0.75))
def _(r):
    return {"price": usd(r["price"])}


@example(SPRINK, "Late season one-off", **sprink(hours=0.75, rate=67.5, drive=0.75, fuel=12, materials=175))
def _(r):
    return {"total cost": usd(r["total_cost"]), "price": usd(r["price"])}


@example(SPRINK, "Spring start-up", **sprink(hours=0.75, materials=0, fuel=3))
def _(r):
    return {"price": usd(r["price"])}


def sprink_derived():
    base = price_job(**sprink())
    big = price_job(**sprink(hours=0.83))
    b = price_job(**sprink(materials=42))
    dense = price_job(**sprink(drive=0, fuel=0))
    scattered = price_job(**sprink(drive=0.6, fuel=8))
    mini = price_job(**sprink(hours=0.33))
    crew = price_job(**sprink(workers=2))
    spring = price_job(**sprink(hours=0.75, materials=0, fuel=3))
    gap = big["price"] - base["price"]
    return {
        "14-zone minus 6-zone price": usd(gap),
        "per added zone (gap / 8)": usd(js_round(gap / 8)),
        "Scenario B minus A": usd0(b["price"] - base["price"]),
        "scattered minus dense": usd0(scattered["price"] - dense["price"]),
        "6-zone minus 2-zone": usd0(base["price"] - mini["price"]),
        "crew minus solo": usd(crew["price"] - base["price"]),
        "compressor + travel": usd(base["materials"] + base["drive_labor"] + base["fuel"]),
        "fall + spring package": usd(base["price"] + spring["price"]),
    }


DERIVED[SPRINK] = sprink_derived


# ---- how-to-price-a-contractor-job.html -----------------------------------
JOB = "how-to-price-a-contractor-job.html"
JOB_IN = dict(hours=3, workers=1, rate=71.43, materials=650, overhead=20, drive=0.5, fuel=15, margin=20)


@example(JOB, "Water heater replacement", **JOB_IN)
def _(r):
    out = std_lines(r)
    out["set-aside"] = usd(r["set_aside"])
    return out


def job_derived():
    r = price_job(**JOB_IN)
    drive_one_person = cents(1.5 * 71.43)
    return {
        "loaded rate ($100,000 / 1,400)": "${:.2f}".format(100000 / 1400),
        "profit at $1,100 gut-feel price": usd(110000 - r["total_cost"]),
        "profit at $1,200 gut-feel price": usd(120000 - r["total_cost"]),
        "1.5 hr drive at $71.43": usd(drive_one_person),
        "x 200 calls": "${:,}".format(js_round(200 * drive_one_person / 100)),
        "SE tax on $500 profit": usd(js_round(50000 * SE_NET_FACTOR * SE_RATE)),
    }


DERIVED[JOB] = job_derived


# ---- hvac-component-swap-vs-changeout.html --------------------------------
HVAC = "hvac-component-swap-vs-changeout.html"


@example(HVAC, "Path A, component swap", hours=5, workers=1, rate=45, materials=2000,
         overhead=15, drive=0.5, fuel=17.5, margin=25)
def _(r):
    out = std_lines(r)
    out["profit per labor hour"] = usd(r["profit_per_labor_hour"])
    return out


@example(HVAC, "Path B, full changeout", hours=9, workers=2, rate=45, materials=4110,
         overhead=15, drive=1.0, fuel=35, margin=25)
def _(r):
    out = std_lines(r)
    out["profit per labor hour"] = usd(r["profit_per_labor_hour"])
    return out


# ---- after-hours-rate-for-contractors.html --------------------------------
AFTER = "after-hours-rate-for-contractors.html"
AFTER_IN = dict(hours=1.5, workers=1, rate=55.50, materials=32, overhead=18, drive=0.5, fuel=0, margin=40)


@example(AFTER, "Saturday no-cool call, after-hours $55.50", **AFTER_IN)
def _(r):
    return std_lines(r)


@example(AFTER, "Same call priced at daytime $37.00", **{**AFTER_IN, "rate": 37})
def _(r):
    return {"price": usd(r["price"])}


def after_derived():
    ot = price_job(**AFTER_IN)
    day = price_job(**{**AFTER_IN, "rate": 37})
    profit = day["price"] - ot["total_cost"]
    return {
        "safe method $37.00 x 1.5": "${:.2f}".format(37 * 1.5),
        "precise method": "${:.2f}".format((28 + 4.30) * 1.5 + 4.70),
        "weighted rate (6 ST + 2 OT)": "${:.2f}".format(js_round((6 * 37 + 2 * 55.5) / 8 * 100) / 100),
        "daytime price minus real cost": usd(profit),
        "resulting margin": "{:.1f}%".format(profit / day["price"] * 100),
    }


DERIVED[AFTER] = after_derived


# ---- callback-reserve-for-contractors.html --------------------------------
CALLBACK = "callback-reserve-for-contractors.html"
CB_IN = dict(hours=8, workers=1, rate=65, materials=1400, overhead=18, drive=0.5, fuel=27.5, margin=20)
CB_RESERVE = 4150      # 0.20 x 2.5 hr x $65 + 0.20 x $45, in cents
CB_COST = 13000 + 4500  # one return: 2 hr x $65 + $45 drive and fuel
CB_RATE = 0.20


def cb_reserve_pct():
    direct = price_job(**CB_IN)["direct"]
    return round(CB_RESERVE / direct * 100, 2)


@example(CALLBACK, "Install, no callback buffer", **CB_IN)
def _(r):
    out = std_lines(r)
    out["profit after one callback"] = usd(r["profit"] - CB_COST)
    out["margin after one callback"] = "{:.1f}%".format((r["profit"] - CB_COST) / r["price"] * 100)
    return out


@example(CALLBACK, "Install, reserve folded into Overhead % (18% + 2.13%)",
         **{**CB_IN, "overhead": 18 + 2.13})
def _(r):
    return {"overhead": usd(r["overhead"]), "total cost": usd(r["total_cost"]),
            "price": usd(r["price"]), "profit": usd(r["profit"])}


def cb_derived():
    base = price_job(**CB_IN)
    pct = cb_reserve_pct()
    res = price_job(**{**CB_IN, "overhead": 18 + pct})
    real_no_cb = res["price"] - base["total_cost"]
    real_cb = real_no_cb - CB_COST
    return {
        "reserve per job": usd(CB_RESERVE),
        "reserve / (1 - margin)": usd(js_round(CB_RESERVE / 0.8)),
        "reserve % of direct cost": "{:.2f}%".format(pct),
        "price increase": usd(res["price"] - base["price"]),
        "reserve collected in cost": usd(res["total_cost"] - base["total_cost"]),
        "no-callback job, real profit": usd(real_no_cb),
        "no-callback job, real margin": "{:.1f}%".format(real_no_cb / res["price"] * 100),
        "callback job with reserve": usd(real_cb),
        "callback job with reserve, margin": "{:.1f}%".format(real_cb / res["price"] * 100),
        "category avg margin, with reserve": "{:.1f}%".format(
            (real_no_cb - CB_RATE * CB_COST) / res["price"] * 100),
        "category avg margin, without": "{:.1f}%".format(
            (base["profit"] - CB_RATE * CB_COST) / base["price"] * 100),
    }


DERIVED[CALLBACK] = cb_derived


# ---- should-contractors-waive-diagnostic-fee.html -------------------------
DIAG = "should-contractors-waive-diagnostic-fee.html"
# 30 min each way = 1.0 hr round-trip Drive Time.
DIAG_IN = dict(hours=1, workers=1, rate=75, materials=0, overhead=22, drive=1.0, fuel=0, margin=35)
REPAIR_IN = dict(hours=2.5, workers=1, rate=75, materials=320, overhead=22, drive=0, fuel=0, margin=35)
SMALL_IN = dict(hours=0.5, workers=1, rate=75, materials=40, overhead=22, drive=0, fuel=0, margin=35)
DIAG_FEE = 16500


def pct(num, den):
    return "{:.1f}%".format(num / den * 100)


@example(DIAG, "Pass 1, diagnostic visit (30 min each way)", **DIAG_IN)
def _(r):
    loss = r["total_cost"] - DIAG_FEE
    assert loss > 0
    return {"labor": usd(r["labor"]), "drive labor": usd(r["drive_labor"]),
            "direct": usd(r["direct"]), "overhead": usd(r["overhead"]),
            "total cost": usd(r["total_cost"]),
            "loss at $165 flat fee": "−" + usd(loss),
            "loss as % of the $165 fee": pct(loss, DIAG_FEE) + " loss",
            "fee that hits 35% (suggested charge)": usd(r["price"]),
            "profit at that fee": usd(r["profit"])}


@example(DIAG, "Pass 2, repair, no drive", **REPAIR_IN)
def _(r):
    return std_lines(r)


@example(DIAG, "Small same-visit repair", **SMALL_IN)
def _(r):
    return {"labor": usd(r["labor"]), "overhead": usd(r["overhead"]), "total cost": usd(r["total_cost"])}


def diag_derived():
    d = price_job(**DIAG_IN)["total_cost"]
    rep = price_job(**REPAIR_IN)
    small = price_job(**SMALL_IN)["total_cost"]
    cost = d + rep["total_cost"]
    p = rep["price"]
    out = {"combined cost": usd(cost)}
    a_rev = DIAG_FEE + p
    out["A revenue"] = usd(a_rev)
    out["A profit"] = usd(a_rev - cost)
    out["A margin"] = pct(a_rev - cost, a_rev)
    out["B repair charged"] = usd(p - DIAG_FEE)
    out["B profit"] = usd(p - cost)
    out["B margin"] = pct(p - cost, p)
    c_rev = a_rev - 8200
    out["C repair charged"] = usd(p - 8200)
    out["C revenue"] = usd(c_rev)
    out["C profit"] = usd(c_rev - cost)
    out["C margin"] = pct(c_rev - cost, c_rev)
    need = rc(cost * 100 / 65)
    out["D revenue needed"] = usd(need)
    out["D repair invoice before credit"] = usd(need)
    out["D customer pays on repair"] = usd(need - DIAG_FEE)
    out["D profit"] = usd(need - cost)
    out["D margin"] = pct(need - cost, need)
    p75 = a_rev - 7500
    out["$75 partial revenue"] = usd(p75)
    out["$75 partial margin"] = pct(p75 - cost, p75)
    big_cost = d + rc(240000 * 0.65)
    out["$2,400 repair, keep fee, margin"] = "{:.0f}%".format((240000 + DIAG_FEE - big_cost) / (240000 + DIAG_FEE) * 100)
    out["$2,400 repair, credit, margin"] = "{:.0f}%".format((240000 - big_cost) / 240000 * 100)
    out["small combined cost"] = usd(d + small)
    out["small keep-both profit"] = usd(DIAG_FEE + 20000 - d - small)
    out["small credit loss"] = usd(d + small - 20000)
    fee_ok = price_job(**DIAG_IN)["price"]
    out["fee priced off cost + repair"] = usd(fee_ok + p)
    out["fee priced off cost, combined margin"] = pct(fee_ok + p - cost, fee_ok + p)
    return out


DERIVED[DIAG] = diag_derived


# ---- change-order-premium-for-contractors.html ----------------------------
CO = "change-order-premium-for-contractors.html"
CO_A = dict(hours=4, workers=2, rate=45, materials=240, overhead=16, drive=0, fuel=0, margin=22)
# One of two plumbers makes a 0.75 hr supply run; Drive Time is x workers, so enter 0.375.
CO_B = dict(hours=4.5, workers=2, rate=45, materials=240, overhead=16, drive=0.375, fuel=0, margin=22)


@example(CO, "Pass A, bid-rate baseline", **CO_A)
def _(r):
    return {"labor": usd(r["labor"]), "materials": usd(r["materials"]), "direct": usd(r["direct"]),
            "overhead": usd(r["overhead"]), "total cost": usd(r["total_cost"]), "price": usd(r["price"])}


@example(CO, "Pass B, friction hours captured, same rate", **CO_B)
def _(r):
    return std_lines(r)


def co_derived():
    a = price_job(**CO_A)
    b = price_job(**CO_B)
    friction_labor = cents(1.75 * 45)
    friction_oh = js_round(friction_labor * 0.16)
    true_cost = a["total_cost"] + friction_labor + friction_oh
    return {
        "friction labor (1.75 x $45)": usd(friction_labor),
        "overhead on friction": usd(friction_oh),
        "unrecovered friction": usd(friction_labor + friction_oh),
        "true cost of Pass A work": usd(true_cost),
        "Pass A true margin": "{:.1f}%".format((a["price"] - true_cost) / a["price"] * 100),
        "Pass B minus Pass A": usd(b["price"] - a["price"]),
        "ten change orders": "${:,}".format((b["price"] - a["price"]) * 10 // 100 // 100 * 100),
    }


DERIVED[CO] = co_derived


HOURLY = "how-to-calculate-contractor-hourly-rate.html"


def se_tax(net_dollars):
    """SE tax per IRS: net SE earnings x 92.35% x 15.3%, in cents."""
    return js_round(cents(net_dollars) * SE_NET_FACTOR * SE_RATE)


# 2026 federal figures, single filer (IRS Rev. Proc. 2025-32).
STD_DEDUCTION_2026 = 16100
BRACKETS_2026 = [(12400, 0.10), (50400, 0.12), (105700, 0.22)]
# Idaho Form 40 TY2025 (latest posted, EFO00089 03-02-2026): federal AGI, minus
# the $15,750 single standard deduction, minus federal QBI, then the TY2025
# schedule (first $4,811 at 0%, the rest at 5.3%).
IDAHO_STD_DEDUCTION = 15750
IDAHO_ZERO_BRACKET = 4811
IDAHO_RATE = 0.053
QBI_RATE = 0.20


def qbi_deduction(qbi, taxable_before):
    """Lesser of 20% of QBI or 20% of taxable income before the QBI deduction."""
    return min(js_round(qbi * QBI_RATE), js_round(taxable_before * QBI_RATE))


def federal_tax_2026(taxable):
    tax, lower = 0, 0
    for upper, rate in BRACKETS_2026:
        tax += max(0, min(taxable, upper) - lower) * rate
        lower = upper
    return js_round(tax)


def idaho_taxable_income(agi, qbi_ded):
    return max(0, agi - IDAHO_STD_DEDUCTION - qbi_ded)


def idaho_tax(idaho_ti):
    return js_round(max(0, idaho_ti - IDAHO_ZERO_BRACKET) * IDAHO_RATE)


def hourly_derived():
    target = 72000
    se = js_round(se_tax(target) / 100)
    half = js_round(se / 2)
    agi = target - half
    taxable_before = agi - STD_DEDUCTION_2026
    qbi_ded = qbi_deduction(agi, taxable_before)
    taxable = taxable_before - qbi_ded
    fed = federal_tax_2026(taxable)
    idaho_ti = idaho_taxable_income(agi, qbi_ded)
    state = idaho_tax(idaho_ti)
    need = target + se + fed + state + 7200 + 3600
    working = -(-need // 1000) * 1000  # post rounds the need up to the next $1,000
    floor = cents(working / 1400)
    return {
        "SE tax on $72,000 (whole dollars)": "${:,}".format(se),
        "half SE deduction": "${:,}".format(half),
        "taxable income before QBI": "${:,}".format(taxable_before),
        "QBI deduction": "${:,}".format(qbi_ded),
        "federal taxable income": "${:,}".format(taxable),
        "federal income tax (2026, single)": "${:,}".format(fed),
        "Idaho standard deduction (single)": "${:,}".format(IDAHO_STD_DEDUCTION),
        "Idaho taxable income": "${:,}".format(idaho_ti),
        "Idaho tax (Form 40)": "${:,}".format(state),
        "total annual need": "${:,}".format(need),
        "rounded working number": "${:,}".format(working),
        "minimum hourly rate": usd(floor) + "/hr",
        "buffered sanity-check rate": usd(js_round(floor * 1.20)) + "/hr",
    }


DERIVED[HOURLY] = hourly_derived


SETAX = "self-employment-tax-for-contractors.html"


def setax_derived():
    net = 78000
    se_base = js_round(net * SE_NET_FACTOR)
    se = js_round(net * SE_NET_FACTOR * SE_RATE)
    half = js_round(se / 2)
    agi = net - half
    taxable_before = agi - STD_DEDUCTION_2026
    qbi_ded = qbi_deduction(agi, taxable_before)
    taxable = taxable_before - qbi_ded
    fed, lower, rows = 0, 0, {}
    for upper, rate in BRACKETS_2026:
        portion = max(0, min(taxable, upper) - lower)
        if portion <= 0:
            lower = upper
            continue
        tax = js_round(portion * rate)
        rows["{:.0f}% bracket tax".format(rate * 100)] = "${:,}".format(tax)
        rows["{:.0f}% bracket portion".format(rate * 100)] = "${:,}".format(portion)
        fed += portion * rate
        lower = upper
    fed = js_round(fed)
    idaho_ti = idaho_taxable_income(agi, qbi_ded)
    state = idaho_tax(idaho_ti)
    burden = se + fed + state
    eff = burden / net
    out = {
        "net x 92.35%": "${:,}".format(se_base),
        "SE tax": "${:,}".format(se),
        "half SE deduction": "${:,}".format(half),
        "2026 standard deduction": "${:,}".format(STD_DEDUCTION_2026),
        "taxable income before QBI": "${:,}".format(taxable_before),
        "QBI deduction": "${:,}".format(qbi_ded),
        "federal taxable income": "${:,}".format(taxable),
    }
    out.update(rows)
    out.update({
        "federal income tax": "${:,}".format(fed),
        "Idaho standard deduction (single)": "${:,}".format(IDAHO_STD_DEDUCTION),
        "Idaho taxable income": "${:,}".format(idaho_ti),
        "Idaho tax (Form 40)": "${:,}".format(state),
        "total tax burden": "${:,}".format(burden),
        "take-home": "${:,}".format(net - burden),
        "effective rate": "~{:.1f}%".format(eff * 100),
        "after-tax on $1,000 profit": "${:,}".format(js_round(1000 * (1 - eff))),
        "after-tax on $500 profit": "${:,}".format(js_round(500 * (1 - eff))),
        "cents kept per profit dollar": "about {:.0f} cents".format((1 - eff) * 100),
    })
    return out


DERIVED[SETAX] = setax_derived


ESTIMATE = "how-to-write-contractor-estimate.html"
OVERHEAD = "contractor-overhead-percentage.html"
QUOTE = "how-long-is-a-contractor-quote-good-for.html"
PROFIT = "contractor-job-profitability.html"
MARKUPVM = "contractor-markup-vs-margin.html"


# Panel-upgrade example holds overhead and drive/fuel flat. It is not a
# calculator run (price_job would apply Overhead % to the new materials).
def quote_derived():
    labor, mat0, oh, drive = 95000, 116000, 21000, 4500
    cost0 = labor + mat0 + oh + drive
    price0 = rc(cost0 * 100 / 80)
    mat1 = 117680
    cost1 = labor + mat1 + oh + drive
    price1 = rc(cost1 * 100 / 80)
    return {
        "original total cost": usd(cost0),
        "original price": usd(price0),
        "updated materials": usd(mat1),
        "wire increase": usd(mat1 - mat0),
        "re-run total cost": usd(cost1),
        "revised price": usd(price1),
        "delta": usd(price1 - price0),
        "materials share": "49%",
        "materials share math": "$1,160 ÷ $2,365 = 49.0%",
        "copper spike on $10k": "$84",
        "copper 50% wire": "$580",
        "copper 50% cost move": "$20.30",
        "copper 50% price move": "$25.38",
        "6k wire price swing": "$262.50",
    }


DERIVED[QUOTE] = quote_derived


def profit_derived():
    labor, materials, overhead, drive = 70000, 50000, 25000, 7000
    revenue = 200000
    cost = labor + materials + overhead + drive
    profit = revenue - cost
    set_aside = rc(profit * SE_NET_FACTOR * SE_RATE)
    return {
        "total costs": usd0(cost),
        "job profit": usd0(profit),
        "job profitability": "24%",
        "SE set-aside": usd(set_aside),
        "SE set-aside math": "$480 × 92.35% × 15.3% = $67.82",
    }


DERIVED[PROFIT] = profit_derived


# $500 labor (10 hrs x 1 worker x $50 example cost) + $800 materials, 20% overhead.
@example(OVERHEAD, "Apply overhead to a bid", hours=10, workers=1, rate=50, materials=800,
         overhead=20, drive=0, fuel=0, margin=0)
def _(r):
    return {"labor": usd0(r["labor"]), "materials": usd0(r["materials"]), "direct": usd0(r["direct"]),
            "overhead": usd0(r["overhead"]), "cost basis before profit": usd0(r["total_cost"])}


def overhead_derived():
    return {"overhead rate from the books": "{:.1f}%".format(12500 / (38000 + 22000) * 100)}


DERIVED[OVERHEAD] = overhead_derived


# ---- hvac-job-pricing.html (site root) ------------------------------------
HVAC_PAGE = "hvac-job-pricing.html"
# Example equipment at cost: condenser $1,945 + coil $965 + refrigerant 8 lb x $21
# + line set and supplies $180 + permit $150.
HVAC_MATERIALS = 1945 + 965 + 8 * 21 + 180 + 150
HVAC_INSTALL = dict(hours=5, workers=2, rate=42, materials=HVAC_MATERIALS, overhead=20,
                    drive=1.0, fuel=15, margin=25)


@example(HVAC_PAGE, "4-ton split system install, equipment at cost", **HVAC_INSTALL)
def _(r):
    gross = r["price"] - r["direct"] - r["fuel"]
    return {"materials input": "$" + "{:,}".format(HVAC_MATERIALS),
            "labor": usd(r["labor"]), "drive labor": usd(r["drive_labor"]),
            "materials": usd(r["materials"]), "direct": usd(r["direct"]),
            "overhead": usd(r["overhead"]), "fuel": usd(r["fuel"]),
            "total cost": usd(r["total_cost"]), "price": usd(r["price"]),
            "profit": usd(r["profit"]), "margin": "{:.1f}% margin".format(r["margin_pct"]),
            "gross before overhead": usd(gross),
            "gross margin before overhead": "{:.1f}%".format(gross / r["price"] * 100)}


def hvac_page_derived():
    r410 = [18490 / 25, 21700 / 25, 22500 / 25]   # 25-lb cylinders, cents per lb
    r454 = [40900 / 20, 44990 / 20]               # 20-lb cylinders, cents per lb
    return {
        "refrigerant 8 lb x $21": "refrigerant $" + str(8 * 21),
        "R-410A low, per lb": "about $" + str(int(min(r410) // 100)),
        "R-410A high, per lb": "to $" + str(js_round(max(r410) / 100)) + " a pound",
        "R-454B low, per lb": "about $" + str(int(min(r454) // 100)),
        "R-454B high, per lb": "to $" + str(math.ceil(max(r454) / 100)) + " a pound",
    }


DERIVED[HVAC_PAGE] = hvac_page_derived


# ---- how-to-mark-up-materials-as-a-contractor.html -------------------------
MARKUP = "how-to-mark-up-materials-as-a-contractor.html"


@example(MARKUP, "Example job, materials at cost, 20% margin", hours=3, workers=1, rate=45,
         materials=400, overhead=15, drive=0.5, fuel=10, margin=20)
def _(r):
    return std_lines(r)


def markup_derived():
    def m(markup):
        return markup / (1 + markup)
    return {
        "25% markup on $400": usd0(js_round(40000 * 1.25)),
        "25% markup as margin": "{:.0f}% margin".format(m(0.25) * 100),
        "$400 at 20% margin": "$400 ÷ 0.80 = " + usd0(js_round(40000 / 0.80)),
        "markup for 25% margin": "{:.1f}% <em>markup</em>".format(0.25 / 0.75 * 100),
        "$400 at 25% margin": usd(js_round(40000 / 0.75)),
        "Level 29% gross margin as markup": "About {:.0f}%".format(0.29 / 0.71 * 100),
        "Level 34% gross margin as markup": "to {:.0f}% markup".format(0.34 / 0.66 * 100),
    }


DERIVED[MARKUP] = markup_derived


# ---- contractor-profit-margins-by-trade.html -------------------------------
MARGINS = "contractor-profit-margins-by-trade.html"


@example(MARGINS, "Example job, wage in the rate, 10% margin",
         hours=5, workers=1, rate=60, materials=150, overhead=15, drive=0.5, fuel=12, margin=10)
def _(r):
    return std_lines(r)


def margins_derived():
    before, after = 90000, 100000 * 1.05
    return {
        "35% gross less 20 points": "net margin is {}%".format(35 - 20),
        "35% gross less 28 points": "net margin is {}%".format(35 - 28),
        "20% of $150,000": "${:,}".format(150000 * 20 // 100),
        "10% of $150,000": "${:,}".format(150000 * 10 // 100),
        "30% of $150,000": "${:,}".format(150000 * 30 // 100),
        "20% of $200,000": "${:,}".format(200000 * 20 // 100),
        "8% of $400,000": "${:,}".format(400000 * 8 // 100),
        "$900 cost on $1,000 price": "{:.1f}% margin".format((100000 - before) / 100000 * 100),
        "price up 5%": "${:,.0f}".format(after / 100),
        "margin after 5% raise": "becomes {:.1f}%".format((after - before) / after * 100),
        "SE tax share of profit": "about {:.1f}% of profit".format(SE_RATE * SE_NET_FACTOR * 100),
        "25% markup as margin": "a 25% markup produces a {:.0f}% margin".format(25 / 125 * 100),
    }


DERIVED[MARGINS] = margins_derived

PLUMBER_PAGE = "plumber-job-pricing.html"


def plumber_derived():
    # HomeGuide plumber cost (Sep 25, 2023, US national), verified in the PR #48 sourcing check.
    return {
        "HomeGuide plumber labor range": "roughly $45 to $150 an hour",
        "HomeGuide service-call range": "about $50 to $200 that often cover the first hour",
        "HomeGuide citation": "HomeGuide, Sep 25, 2023, US national",
        "HomeGuide link": "https://homeguide.com/costs/plumber-cost",
    }


DERIVED[PLUMBER_PAGE] = plumber_derived


# ---- ppi-release-day-refresh-open-quotes.html -----------------------------
PPI = "ppi-release-day-refresh-open-quotes.html"
PPI_BASE = dict(hours=16, workers=2, rate=42, overhead=15, drive=1.5, fuel=35, margin=20)


@example(PPI, "Original quote, copper feeder run", materials=2400, **PPI_BASE)
def _(r):
    return std_lines(r)


@example(PPI, "Refreshed quote, today's distributor sheet", materials=2760, **PPI_BASE)
def _(r):
    out = std_lines(r)
    del out["profit"]
    return out


def ppi_derived():
    old = price_job(materials=2400, **PPI_BASE)
    new = price_job(materials=2760, **PPI_BASE)
    honor_profit = old["price"] - new["total_cost"]
    return {
        "price gap": usd(new["price"] - old["price"]),
        "material increase": usd(new["materials"] - old["materials"]),
        "honor-old profit": usd(honor_profit),
        "honor-old margin": "{:.1f}%".format(honor_profit / old["price"] * 100),
        "profit gone": usd(old["profit"] - honor_profit),
        "enr 27.2% on old materials": usd(js_round(old["materials"] * 0.272)),
        "price per extra material dollar": "1.4375",
        "feeder material share": "42.8%",
        "repipe material share": "37.8%",
        "rtu material share": "20.0%",
        "troubleshoot material share": "10.0%",
    }


DERIVED[PPI] = ppi_derived


# ---- how-to-price-diesel-into-jobs.html -----------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
DIESEL = "how-to-price-diesel-into-jobs.html"
DIESEL_BASE = dict(hours=16, workers=2, rate=38, materials=900, overhead=20, drive=3, margin=20)
DIESEL_EIA_NOW = 6.179  # week of Oct 12, 2026
DIESEL_EIA_OLD = 3.665  # week of Oct 13, 2025
DIESEL_GALLONS = 52


@example(DIESEL, "Worked example, dump truck and skid steer",
         fuel=DIESEL_GALLONS * DIESEL_EIA_NOW, **DIESEL_BASE)
def _(r):
    return std_lines(r)


@example(DIESEL, "Fuel field left blank", fuel=0, **DIESEL_BASE)
def _(r):
    return {
        "quoted cost, no fuel": usd(r["total_cost"]),
        "quoted price": usd(r["price"]),
    }


@example(DIESEL, "Fuel at last year's price",
         fuel=DIESEL_GALLONS * DIESEL_EIA_OLD, **DIESEL_BASE)
def _(r):
    return {
        "fuel at the old price": usd(r["fuel"]),
        "quoted cost": usd(r["total_cost"]),
        "quoted price": usd(r["price"]),
    }


def diesel_derived():
    full = price_job(fuel=DIESEL_GALLONS * DIESEL_EIA_NOW, **DIESEL_BASE)
    blank = price_job(fuel=0, **DIESEL_BASE)
    old = price_job(fuel=DIESEL_GALLONS * DIESEL_EIA_OLD, **DIESEL_BASE)
    assert full["labor"] == 121600
    assert full["drive_labor"] == 22800
    assert full["materials"] == 90000
    assert full["direct"] == 234400
    assert full["overhead"] == 46880
    assert full["fuel"] == 32131
    assert full["total_cost"] == 313411
    assert full["price"] == 391764
    assert full["profit"] == 78353
    assert blank["total_cost"] == 281280
    assert blank["price"] == 351600
    assert old["fuel"] == 19058
    assert old["total_cost"] == 300338
    assert old["price"] == 375423

    miles = 60 * 2
    truck_gal = miles / 7.5
    machine_hours = 6 * 2
    machine_gal = machine_hours * 3.0
    gallons = truck_gal + machine_gal
    assert gallons == DIESEL_GALLONS

    fuel_thousandths = DIESEL_GALLONS * 6179  # $321.308 before cent rounding
    assert fuel_thousandths == 321308
    price_whole, price_rem = divmod(full["total_cost"], 100 - DIESEL_BASE["margin"])
    assert price_rem * 10000 % (100 - DIESEL_BASE["margin"]) == 0
    unrounded_price = "${:,}.{:04d}".format(
        price_whole, price_rem * 10000 // (100 - DIESEL_BASE["margin"]))
    old_whole, old_rem = divmod(old["total_cost"], 100 - DIESEL_BASE["margin"])
    assert old_rem * 1000 % (100 - DIESEL_BASE["margin"]) == 0
    unrounded_old = "${:,}.{:03d}".format(
        old_whole, old_rem * 1000 // (100 - DIESEL_BASE["margin"]))

    real_blank_profit = blank["price"] - full["total_cost"]
    real_old_profit = old["price"] - full["total_cost"]
    yoy = (DIESEL_EIA_NOW - DIESEL_EIA_OLD) / DIESEL_EIA_OLD * 100
    buried = (full["price"] - blank["total_cost"]) / full["price"] * 100
    share = full["fuel"] / full["price"] * 100
    blank_margin = real_blank_profit / blank["price"] * 100
    old_margin = real_old_profit / old["price"] * 100
    full_margin = full["profit"] / full["price"] * 100
    points_tenths = js_round(full_margin * 10) - js_round(old_margin * 10)

    up_thousandths = DIESEL_GALLONS * (6500 - 6179)    # assumed $6.50 reference
    down_thousandths = DIESEL_GALLONS * (6179 - 5900)  # assumed $5.90 reference
    svc_thousandths = 2 * 6179                         # 24 miles / 12 mpg
    return {
        "truck gallons": "{:.1f}".format(truck_gal),
        "machine gallons": "{:.1f}".format(machine_gal),
        "total gallons": "{:.1f}".format(gallons),
        "unrounded fuel": "$%d.%03d" % (fuel_thousandths // 1000, fuel_thousandths % 1000),
        "unrounded price": unrounded_price,
        "unrounded old price": unrounded_old,
        "year over year": "{:.1f}%".format(yoy),
        "fuel share of price": "{:.1f}%".format(share),
        "blank real profit": usd(real_blank_profit),
        "blank real margin": "{:.1f}%".format(blank_margin),
        "collected less": usd(full["price"] - blank["price"]),
        "kept less": usd(full["profit"] - real_blank_profit),
        "old real profit": usd(real_old_profit),
        "old real margin": "{:.1f}%".format(old_margin),
        "fuel line short": usd(full["fuel"] - old["fuel"]),
        "quote low": usd(full["price"] - old["price"]),
        "profit drop": usd(full["profit"] - real_old_profit),
        "margin points given up": "{:.1f} points".format(points_tenths / 10),
        "buried margin": "{:.1f}%".format(buried),
        "surcharge up per gallon": "$%d.%03d" % (0, 6500 - 6179),
        "surcharge added": usd(js_round(up_thousandths / 10)),
        "surcharge down per gallon": "$%d.%03d" % (0, 6179 - 5900),
        "surcharge credited": usd(js_round(down_thousandths / 10)),
        "service call fuel": usd(js_round(svc_thousandths / 10)),
        "margin earned": "{:.1f}%".format(full_margin),
    }


DERIVED[DIESEL] = diesel_derived


# ---- how-to-price-christmas-light-installation.html -----------------------
# Fuel stays outside the overhead base. Overhead is 15% of labor + drive labor + materials.
LIGHTS = "how-to-price-christmas-light-installation.html"
LIGHTS_BASE = dict(workers=2, rate=38, overhead=15, drive=1, fuel=20, margin=30)


@example(LIGHTS, "Example 1, labor only on the customer's strands",
         hours=4, materials=30, **LIGHTS_BASE)
def _(r):
    return std_lines(r)


@example(LIGHTS, "Example 2, supplied LEDs, install",
         hours=4, materials=210, **LIGHTS_BASE)
def _(r):
    return std_lines(r)


@example(LIGHTS, "Example 2, takedown and storage",
         hours=1.5, materials=40, **LIGHTS_BASE)
def _(r):
    return std_lines(r)


@example(LIGHTS, "One wreath under the minimum",
         hours=1, workers=1, rate=38, materials=0, overhead=15, drive=0.5, fuel=10, margin=30)
def _(r):
    return {
        "labor": usd(r["labor"]),
        "drive labor": usd(r["drive_labor"]),
        "direct": usd(r["direct"]),
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
        "profit": usd(r["profit"]),
    }


def lights_trunc(numer, den, places):
    """Truncate numer/den to `places` decimals. numer/den is already in dollars."""
    scale = 10 ** places
    scaled = numer * scale // den
    whole, frac = divmod(scaled, scale)
    if whole >= 1000:
        return "${:,}.{:0{}d}".format(whole, frac, places)
    return "${}.{:0{}d}".format(whole, frac, places)


def lights_derived():
    labor_only = price_job(hours=4, materials=30, **LIGHTS_BASE)
    install = price_job(hours=4, materials=210, **LIGHTS_BASE)
    takedown = price_job(hours=1.5, materials=40, **LIGHTS_BASE)
    wreath = price_job(hours=1, workers=1, rate=38, materials=0, overhead=15,
                       drive=0.5, fuel=10, margin=30)
    assert labor_only["labor"] == 30400
    assert labor_only["drive_labor"] == 7600
    assert labor_only["materials"] == 3000
    assert labor_only["direct"] == 41000
    assert labor_only["overhead"] == 6150
    assert labor_only["fuel"] == 2000
    assert labor_only["total_cost"] == 49150
    assert labor_only["price"] == 70214
    assert labor_only["profit"] == 21064
    assert install["materials"] == 21000
    assert install["direct"] == 59000
    assert install["overhead"] == 8850
    assert install["total_cost"] == 69850
    assert install["price"] == 99786
    assert install["profit"] == 29936
    assert takedown["labor"] == 11400
    assert takedown["direct"] == 23000
    assert takedown["overhead"] == 3450
    assert takedown["total_cost"] == 28450
    assert takedown["price"] == 40643
    assert takedown["profit"] == 12193
    assert wreath["labor"] == 3800
    assert wreath["drive_labor"] == 1900
    assert wreath["direct"] == 5700
    assert wreath["overhead"] == 855
    assert wreath["total_cost"] == 7555
    assert wreath["price"] == 10793
    assert wreath["profit"] == 3238
    season = install["price"] + takedown["price"]
    assert season == 140429
    assert 900 // 5 == 180

    den = 100 - LIGHTS_BASE["margin"]
    share = takedown["price"] / install["price"] * 100
    return {
        "unrounded labor-only price": lights_trunc(labor_only["total_cost"], den, 6),
        "unrounded install price": "$997.86",
        "unrounded takedown price": lights_trunc(takedown["total_cost"], den, 6),
        "unrounded wreath price": lights_trunc(wreath["total_cost"], den, 6),
        "labor-only per foot": lights_trunc(labor_only["price"], 15000, 4),
        "labor-only per foot rounded": usd(js_round(labor_only["price"] / 150)),
        "install per foot": lights_trunc(install["price"], 15000, 4),
        "install per foot rounded": usd(js_round(install["price"] / 150)),
        "season total": usd(season),
        "season per foot": lights_trunc(season, 15000, 4),
        "season per foot rounded": usd(js_round(season / 150)),
        "takedown share": "about {:.0f}%".format(share),
        "light cost per season": "$%d" % (900 // 5),
        "margin earned": "{:.1f}%".format(labor_only["margin_pct"]),
    }


DERIVED[LIGHTS] = lights_derived


# ---- how-to-price-salt-per-application.html -------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
SALT = "how-to-price-salt-per-application.html"
SALT_BASE = dict(workers=1, rate=40, overhead=20, drive=0.25, fuel=6, margin=30)
# Stated reference prices, entered after rounding salt dollars to the cent.
SALT_TON_DG = 86.68   # Downers Grove Morton via Illinois contract, Oct 13, 2026
SALT_TON_YORK = 111.41  # Yorkville Midwest Salt, Shaw Local, Aug 13, 2026


@example(SALT, "Example 1, one application on a small commercial lot",
         hours=0.5, materials=0.15 * SALT_TON_DG, **SALT_BASE)
def _(r):
    return std_lines(r)


@example(SALT, "Example 2, higher salt cost on the same lot",
         hours=0.5, materials=0.15 * SALT_TON_YORK, **SALT_BASE)
def _(r):
    return std_lines(r)


@example(SALT, "Example 2, very small lot at the higher salt cost",
         hours=0.25, materials=0.03 * SALT_TON_YORK, **SALT_BASE)
def _(r):
    return std_lines(r)


def salt_derived():
    lot = price_job(hours=0.5, materials=0.15 * SALT_TON_DG, **SALT_BASE)
    higher = price_job(hours=0.5, materials=0.15 * SALT_TON_YORK, **SALT_BASE)
    small = price_job(hours=0.25, materials=0.03 * SALT_TON_YORK, **SALT_BASE)
    assert lot["materials"] == 1300
    assert lot["direct"] == 4300
    assert lot["overhead"] == 860
    assert lot["total_cost"] == 5760
    assert lot["price"] == 8229
    assert lot["profit"] == 2469
    assert higher["materials"] == 1671
    assert higher["direct"] == 4671
    assert higher["overhead"] == 934
    assert higher["total_cost"] == 6205
    assert higher["price"] == 8864
    assert higher["profit"] == 2659
    assert small["labor"] == 1000
    assert small["materials"] == 334
    assert small["direct"] == 2334
    assert small["overhead"] == 467
    assert small["total_cost"] == 3401
    assert small["price"] == 4859
    assert small["profit"] == 1458
    minimum = 7500  # assumed $75.00 per-application minimum
    stale_profit = lot["price"] - higher["total_cost"]
    min_profit = minimum - small["total_cost"]
    return {
        "price increase": usd(higher["price"] - lot["price"]),
        "stale profit": usd(stale_profit),
        "stale margin": "{:.1f}%".format(stale_profit / lot["price"] * 100),
        "small lot profit": usd(small["profit"]),
        "minimum profit": usd(min_profit),
        "minimum margin": "{:.1f}%".format(min_profit / minimum * 100),
        "margin earned": "{:.1f}%".format(lot["margin_pct"]),
    }


DERIVED[SALT] = salt_derived


# ---- how-to-price-frost-line-digging.html ---------------------------------
# Fuel stays outside the overhead base. Overhead is a percent of labor + drive labor + materials.
FROST = "how-to-price-frost-line-digging.html"
FROST_RENTED = dict(hours=10, workers=2, rate=42.50, materials=990, overhead=15, drive=1, fuel=75, margin=25)
FROST_OWNED = dict(hours=10, workers=2, rate=42.50, materials=400, overhead=25, drive=1, fuel=75, margin=25)
FROST_CLAY = dict(hours=14, workers=2, rate=42.50, materials=400, overhead=25, drive=2, fuel=126, margin=25)


@example(FROST, "Example 1, rented mini excavator", **FROST_RENTED)
def _(r):
    return std_lines(r)


@example(FROST, "Example 2, owned machine", **FROST_OWNED)
def _(r):
    return std_lines(r)


@example(FROST, "Example 2, clay and cobbles", **FROST_CLAY)
def _(r):
    return std_lines(r)


def frost_derived():
    rented = price_job(**FROST_RENTED)
    owned = price_job(**FROST_OWNED)
    clay = price_job(**FROST_CLAY)
    assert rented["total_cost"] == 228875
    assert rented["price"] == 305167
    assert rented["profit"] == 76292
    assert owned["total_cost"] == 174375
    assert owned["price"] == 232500
    assert owned["profit"] == 58125
    assert clay["total_cost"] == 232600
    assert clay["price"] == 310133
    assert clay["profit"] == 77533
    return {
        "price drop vs rented": usd(rented["price"] - owned["price"]),
        "clay price increase": usd(clay["price"] - owned["price"]),
        "rented per foot": usd(js_round(rented["price"] / 120)),
        "owned per foot": usd(js_round(owned["price"] / 120)),
        "clay per foot": usd(js_round(clay["price"] / 120)),
        "margin earned": "{:.1f}%".format(owned["margin_pct"]),
    }


DERIVED[FROST] = frost_derived


# ---- how-to-price-snow-plowing-per-push.html ------------------------------
# Fuel / Travel Cost carries diesel plus the per-push equipment share.
# Overhead is 15% of labor + drive labor + materials; fuel/equipment is after overhead.
PLOW = "how-to-price-snow-plowing-per-push.html"
PLOW_BASE = dict(hours=0.75, workers=1, rate=40, materials=20, overhead=15,
                 drive=0.25, margin=25)
PLOW_EQUIP_200 = 30   # $30,000 / 5 seasons / 200 pushes
PLOW_EQUIP_100 = 60   # same setup, 100-push winter
PLOW_FUEL = 8


@example(PLOW, "Example 1, one push, equipment in Fuel / Travel Cost",
         fuel=PLOW_FUEL + PLOW_EQUIP_200, **PLOW_BASE)
def _(r):
    return std_lines(r)


@example(PLOW, "Example 1, equipment folded into Overhead %",
         fuel=PLOW_FUEL, **{**PLOW_BASE, "overhead": 65})
def _(r):
    return {
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
    }


@example(PLOW, "Example 1, double-counted equipment",
         fuel=PLOW_FUEL + PLOW_EQUIP_200, **{**PLOW_BASE, "overhead": 65})
def _(r):
    return {"total cost": usd(r["total_cost"]), "price": usd(r["price"])}


@example(PLOW, "Example 2, warm winter, 100 pushes",
         fuel=PLOW_FUEL + PLOW_EQUIP_100, **PLOW_BASE)
def _(r):
    return std_lines(r)


@example(PLOW, "Tiny lot, 200-push winter, no salt",
         hours=0.25, workers=1, rate=40, materials=0, overhead=15,
         drive=0.25, fuel=PLOW_FUEL + PLOW_EQUIP_200, margin=25)
def _(r):
    return std_lines(r)


def plow_derived():
    main = price_job(fuel=PLOW_FUEL + PLOW_EQUIP_200, **PLOW_BASE)
    folded = price_job(fuel=PLOW_FUEL, **{**PLOW_BASE, "overhead": 65})
    double = price_job(fuel=PLOW_FUEL + PLOW_EQUIP_200, **{**PLOW_BASE, "overhead": 65})
    warm = price_job(fuel=PLOW_FUEL + PLOW_EQUIP_100, **PLOW_BASE)
    tiny = price_job(hours=0.25, workers=1, rate=40, materials=0, overhead=15,
                     drive=0.25, fuel=PLOW_FUEL + PLOW_EQUIP_200, margin=25)
    setup = 3000000          # $30,000.00
    seasons = 5
    per_season = setup // seasons
    share_200 = per_season // 200
    share_100 = per_season // 100
    typical_base = main["direct"]
    season_base_200 = 200 * typical_base
    equip_pct = per_season / season_base_200 * 100
    season_base_100 = 100 * typical_base
    thin_equip_pct = per_season / season_base_100 * 100
    thin_oh_pct = 15 + thin_equip_pct
    thin_oh = rc(typical_base * thin_oh_pct / 100)
    tiny_share = tiny["price"] / main["price"] * 100
    assert main["labor"] == 3000
    assert main["drive_labor"] == 1000
    assert main["materials"] == 2000
    assert main["direct"] == 6000
    assert main["overhead"] == 900
    assert main["fuel"] == 3800
    assert main["total_cost"] == 10700
    assert main["price"] == 14267
    assert main["profit"] == 3567
    assert folded["overhead"] == 3900
    assert folded["total_cost"] == 10700
    assert folded["price"] == 14267
    assert double["total_cost"] == 13700
    assert double["price"] == 18267
    assert warm["fuel"] == 6800
    assert warm["total_cost"] == 13700
    assert warm["price"] == 18267
    assert warm["profit"] == 4567
    assert tiny["labor"] == 1000
    assert tiny["direct"] == 2000
    assert tiny["overhead"] == 300
    assert tiny["total_cost"] == 6100
    assert tiny["price"] == 8133
    assert tiny["profit"] == 2033
    return {
        "equipment per season": usd(per_season),
        "equipment share, 200 pushes": usd(share_200),
        "equipment share, 100 pushes": usd(share_100),
        "season overhead base, 200 pushes": usd(season_base_200),
        "equipment portion of overhead": "{:.0f}%".format(equip_pct),
        "snow overhead with equipment": "{:.0f}%".format(15 + equip_pct),
        "thin-winter equipment portion": "{:.0f}%".format(thin_equip_pct),
        "thin-winter overhead": "{:.0f}%".format(thin_oh_pct),
        "thin-winter overhead dollars": usd(thin_oh),
        "double-count extra": usd(double["price"] - main["price"]),
        "tiny vs small-lot price": "about {:.0f}%".format(tiny_share),
        "margin earned": "{:.1f}%".format(main["margin_pct"]),
    }


DERIVED[PLOW] = plow_derived


# ---- how-to-price-burst-pipe-repair.html ----------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
# The trip fee is quoted as a separate line and is not in the calculator.
BURST = "how-to-price-burst-pipe-repair.html"
BURST_OPEN = dict(hours=2.5, workers=1, rate=67.50, materials=38, overhead=20,
                  drive=0.5, fuel=12, margin=35)
BURST_WALL = dict(hours=4.5, workers=1, rate=67.50, materials=38, overhead=20,
                  drive=0.5, fuel=12, margin=35)
BURST_TRIP = 15000  # assumed $150.00 trip fee, outside the calculator


@example(BURST, "Example 1, open basement ceiling", **BURST_OPEN)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    return out


@example(BURST, "Example 2, finished exterior wall", **BURST_WALL)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    return out


def burst_derived():
    open_run = price_job(**BURST_OPEN)
    wall = price_job(**BURST_WALL)
    assert open_run["labor"] == 16875
    assert open_run["drive_labor"] == 3375
    assert open_run["materials"] == 3800
    assert open_run["direct"] == 24050
    assert open_run["overhead"] == 4810
    assert open_run["fuel"] == 1200
    assert open_run["total_cost"] == 30060
    assert open_run["price"] == 46246
    assert open_run["profit"] == 16186
    assert wall["labor"] == 30375
    assert wall["direct"] == 37550
    assert wall["overhead"] == 7510
    assert wall["total_cost"] == 46260
    assert wall["price"] == 71169
    assert wall["profit"] == 24909
    return {
        "unrounded open price": "$462.4615",
        "unrounded wall price": "$711.6923",
        "open plus trip": usd(open_run["price"] + BURST_TRIP),
        "wall plus trip": usd(wall["price"] + BURST_TRIP),
        "access hours price difference": usd(wall["price"] - open_run["price"]),
        "margin earned": "{:.2f}%".format(open_run["margin_pct"]),
    }


DERIVED[BURST] = burst_derived


# ---- how-to-price-emergency-roof-tarp.html --------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
# Visit 2 inspection fee is quoted as a separate line and is not in the calculator.
TARP = "how-to-price-emergency-roof-tarp.html"
TARP_VISIT1 = dict(hours=2.0, workers=2, rate=55, materials=85, overhead=20,
                   drive=0.5, fuel=15, margin=35)
TARP_VISIT2 = dict(hours=1.5, workers=2, rate=40, materials=45, overhead=20,
                   drive=0.5, fuel=12, margin=25)
TARP_INSPECT = 17500  # assumed $175.00 diagnostic/inspection fee, outside the calculator


@example(TARP, "Example 1, small tarp after hours", **TARP_VISIT1)
def _(r):
    return std_lines(r)


@example(TARP, "Example 2, daytime pipe boot find and fix", **TARP_VISIT2)
def _(r):
    return std_lines(r)


def tarp_derived():
    visit1 = price_job(**TARP_VISIT1)
    visit2 = price_job(**TARP_VISIT2)
    assert visit1["labor"] == 22000
    assert visit1["drive_labor"] == 5500
    assert visit1["materials"] == 8500
    assert visit1["direct"] == 36000
    assert visit1["overhead"] == 7200
    assert visit1["fuel"] == 1500
    assert visit1["total_cost"] == 44700
    assert visit1["price"] == 68769
    assert visit1["profit"] == 24069
    assert visit2["labor"] == 12000
    assert visit2["drive_labor"] == 4000
    assert visit2["materials"] == 4500
    assert visit2["direct"] == 20500
    assert visit2["overhead"] == 4100
    assert visit2["fuel"] == 1200
    assert visit2["total_cost"] == 25800
    assert visit2["price"] == 34400
    assert visit2["profit"] == 8600
    return {
        "visit 2 total": usd(TARP_INSPECT + visit2["price"]),
        "inspection fee": usd(TARP_INSPECT),
        "visit 1 margin earned": "{:.1f}%".format(visit1["margin_pct"]),
        "visit 2 margin earned": "{:.1f}%".format(visit2["margin_pct"]),
    }


DERIVED[TARP] = tarp_derived


# ---- how-to-price-ice-dam-removal.html ------------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
ICE = "how-to-price-ice-dam-removal.html"
ICE_COMBINED = dict(hours=3.0, workers=2, rate=48, materials=620, overhead=20,
                    drive=0.5, fuel=12, margin=25)
ICE_SNOW = dict(hours=1.0, workers=2, rate=48, materials=0, overhead=20,
                drive=0, fuel=0, margin=25)
ICE_STEAM = dict(hours=2.0, workers=2, rate=48, materials=620, overhead=20,
                 drive=0.5, fuel=12, margin=25)


@example(ICE, "Daytime visit, snow first then steam, combined", **ICE_COMBINED)
def _(r):
    return std_lines(r)


@example(ICE, "Roof snow line", **ICE_SNOW)
def _(r):
    return std_lines(r)


@example(ICE, "Ice dam steam line", **ICE_STEAM)
def _(r):
    return std_lines(r)


def ice_derived():
    combined = price_job(**ICE_COMBINED)
    snow = price_job(**ICE_SNOW)
    steam = price_job(**ICE_STEAM)
    assert combined["labor"] == 28800
    assert combined["drive_labor"] == 4800
    assert combined["materials"] == 62000
    assert combined["direct"] == 95600
    assert combined["overhead"] == 19120
    assert combined["fuel"] == 1200
    assert combined["total_cost"] == 115920
    assert combined["price"] == 154560
    assert combined["profit"] == 38640
    assert snow["labor"] == 9600
    assert snow["direct"] == 9600
    assert snow["overhead"] == 1920
    assert snow["total_cost"] == 11520
    assert snow["price"] == 15360
    assert snow["profit"] == 3840
    assert steam["labor"] == 19200
    assert steam["drive_labor"] == 4800
    assert steam["materials"] == 62000
    assert steam["direct"] == 86000
    assert steam["overhead"] == 17200
    assert steam["fuel"] == 1200
    assert steam["total_cost"] == 104400
    assert steam["price"] == 139200
    assert steam["profit"] == 34800
    assert snow["price"] + steam["price"] == combined["price"]
    assert snow["profit"] + steam["profit"] == combined["profit"]
    return {
        "ticket total": usd(snow["price"] + steam["price"]),
        "line profits add back": usd(snow["profit"] + steam["profit"]),
        "ice dam guys 3-hour minimum": usd(cents(875 * 3)),
        "short eave reuses steam cost": usd(steam["total_cost"]),
        "short eave reuses steam price": usd(steam["price"]),
        "short eave reuses steam profit": usd(steam["profit"]),
    }


DERIVED[ICE] = ice_derived


# ---- section-179-deduction-2026-job-price.html ----------------------------
# Fuel stays outside the overhead base. Overhead is 40% of labor + drive labor
# + materials when the truck is in Overhead %, or 20% when it is left out.
SEC179 = "section-179-deduction-2026-job-price.html"
SEC179_JOB = dict(hours=2.0, workers=1, rate=48, materials=0, overhead=40,
                  drive=0.5, fuel=12, margin=25)
SEC179_NO_TRUCK = dict(hours=2.0, workers=1, rate=48, materials=0, overhead=20,
                       drive=0.5, fuel=12, margin=25)


@example(SEC179, "Labeled truck purchase, Overhead % includes the truck", **SEC179_JOB)
def _(r):
    return std_lines(r)


@example(SEC179, "Same job at ordinary 20% overhead, truck left out", **SEC179_NO_TRUCK)
def _(r):
    return {
        "overhead": usd(r["overhead"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
        "profit": usd(r["profit"]),
    }


def sec179_derived():
    with_truck = price_job(**SEC179_JOB)
    no_truck = price_job(**SEC179_NO_TRUCK)
    purchase = cents(60000)
    residual = cents(0)
    recoverable = purchase - residual
    years = 5
    annual = recoverable // years
    billable = 1200
    per_hour = annual // billable
    oh_base = cents(60000)
    equip_pct = annual / oh_base * 100
    ordinary_pct = 20
    enter_pct = ordinary_pct + equip_pct
    loaded = cents(48)
    hourly_alt = loaded + per_hour
    gap = with_truck["price"] - no_truck["price"]
    equip_oh = with_truck["overhead"] - no_truck["overhead"]
    assert with_truck["labor"] == 9600
    assert with_truck["drive_labor"] == 2400
    assert with_truck["materials"] == 0
    assert with_truck["direct"] == 12000
    assert with_truck["overhead"] == 4800
    assert with_truck["fuel"] == 1200
    assert with_truck["total_cost"] == 18000
    assert with_truck["price"] == 24000
    assert with_truck["profit"] == 6000
    assert no_truck["overhead"] == 2400
    assert no_truck["total_cost"] == 15600
    assert no_truck["price"] == 20800
    assert no_truck["profit"] == 5200
    assert annual == 1200000
    assert per_hour == 1000
    assert equip_pct == 20
    assert enter_pct == 40
    assert hourly_alt == 5800
    assert gap == 3200
    assert equip_oh == 2400
    return {
        "annual cost": usd(annual),
        "equipment per billable hour": usd(per_hour),
        "equipment add-on": "{:.0f}%".format(equip_pct),
        "overhead to enter": "{:.0f}%".format(enter_pct),
        "hourly rate with equipment share": usd(hourly_alt),
        "price gap with vs without truck": usd(gap),
        "equipment overhead on the job": usd(equip_oh),
        "sanity per-hour times hours": usd(per_hour * billable),
        "sanity add-on times base": usd(js_round(oh_base * equip_pct / 100)),
    }


DERIVED[SEC179] = sec179_derived


# ---- how-to-price-water-heater-replacement.html ---------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Material Markup is 0. Tank and fittings sit in Material Cost;
# labor hours stay on their own line.
WH = "how-to-price-water-heater-replacement.html"
WH_JOB = dict(hours=3.0, workers=1, rate=48, materials=1000, overhead=20,
              drive=0.5, fuel=12, margin=25)


@example(WH, "Daytime 40-gallon gas swap", **WH_JOB)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    return out


def wh_derived():
    r = price_job(**WH_JOB)
    gap = cents(2703) - cents(1575)
    assert r["labor"] == 14400
    assert r["drive_labor"] == 2400
    assert r["materials"] == 100000
    assert r["direct"] == 116800
    assert r["overhead"] == 23360
    assert r["fuel"] == 1200
    assert r["total_cost"] == 141360
    assert r["price"] == 188480
    assert r["profit"] == 47120
    assert gap == 112800
    return {
        "wellmann vs arc 40-gal gas gap": usd0(gap),
    }


DERIVED[WH] = wh_derived


# ---- how-to-price-construction-heater-rental.html -------------------------
# Fuel stays outside the overhead base. Overhead is 15% of labor + drive labor
# + materials. Material Markup is 0. Heater rental and propane gallons sit in
# Material Cost; refill and check hours stay on their own line.
HEAT = "how-to-price-construction-heater-rental.html"
HEAT_JOB = dict(hours=14, workers=1, rate=42, materials=2234.81, overhead=15,
                drive=12, fuel=84, margin=20)
HEAT_NO_PROPANE = dict(hours=14, workers=1, rate=42, materials=260, overhead=15,
                       drive=12, fuel=84, margin=20)


@example(HEAT, "Four weeks of heat in the Milwaukee area", **HEAT_JOB)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    return out


@example(HEAT, "Same ticket without propane", **HEAT_NO_PROPANE)
def _(r):
    return {"price without propane": usd(r["price"])}


def heat_derived():
    r = price_job(**HEAT_JOB)
    no_prop = price_job(**HEAT_NO_PROPANE)
    gap = r["price"] - no_prop["price"]
    gallons = 672 * 125000 / 91452
    propane_wi = js_round(gallons * 2.150 * 100)
    propane_ne = js_round(918.5146 * 3.884 * 100)
    region_gap = propane_ne - propane_wi
    assert r["labor"] == 58800
    assert r["drive_labor"] == 50400
    assert r["materials"] == 223481
    assert r["direct"] == 332681
    assert r["overhead"] == 49902
    assert r["fuel"] == 8400
    assert r["total_cost"] == 390983
    assert r["price"] == 488729
    assert r["profit"] == 97746
    assert no_prop["price"] == 204850
    assert gap == 283879
    assert propane_wi == 197481
    assert propane_ne == 356751
    assert region_gap == 159270
    return {
        "propane wisconsin": usd(propane_wi),
        "propane new england": usd(propane_ne),
        "region propane gap": usd(region_gap),
        "without propane gap": usd(gap),
        "net profit": usd(r["profit"]),
        "suggested charge": usd(r["price"]),
    }


DERIVED[HEAT] = heat_derived


# ---- how-to-price-furnace-replacement.html --------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Material Markup is 0. Furnace, install kit, permit, and disposal
# sit in Material Cost; on-site hours stay on their own line.
FURNACE_REPL = "how-to-price-furnace-replacement.html"
FURNACE_REPL_JOB = dict(hours=6, workers=2, rate=45, materials=1733.52,
                        overhead=20, drive=1.5, fuel=18, margin=20)
FURNACE_REPL_NO_FEES = dict(hours=6, workers=2, rate=45, materials=1497.00,
                            overhead=20, drive=1.5, fuel=18, margin=20)
FURNACE_REPL_ONE = dict(hours=6, workers=1, rate=45, materials=1733.52,
                        overhead=20, drive=1.5, fuel=18, margin=20)


@example(FURNACE_REPL, "Like-for-like swap in Redmond", **FURNACE_REPL_JOB)
def _(r):
    return std_lines(r)


@example(FURNACE_REPL, "Same ticket without permit and disposal", **FURNACE_REPL_NO_FEES)
def _(r):
    return {
        "materials without fees": usd(r["materials"]),
        "overhead without fees": usd(r["overhead"]),
        "total cost without fees": usd(r["total_cost"]),
        "price without fees": usd(r["price"]),
    }


@example(FURNACE_REPL, "Same ticket with one worker", **FURNACE_REPL_ONE)
def _(r):
    return {
        "labor one worker": usd(r["labor"]),
        "drive labor one worker": usd(r["drive_labor"]),
        "price one worker": usd(r["price"]),
    }


def furnace_repl_derived():
    r = price_job(**FURNACE_REPL_JOB)
    no_fees = price_job(**FURNACE_REPL_NO_FEES)
    one = price_job(**FURNACE_REPL_ONE)
    fee_gap = r["price"] - no_fees["price"]
    worker_gap = r["price"] - one["price"]
    fees = cents(196.52) + cents(40)
    assert r["labor"] == 54000
    assert r["drive_labor"] == 13500
    assert r["materials"] == 173352
    assert r["direct"] == 240852
    assert r["overhead"] == 48170
    assert r["fuel"] == 1800
    assert r["total_cost"] == 290822
    assert r["price"] == 363528
    assert r["profit"] == 72706
    assert r["profit_per_labor_hour"] == 6059
    assert no_fees["materials"] == 149700
    assert no_fees["overhead"] == 43440
    assert no_fees["total_cost"] == 262440
    assert no_fees["price"] == 328050
    assert fee_gap == 35478
    assert one["labor"] == 27000
    assert one["drive_labor"] == 6750
    assert one["price"] == 312903
    assert worker_gap == 50625
    assert fees == 23652
    return {
        "suggested charge": usd(r["price"]),
        "net profit": usd(r["profit"]),
        "profit per labor hour": usd(r["profit_per_labor_hour"]),
        "without fees gap": usd(fee_gap),
        "without second worker gap": usd(worker_gap),
        "permit plus disposal": usd(fees),
    }


DERIVED[FURNACE_REPL] = furnace_repl_derived


# ---- how-to-price-toilet-installation.html --------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Material Markup is 0. Toilet, small parts, permit, and haul-away
# sit in Material Cost; on-site hours stay on their own line.
TOILET = "how-to-price-toilet-installation.html"
TOILET_JOB = dict(hours=2.5, workers=1, rate=60, materials=586.33,
                  overhead=20, drive=1.5, fuel=15, margin=25)
TOILET_CUSTOMER = dict(hours=2.5, workers=1, rate=60, materials=189.02,
                       overhead=20, drive=1.5, fuel=15, margin=25)
TOILET_NO_FLANGE = dict(hours=2.0, workers=1, rate=60, materials=581.20,
                        overhead=20, drive=1.5, fuel=15, margin=25)
TOILET_NO_DRIVE = dict(hours=2.5, workers=1, rate=60, materials=586.33,
                       overhead=20, drive=0, fuel=0, margin=25)
TOILET_SIMPLE = dict(hours=2.0, workers=1, rate=60, materials=451.20,
                     overhead=20, drive=0.75, fuel=7.50, margin=25)
TOILET_CHEAP = dict(hours=2.0, workers=1, rate=60, materials=253.89,
                    overhead=20, drive=0.75, fuel=7.50, margin=25)
TOILET_OT = dict(hours=2.5, workers=1, rate=67.50, materials=586.33,
                 overhead=20, drive=1.5, fuel=15, margin=25)


@example(TOILET, "One toilet in a Boston house", **TOILET_JOB)
def _(r):
    return std_lines(r)


@example(TOILET, "Customer already bought the toilet", **TOILET_CUSTOMER)
def _(r):
    return {
        "customer materials": usd(r["materials"]),
        "customer overhead": usd(r["overhead"]),
        "customer total cost": usd(r["total_cost"]),
        "customer price": usd(r["price"]),
        "customer profit": usd(r["profit"]),
        "customer profit per labor hour": usd(r["profit_per_labor_hour"]),
    }


@example(TOILET, "Same ticket without flange repair", **TOILET_NO_FLANGE)
def _(r):
    return {
        "no flange hours labor": usd(r["labor"]),
        "no flange materials": usd(r["materials"]),
        "no flange overhead": usd(r["overhead"]),
        "no flange total cost": usd(r["total_cost"]),
        "no flange price": usd(r["price"]),
    }


@example(TOILET, "Same ticket with drive and fuel at 0", **TOILET_NO_DRIVE)
def _(r):
    return {"price without drive": usd(r["price"])}


@example(TOILET, "Simple swap without permit, inspection, haul-away, flange", **TOILET_SIMPLE)
def _(r):
    return {"simple swap price": usd(r["price"])}


@example(TOILET, "Simple swap with a $200 toilet", **TOILET_CHEAP)
def _(r):
    return {"cheap toilet simple price": usd(r["price"])}


@example(TOILET, "Blended overtime rate", **TOILET_OT)
def _(r):
    return {"overtime price": usd(r["price"])}


def toilet_derived():
    r = price_job(**TOILET_JOB)
    customer = price_job(**TOILET_CUSTOMER)
    no_flange = price_job(**TOILET_NO_FLANGE)
    no_drive = price_job(**TOILET_NO_DRIVE)
    simple = price_job(**TOILET_SIMPLE)
    cheap = price_job(**TOILET_CHEAP)
    ot = price_job(**TOILET_OT)
    flange_gap = r["price"] - no_flange["price"]
    incomplete_profit = no_flange["price"] - r["total_cost"]
    trip_cost = r["drive_labor"] + rc(r["drive_labor"] * 20 / 100) + r["fuel"]
    trip_in_price = rc(trip_cost * 100 / 75)
    ot_rise = ot["price"] - r["price"]
    haul = rc((cents(105) + rc(cents(105) * 20 / 100)) * 100 / 75)
    seat = rc((cents(86.47) + rc(cents(86.47) * 20 / 100)) * 100 / 75)
    wage = rc((cents(4 * 15) + rc(cents(4 * 15) * 20 / 100)) * 100 / 75)
    insp = r["price"] - price_job(hours=2.5, workers=1, rate=60, materials=586.33,
                                  overhead=20, drive=0.75, fuel=7.50, margin=25)["price"]
    oneway = rc((cents(0.75 * 60) + rc(cents(0.75 * 60) * 20 / 100)) * 100 / 75)
    assert r["labor"] == 15000
    assert r["drive_labor"] == 9000
    assert r["materials"] == 58633
    assert r["direct"] == 82633
    assert r["overhead"] == 16527
    assert r["fuel"] == 1500
    assert r["total_cost"] == 100660
    assert r["price"] == 134213
    assert r["profit"] == 33553
    assert r["profit_per_labor_hour"] == 13421
    assert customer["materials"] == 18902
    assert customer["overhead"] == 8580
    assert customer["total_cost"] == 52982
    assert customer["price"] == 70643
    assert customer["profit"] == 17661
    assert customer["profit_per_labor_hour"] == 7064
    assert no_flange["labor"] == 12000
    assert no_flange["materials"] == 58120
    assert no_flange["overhead"] == 15824
    assert no_flange["total_cost"] == 96444
    assert no_flange["price"] == 128592
    assert flange_gap == 5621
    assert incomplete_profit == 27932
    assert no_drive["price"] == 117813
    assert trip_cost == 12300
    assert trip_in_price == 16400
    assert simple["price"] == 99592
    assert cheap["price"] == 68023
    assert ot["price"] == 139013
    assert ot_rise == 4800
    assert haul == 16800
    assert seat == 13835
    assert wage == 9600
    assert insp == 8200
    assert oneway == 7200
    return {
        "suggested charge": usd(r["price"]),
        "net profit": usd(r["profit"]),
        "profit per labor hour": usd(r["profit_per_labor_hour"]),
        "customer suggested charge": usd(customer["price"]),
        "customer net profit": usd(customer["profit"]),
        "no flange suggested charge": usd(no_flange["price"]),
        "no flange gap": usd(flange_gap),
        "incomplete flange profit": usd(incomplete_profit),
        "price without drive": usd(no_drive["price"]),
        "trip cost": usd(trip_cost),
        "trip in price": usd(trip_in_price),
        "simple swap price": usd(simple["price"]),
        "cheap toilet simple price": usd(cheap["price"]),
        "overtime price": usd(ot["price"]),
        "overtime rise": usd(ot_rise),
        "haul-away too low": usd(haul),
        "seat too high": usd(seat),
        "bare wage too low": usd(wage),
        "inspection trip too low": usd(insp),
        "one-way drives too low": usd(oneway),
    }


DERIVED[TOILET] = toilet_derived


# ---- how-to-price-a-snow-removal-contract.html ----------------------------
# Reuses the October 13, 2026 seasonal 20-visit ticket. A prepay cut is a
# price-side discount; the cost stack is unchanged. Fuel stays outside the
# overhead base. Material Markup is 0.
PREPAY = "how-to-price-a-snow-removal-contract.html"
PREPAY_SEASON = dict(hours=20, workers=1, rate=38, materials=400, overhead=20,
                     drive=5, fuel=360, margin=25)


@example(PREPAY, "Labeled example seasonal number (Oct 13 ticket)", **PREPAY_SEASON)
def _(r):
    return std_lines(r)


def prepay_derived():
    season = price_job(**PREPAY_SEASON)
    assert season["labor"] == 76000
    assert season["drive_labor"] == 19000
    assert season["materials"] == 40000
    assert season["direct"] == 135000
    assert season["overhead"] == 27000
    assert season["fuel"] == 36000
    assert season["total_cost"] == 198000
    assert season["price"] == 264000
    assert season["profit"] == 66000
    per_visit = season["total_cost"] // 20
    assert per_visit == 9900
    cut5 = js_round(season["price"] * 0.05)
    prepaid5 = season["price"] - cut5
    profit5 = prepaid5 - season["total_cost"]
    cut10 = js_round(season["price"] * 0.10)
    prepaid10 = season["price"] - cut10
    profit10 = prepaid10 - season["total_cost"]
    assert cut5 == 13200
    assert prepaid5 == 250800
    assert profit5 == 52800
    assert cut10 == 26400
    assert prepaid10 == 237600
    assert profit10 == 39600
    rerun_1667 = price_job(**{**PREPAY_SEASON, "margin": 16.67})
    rerun_2105 = price_job(**{**PREPAY_SEASON, "margin": 21.05})
    one_sixth = js_round(season["total_cost"] / (5 / 6))
    assert rerun_1667["price"] == 237610
    assert rerun_2105["price"] == 250792
    assert one_sixth == 237600
    cost25 = 25 * per_visit
    cost26 = 26 * per_visit
    cost24 = 24 * per_visit
    return {
        "per-visit cost": usd(per_visit),
        "5% discount": usd(cut5),
        "5% prepaid price": usd(prepaid5),
        "5% remaining profit": usd(profit5),
        "5% remaining margin": "{:.2f}%".format(profit5 / prepaid5 * 100),
        "5% profit given up": usd(season["profit"] - profit5),
        "10% discount": usd(cut10),
        "10% prepaid price": usd(prepaid10),
        "10% remaining profit": usd(profit10),
        "10% remaining margin": "{:.2f}%".format(profit10 / prepaid10 * 100),
        "10% profit given up": usd(season["profit"] - profit10),
        "full price break-even": "{:.2f} visits".format(season["price"] / per_visit),
        "5% cut break-even": "{:.2f} visits".format(prepaid5 / per_visit),
        "10% cut break-even": "{:.2f} visits".format(prepaid10 / per_visit),
        "5% cut, 25 visits cost": usd(cost25),
        "5% cut, 25 visits profit": usd(prepaid5 - cost25),
        "5% cut, 26 visits cost": usd(cost26),
        "5% cut, 26 visits profit": usd(prepaid5 - cost26),
        "10% cut, 24 visits cost": usd(cost24),
        "10% cut, 24 visits profit": usd(prepaid10 - cost24),
        "10% cut, 25 visits profit": usd(prepaid10 - cost25),
        "16.67% margin rerun price": usd(rerun_1667["price"]),
        "21.05% margin rerun price": usd(rerun_2105["price"]),
        "one-sixth prepaid price": usd(one_sixth),
        "ceiling cut": "{:.2f}%".format(season["profit"] / season["price"] * 100),
        "ceiling prepaid price": usd(season["total_cost"]),
    }


DERIVED[PREPAY] = prepay_derived


# ---- how-to-price-standby-generator-installation.html ---------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Material Markup is 0.
GEN = "how-to-price-standby-generator-installation.html"
GEN_JOB = dict(hours=8.0, workers=2, rate=48, materials=8000, overhead=20,
               drive=0.5, fuel=12, margin=25)


@example(GEN, "Daytime install on a mid-size unit", **GEN_JOB)
def _(r):
    return std_lines(r)


def gen_derived():
    r = price_job(**GEN_JOB)
    assert r["labor"] == 76800
    assert r["drive_labor"] == 4800
    assert r["materials"] == 800000
    assert r["direct"] == 881600
    assert r["overhead"] == 176320
    assert r["fuel"] == 1200
    assert r["total_cost"] == 1059120
    assert r["price"] == 1412160
    assert r["profit"] == 353040
    le_bros = cents(12500)
    wolf_24 = cents(17300)
    gap = wolf_24 - le_bros
    assert gap == 480000
    return {
        "shop package gap": usd0(gap),
        "example price": usd(r["price"]),
        "le bros 24 kW": usd0(le_bros),
        "wolf river 24 kW": usd0(wolf_24),
    }


DERIVED[GEN] = gen_derived


# ---- how-to-price-roof-heat-cable-installation.html -----------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Cable and clips sit in Material Cost; the circuit is a second
# quote with its own hours, rate, and materials.
CABLE = "how-to-price-roof-heat-cable-installation.html"
CABLE_LINE = dict(hours=3.0, workers=2, rate=48, materials=650, overhead=20,
                  drive=0.5, fuel=12, margin=25)
CABLE_CIRCUIT = dict(hours=2.0, workers=1, rate=55, materials=150, overhead=20,
                     drive=0, fuel=0, margin=25)


@example(CABLE, "Cable line, one-story eave", **CABLE_LINE)
def _(r):
    return std_lines(r)


@example(CABLE, "Circuit line, dedicated GFCI", **CABLE_CIRCUIT)
def _(r):
    out = std_lines(r)
    del out["fuel"]
    return out


def cable_derived():
    cable = price_job(**CABLE_LINE)
    circuit = price_job(**CABLE_CIRCUIT)
    ticket = cable["price"] + circuit["price"]
    ticket_cost = cable["total_cost"] + circuit["total_cost"]
    ticket_profit = cable["profit"] + circuit["profit"]
    per_foot = js_round(cable["price"] / 60)
    assert cable["labor"] == 28800
    assert cable["drive_labor"] == 4800
    assert cable["materials"] == 65000
    assert cable["direct"] == 98600
    assert cable["overhead"] == 19720
    assert cable["fuel"] == 1200
    assert cable["total_cost"] == 119520
    assert cable["price"] == 159360
    assert cable["profit"] == 39840
    assert circuit["labor"] == 11000
    assert circuit["drive_labor"] == 0
    assert circuit["materials"] == 15000
    assert circuit["direct"] == 26000
    assert circuit["overhead"] == 5200
    assert circuit["total_cost"] == 31200
    assert circuit["price"] == 41600
    assert circuit["profit"] == 10400
    assert ticket == 200960
    assert ticket_cost == 150720
    assert ticket_profit == 50240
    assert per_foot == 2656
    return {
        "ticket total": usd(ticket),
        "ticket cost": usd(ticket_cost),
        "ticket profit": usd(ticket_profit),
        "per foot of edge": usd(per_foot),
    }


DERIVED[CABLE] = cable_derived


# ---- how-to-price-cold-weather-concrete.html ------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor
# + materials. Blanket rental, accelerator, hot water, and winter service sit
# in Material Cost; cover and uncover hours sit in Estimated Hours.
COLD = "how-to-price-cold-weather-concrete.html"
COLD_JOB = dict(hours=3.0, workers=2, rate=48, materials=156, overhead=20,
                drive=0.5, fuel=12, margin=25)


@example(COLD, "Six-yard flatwork pour protection", **COLD_JOB)
def _(r):
    return std_lines(r)


def cold_derived():
    r = price_job(**COLD_JOB)
    blankets = cents(2 * 10 * 3)  # 2 blankets x $10.00/day x 3 days
    accel = cents(6 * 6)          # $6.00/yd x 6 yards
    hot = cents(5 * 6)            # $5.00/yd x 6 yards
    winter = cents(5 * 6)         # $5.00/yd x 6 yards
    mat = blankets + accel + hot + winter
    assert mat == 15600
    assert r["labor"] == 28800
    assert r["drive_labor"] == 4800
    assert r["materials"] == 15600
    assert r["direct"] == 49200
    assert r["overhead"] == 9840
    assert r["fuel"] == 1200
    assert r["total_cost"] == 60240
    assert r["price"] == 80320
    assert r["profit"] == 20080
    return {
        "blanket rental": usd(blankets),
        "accelerator": usd(accel),
        "hot water": usd(hot),
        "winter service": usd(winter),
        "material cost total": usd(mat),
    }


DERIVED[COLD] = cold_derived


# ---- how-to-price-sidewalk-snow-removal.html ------------------------------
# Fuel stays outside the overhead base. Overhead is a percent of labor + drive labor + materials.
WALK = "how-to-price-sidewalk-snow-removal.html"
WALK_STOREFRONT = dict(hours=1.0, workers=1, rate=34, materials=8, overhead=20,
                       drive=0.25, fuel=6, margin=25)
WALK_VISIT = dict(hours=0.2, workers=1, rate=34, materials=0, overhead=20,
                  drive=0.25, fuel=6, margin=25)
WALK_CLEARING = dict(hours=0.8, workers=1, rate=34, materials=0, overhead=20,
                     drive=0, fuel=0, margin=25)
WALK_MELT = dict(hours=0, workers=1, rate=34, materials=8, overhead=20,
                 drive=0, fuel=0, margin=25)
WALK_SHORT = dict(hours=0.33, workers=1, rate=34, materials=3, overhead=20,
                  drive=0.25, fuel=6, margin=25)
WALK_STORM = dict(hours=1.4, workers=2, rate=42, materials=18, overhead=25,
                  drive=0.5, fuel=14, margin=30)
WALK_MINIMUM = 4500  # assumed $45.00 per-visit minimum


@example(WALK, "Example 1, one storefront walk visit", **WALK_STOREFRONT)
def _(r):
    out = std_lines(r)
    out["margin earned"] = "{:.2f}%".format(r["margin_pct"])
    return out


@example(WALK, "Example 1, per-visit charge", **WALK_VISIT)
def _(r):
    return {
        "labor": usd(r["labor"]),
        "drive labor": usd(r["drive_labor"]),
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
    }


@example(WALK, "Example 1, walk clearing", **WALK_CLEARING)
def _(r):
    return {
        "labor": usd(r["labor"]),
        "overhead": usd(r["overhead"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
    }


@example(WALK, "Example 1, ice melt line", **WALK_MELT)
def _(r):
    return {
        "materials": usd(r["materials"]),
        "overhead": usd(r["overhead"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
    }


@example(WALK, "Example 2 Part A, short walk", **WALK_SHORT)
def _(r):
    out = std_lines(r)
    del out["profit"]
    return out


@example(WALK, "Example 2 Part B, storm-night second pass", **WALK_STORM)
def _(r):
    return std_lines(r)


def walk_derived():
    storefront = price_job(**WALK_STOREFRONT)
    visit = price_job(**WALK_VISIT)
    clearing = price_job(**WALK_CLEARING)
    melt = price_job(**WALK_MELT)
    short = price_job(**WALK_SHORT)
    storm = price_job(**WALK_STORM)
    assert storefront["labor"] == 3400
    assert storefront["drive_labor"] == 850
    assert storefront["materials"] == 800
    assert storefront["direct"] == 5050
    assert storefront["overhead"] == 1010
    assert storefront["fuel"] == 600
    assert storefront["total_cost"] == 6660
    assert storefront["price"] == 8880
    assert storefront["profit"] == 2220
    assert visit["labor"] == 680
    assert visit["drive_labor"] == 850
    assert visit["overhead"] == 306
    assert visit["total_cost"] == 2436
    assert visit["price"] == 3248
    assert clearing["labor"] == 2720
    assert clearing["overhead"] == 544
    assert clearing["total_cost"] == 3264
    assert clearing["price"] == 4352
    assert melt["materials"] == 800
    assert melt["overhead"] == 160
    assert melt["total_cost"] == 960
    assert melt["price"] == 1280
    assert visit["price"] + clearing["price"] + melt["price"] == storefront["price"]
    assert short["labor"] == 1122
    assert short["direct"] == 2272
    assert short["overhead"] == 454
    assert short["total_cost"] == 3326
    assert short["price"] == 4435
    assert storm["labor"] == 11760
    assert storm["drive_labor"] == 4200
    assert storm["materials"] == 1800
    assert storm["direct"] == 17760
    assert storm["overhead"] == 4440
    assert storm["fuel"] == 1400
    assert storm["total_cost"] == 23600
    assert storm["price"] == 33714
    assert storm["profit"] == 10114
    rounded_walk = 725  # $7.25 per 100 feet
    rounded_quote = visit["price"] + 6 * rounded_walk + melt["price"]
    min_profit = WALK_MINIMUM - short["total_cost"]
    drive_and_fuel = short["drive_labor"] + short["fuel"]
    return {
        "esticube 600 ft": usd(cents(600 * 0.55)),
        "three lines add back": usd(visit["price"] + clearing["price"] + melt["price"]),
        "per 100 feet": usd(js_round(clearing["price"] / 6)),
        "rounded walk 6 x $7.25": usd(6 * rounded_walk),
        "rounded quote": usd(rounded_quote),
        "minimum profit": usd(min_profit),
        "drive labor plus fuel": usd(drive_and_fuel),
        "margin earned": "{:.2f}%".format(storefront["margin_pct"]),
    }


DERIVED[WALK] = walk_derived


# ---- how-to-price-furnace-repair.html -------------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
# The dispatch/service call fee is quoted as a separate line and is not in the calculator.
NOHEAT = "how-to-price-furnace-repair.html"
NOHEAT_NIGHT = dict(hours=1.5, workers=1, rate=72, materials=42, overhead=20,
                    drive=0.5, fuel=12, margin=25)
NOHEAT_RETURN = dict(hours=1.0, workers=1, rate=48, materials=185, overhead=20,
                     drive=0.5, fuel=12, margin=25)
NOHEAT_FEE = 22500  # assumed $225.00 dispatch fee, outside the calculator


@example(NOHEAT, "Example 1, after-hours igniter on the truck", **NOHEAT_NIGHT)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    out["margin earned"] = "{:.2f}%".format(r["margin_pct"])
    return out


@example(NOHEAT, "Example 2, daytime return for a control board", **NOHEAT_RETURN)
def _(r):
    out = std_lines(r)
    out["material markup"] = usd(0)
    out["margin earned"] = "{:.2f}%".format(r["margin_pct"])
    return out


def noheat_derived():
    night = price_job(**NOHEAT_NIGHT)
    ret = price_job(**NOHEAT_RETURN)
    assert night["labor"] == 10800
    assert night["drive_labor"] == 3600
    assert night["materials"] == 4200
    assert night["direct"] == 18600
    assert night["overhead"] == 3720
    assert night["fuel"] == 1200
    assert night["total_cost"] == 23520
    assert night["price"] == 31360
    assert night["profit"] == 7840
    assert ret["labor"] == 4800
    assert ret["drive_labor"] == 2400
    assert ret["materials"] == 18500
    assert ret["direct"] == 25700
    assert ret["overhead"] == 5140
    assert ret["fuel"] == 1200
    assert ret["total_cost"] == 32040
    assert ret["price"] == 42720
    assert ret["profit"] == 10680
    return {
        "dispatch fee": usd(NOHEAT_FEE),
        "quoted total": usd(night["price"] + NOHEAT_FEE),
        "margin earned": "{:.2f}%".format(night["margin_pct"]),
    }


DERIVED[NOHEAT] = noheat_derived


# ---- how-to-raise-your-rates-for-2027.html --------------------------------
# Fuel stays outside the overhead base. Overhead is 20% of labor + drive labor + materials.
# Material Markup is 0. The 2027 raise is the new price minus the 2026 price.
RATES = "how-to-raise-your-rates-for-2027.html"
RATES_2026 = dict(hours=6, workers=2, rate=40, materials=850, overhead=20,
                  drive=1.0, fuel=30, margin=25)
RATES_2027 = dict(hours=6, workers=2, rate=41.60, materials=901, overhead=20,
                  drive=1.0, fuel=32, margin=25)
RATES_WA_2026 = dict(hours=4, workers=1, rate=59.41, materials=120, overhead=20,
                     drive=0.5, fuel=15, margin=25)
RATES_WA_2027 = dict(hours=4, workers=1, rate=60.91, materials=120, overhead=20,
                     drive=0.5, fuel=15, margin=25)


def rates_lines(r, direct=True):
    out = std_lines(r)
    if not direct:
        del out["direct"]
    return out


@example(RATES, "Example 1, typical 2026 job", **RATES_2026)
def _(r):
    return rates_lines(r)


@example(RATES, "Example 1, same job rerun for 2027", **RATES_2027)
def _(r):
    return rates_lines(r)


@example(RATES, "Example 2, Washington mixed crew 2026", **RATES_WA_2026)
def _(r):
    return rates_lines(r, direct=False)


@example(RATES, "Example 2, Washington mixed crew 2027", **RATES_WA_2027)
def _(r):
    return rates_lines(r, direct=False)


def rates_derived():
    old = price_job(**RATES_2026)
    new = price_job(**RATES_2027)
    wa_old = price_job(**RATES_WA_2026)
    wa_new = price_job(**RATES_WA_2027)
    helper_2026 = cents(17.13 * 1.25)
    helper_2027 = cents(17.73 * 1.25)
    raise_c = new["price"] - old["price"]
    honor = old["price"] - new["total_cost"]
    price3 = old["price"] * 103 // 100
    profit3 = price3 - new["total_cost"]
    wa_honor = wa_old["price"] - wa_new["total_cost"]
    assert old["labor"] == 48000
    assert old["drive_labor"] == 8000
    assert old["materials"] == 85000
    assert old["direct"] == 141000
    assert old["overhead"] == 28200
    assert old["fuel"] == 3000
    assert old["total_cost"] == 172200
    assert old["price"] == 229600
    assert old["profit"] == 57400
    assert new["labor"] == 49920
    assert new["drive_labor"] == 8320
    assert new["materials"] == 90100
    assert new["direct"] == 148340
    assert new["overhead"] == 29668
    assert new["fuel"] == 3200
    assert new["total_cost"] == 181208
    assert new["price"] == 241611
    assert new["profit"] == 60403
    assert wa_old["labor"] == 23764
    assert wa_old["drive_labor"] == 2971
    assert wa_old["overhead"] == 7747
    assert wa_old["total_cost"] == 47982
    assert wa_old["price"] == 63976
    assert wa_old["profit"] == 15994
    assert wa_new["labor"] == 24364
    assert wa_new["drive_labor"] == 3046
    assert wa_new["overhead"] == 7882
    assert wa_new["total_cost"] == 48792
    assert wa_new["price"] == 65056
    assert wa_new["profit"] == 16264
    assert helper_2026 == 2141
    assert helper_2027 == 2216
    assert price3 == 236488
    return {
        "raise": usd(raise_c),
        "raise percent": "{:.1f} percent".format(raise_c / old["price"] * 100),
        "honor-old profit": usd(honor),
        "honor-old margin": "{:.1f} percent".format(honor / old["price"] * 100),
        "3 percent raise price": usd(price3),
        "3 percent raise profit": usd(profit3),
        "3 percent raise margin": "{:.1f} percent".format(profit3 / price3 * 100),
        "helper loaded 2026": usd(helper_2026),
        "helper loaded 2027": usd(helper_2027),
        "helper loaded increase": usd(helper_2027 - helper_2026),
        "combined rate 2026": usd(helper_2026 + cents(38)),
        "combined rate 2027": usd(helper_2027 + cents(38.75)),
        "washington raise": usd(wa_new["price"] - wa_old["price"]),
        "washington honor-old profit": usd(wa_honor),
        "washington honor-old margin": "{:.1f} percent".format(wa_honor / wa_old["price"] * 100),
    }


DERIVED[RATES] = rates_derived


# ---- snow-removal-contract-vs-per-push.html -------------------------------
SNOW = "snow-removal-contract-vs-per-push.html"
SNOW_BASE = dict(hours=1, workers=1, rate=38, materials=20, overhead=20, drive=0.25, fuel=18, margin=25)
SNOW_SEASON = dict(hours=20, workers=1, rate=38, materials=400, overhead=20, drive=5, fuel=360, margin=25)
SNOW_STRESS = dict(hours=1, workers=1, rate=38, materials=30, overhead=20, drive=0.25, fuel=27, margin=25)


@example(SNOW, "Example 1, single push", **SNOW_BASE)
def _(r):
    return std_lines(r)


@example(SNOW, "Example 2, seasonal 20 visits", **SNOW_SEASON)
def _(r):
    return std_lines(r)


@example(SNOW, "Stress test, salt and fuel up by half", **SNOW_STRESS)
def _(r):
    return {
        "labor": usd(r["labor"]),
        "drive labor": usd(r["drive_labor"]),
        "materials": usd(r["materials"]),
        "direct": usd(r["direct"]),
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price at 25%": usd(r["price"]),
    }


def snow_derived():
    push = price_job(**SNOW_BASE)
    season = price_job(**SNOW_SEASON)
    stress = price_job(**SNOW_STRESS)
    assert push["total_cost"] == 9900
    assert push["price"] == 13200
    v12 = 12 * push["total_cost"]
    v26 = 26 * push["total_cost"]
    v28 = 28 * push["total_cost"]
    cap_rev = season["price"] + 4 * push["price"]
    cap_profit = cap_rev - v28
    at_cost_price = push["price"] + (stress["materials"] - push["materials"]) + (stress["fuel"] - push["fuel"])
    at_cost_profit = at_cost_price - stress["total_cost"]
    return {
        "per acre": usd(js_round(season["price"] / 0.5)),
        "breakeven visits": "{:.2f} visits".format(season["price"] / push["total_cost"]),
        "12-visit cost": usd(v12),
        "12-visit profit": usd(season["price"] - v12),
        "26-visit cost": usd(v26),
        "26-visit profit": usd(season["price"] - v26),
        "28-visit cost": usd(v28),
        "28-visit profit": usd(season["price"] - v28),
        "12 per-push revenue": usd(12 * push["price"]),
        "12 seasonal minus per-push": usd(season["price"] - 12 * push["price"]),
        "28 per-push revenue": usd(28 * push["price"]),
        "implied visit count": usd(season["price"]) + " / " + usd(push["price"]) + " = 20",
        "cap revenue at 28": usd(cap_rev),
        "cap profit at 28": usd(cap_profit),
        "stress profit at signed price": usd(push["price"] - stress["total_cost"]),
        "stress seasonal cost": usd(20 * stress["total_cost"]),
        "stress seasonal profit": usd(season["price"] - 20 * stress["total_cost"]),
        "at-cost pass-through price": usd(at_cost_price),
        "at-cost pass-through profit": usd(at_cost_profit),
        "full-margin recovery price": usd(js_round(stress["total_cost"] * 100 / 75)),
        "late 5% step": usd(js_round(season["price"] * 0.05)),
        "late 10% step": usd(js_round(season["price"] * 0.10)),
        "late 5% price": usd(season["price"] + js_round(season["price"] * 0.05)),
        "late 10% price": usd(season["price"] + js_round(season["price"] * 0.10)),
        "fuel surcharge 10%": usd(js_round(push["fuel"] * 0.10)),
    }


DERIVED[SNOW] = snow_derived


# ---- how-to-price-furnace-tune-up.html ------------------------------------
# Fuel stays outside the overhead base: overhead is 25% of labor + drive labor + materials.
FURNACE = "how-to-price-furnace-tune-up.html"
FURNACE_VISIT = dict(workers=1, rate=48, materials=5.65, overhead=25, drive=0.5, fuel=8.71, margin=20)


def furnace_lines(r, profit=False):
    out = {
        "labor": usd(r["labor"]),
        "drive labor": usd(r["drive_labor"]),
        "materials": usd(r["materials"]),
        "direct": usd(r["direct"]),
        "overhead": usd(r["overhead"]),
        "fuel": usd(r["fuel"]),
        "total cost": usd(r["total_cost"]),
        "price": usd(r["price"]),
    }
    if profit:
        out["profit"] = usd(r["profit"])
    return out


@example(FURNACE, "Example A", hours=1.0, **FURNACE_VISIT)
def _(r):
    return furnace_lines(r)


@example(FURNACE, "Example B", hours=1.5, **FURNACE_VISIT)
def _(r):
    return furnace_lines(r, profit=True)


@example(FURNACE, "B plus condensing", hours=1.75, **FURNACE_VISIT)
def _(r):
    return furnace_lines(r)


@example(FURNACE, "Example C", hours=1.5, workers=1, rate=48, materials=5.65,
         overhead=25, drive=1.0, fuel=17.42, margin=20)
def _(r):
    return furnace_lines(r)


@example(FURNACE, "Example B at the BLS wage", hours=1.5, workers=1, rate=29.33,
         materials=5.65, overhead=25, drive=0.5, fuel=8.71, margin=20)
def _(r):
    return {"labor": usd(r["labor"]), "drive labor": usd(r["drive_labor"]),
            "direct": usd(r["direct"]), "overhead": usd(r["overhead"]),
            "total cost": usd(r["total_cost"])}


@example(FURNACE, "Example F, flame sensor", hours=0.25, workers=1, rate=48,
         materials=13.48, overhead=25, drive=0, fuel=0, margin=20)
def _(r):
    return furnace_lines(r)


@example(FURNACE, "Condensate pump, margin only", hours=0, workers=1, rate=48,
         materials=73.44, overhead=25, drive=0, fuel=0, margin=20)
def _(r):
    return {"materials": usd(r["materials"]), "overhead": usd(r["overhead"]),
            "total cost": usd(r["total_cost"]), "price": usd(r["price"]),
            "profit": usd(r["profit"])}


def furnace_derived():
    base = price_job(hours=0, workers=1, rate=48, materials=73.44, overhead=25,
                     drive=0, fuel=0, margin=20)
    markup = rc(base["materials"] * 20 / 100)
    return {
        "pump markup dollars": usd(markup),
        "pump price with 20% markup": usd(base["price"] + markup),
    }


DERIVED[FURNACE] = furnace_derived



# Strings from the old engine that must not appear in any post in scope.
POSTS = [
    "how-to-use-the-job-profit-calculator.html",
    "how-to-price-leaf-cleanup.html",
    "how-to-price-sprinkler-blowouts.html",
    SNOW,
    "how-to-price-a-contractor-job.html",
    "hvac-component-swap-vs-changeout.html",
    "after-hours-rate-for-contractors.html",
    "callback-reserve-for-contractors.html",
    "should-contractors-waive-diagnostic-fee.html",
    "change-order-premium-for-contractors.html",
    "how-to-calculate-contractor-hourly-rate.html",
    "self-employment-tax-for-contractors.html",
    "how-to-write-contractor-estimate.html",
    "contractor-overhead-percentage.html",
    HVAC_PAGE,
    PLUMBER_PAGE,
    MARGINS,
    MARKUP,
    "how-long-is-a-contractor-quote-good-for.html",
    "contractor-job-profitability.html",
    FURNACE,
    PPI,
    DIESEL,
    LIGHTS,
    SALT,
    FROST,
    PLOW,
    BURST,
    TARP,
    ICE,
    SEC179,
    WH,
    HEAT,
    FURNACE_REPL,
    TOILET,
    PREPAY,
    GEN,
    CABLE,
    COLD,
    WALK,
    NOHEAT,
    RATES,
]
STALE_EVERYWHERE = [
    "SE + State Tax", "SE Tax (on costs)", "State Tax (on costs)", "SE Tax Rate",
    "Overhead &amp; Burden", "Overhead & Burden", "Effective $/hr", "effective $/hr", "20.3%",
    # PR #47 removed the field. Optional Material Markup is back, added after margin.
    # These are the old UI labels that must not return.
    "0% markup", "markup (not added)", "reported in dollars",
    "reported only", "markup box", "Rate: $26", "$26 an hour",
    # Unsourced figures replaced with sourced ones (Pulse sourcing check, Oct 2026).
    "1,000–1,600", "1,200–1,400 hours", "$80–$130/hr", "between $75 and $150 per hour",
    "$15–$20 extra per additional assembly", "$50,000+", "earning enough to make it worthwhile",
    "between 1,000 and 1,500 hours", "1,400–1,600", "800–1,000", "realistic starting point",
    "the realistic number is 1,200",
    # Final QA (Hank, Oct 2 2026): Idaho is not a flat 5.3%; first $4,811 is taxed at 0%.
    "flat 5.3%", "5.3% flat", "Idaho 5.3%",
]
# Approved copy names the optional Material Markup field on these four pages.
_MATERIAL_MARKUP_FIELD = {"Material Markup", "Material markup"}
STALE_EXEMPT = {
    MARKUP: _MATERIAL_MARKUP_FIELD,
    HVAC_PAGE: _MATERIAL_MARKUP_FIELD,
    PLUMBER_PAGE: _MATERIAL_MARKUP_FIELD,
    MARGINS: _MATERIAL_MARKUP_FIELD,
    PPI: _MATERIAL_MARKUP_FIELD,
    DIESEL: _MATERIAL_MARKUP_FIELD,
    LIGHTS: _MATERIAL_MARKUP_FIELD,
    SALT: _MATERIAL_MARKUP_FIELD,
    FROST: _MATERIAL_MARKUP_FIELD,
    PLOW: _MATERIAL_MARKUP_FIELD,
    BURST: _MATERIAL_MARKUP_FIELD,
    TARP: _MATERIAL_MARKUP_FIELD,
    ICE: _MATERIAL_MARKUP_FIELD,
    SEC179: _MATERIAL_MARKUP_FIELD,
    WH: _MATERIAL_MARKUP_FIELD,
    HEAT: _MATERIAL_MARKUP_FIELD,
    FURNACE_REPL: _MATERIAL_MARKUP_FIELD,
    TOILET: _MATERIAL_MARKUP_FIELD,
    PREPAY: _MATERIAL_MARKUP_FIELD,
    GEN: _MATERIAL_MARKUP_FIELD,
    CABLE: _MATERIAL_MARKUP_FIELD,
    COLD: _MATERIAL_MARKUP_FIELD,
    WALK: _MATERIAL_MARKUP_FIELD,
    NOHEAT: _MATERIAL_MARKUP_FIELD,
    RATES: _MATERIAL_MARKUP_FIELD,
    SNOW: _MATERIAL_MARKUP_FIELD,
}
# Old example figures that must be gone after the rerun.
STALE = {
    LEAF: ["$322.55", "$258.04", "$402.25", "$93.98", "$452.25", "$417.29", "$152.25",
           "$456.76", "$39.85", "$264.66", "$214.50"],
    SPRINK: ["$98.16", "$123.84", "$134.47", "$61.84", "$75.23", "$127.86", "$84.93",
             "$153.98", "$117.61", "$484.35", "$387.48", "$79.79", "$177.95", "$3.21",
             "the Workers field", "$53.51", "fully amortized"],
    HVAC: ["$5,548.50", "$2,800 marked-up", "Tax % fields", "$1,530"],
    AFTER: ["~$263", "~$183", "This matches two separate runs"],
    CALLBACK: ["$3,200", "19.3%", "19.5%", "$469", "14.7%", "18.6%", "Gross margin", "of revenue)",
               "it has to raise the price"],
    DIAG: ["$845", "$678", "$129", "$1,010", "$1,043", "$878", "$713", "21.8%", "32.9%",
           "19.8%", "$96.00", "$227", "15 min each way", "$137.25", "$27.75", "16.8%", "$756.40",
           "$1,163.69", "$998.69", "$361.14", "$196.14", "$279.14", "$407.29", "$231.80",
           "$31.80", "32.3%", "20.6%", "27.0%", "27.4%", "about 29%", "only profitable hour",
           "only profitable line", "In this article's example, the suggested charge is $281.54",
           "sits $18.00 below"],
    CO: ["$185.80", "$1,352.05", "$1,733", "$1,428", "$1,113.60", "$157.50", "$305",
         "$90 / hr", "$95 / hr", "overhead dilution", "charge-out rate to",
         '<span class="calc-val">0.75 hrs</span>'],
    HOURLY: ["$11,016", "5.8%", "$4,176", "$107,992", "$108,000", "$77.14", "$77/hr",
             "rate you should be quoting for your direct labor", "Self-employment and state income tax",
             "typically 15–30% above your cost", "$3,816", "$106,789", "$107,000", "$76.43",
             "$91.72", "about $92", "$92 as the labor rate", "Federal income tax (est.)",
             "$8,000–$12,000", "22% federal bracket", "$75 – $150", "$80 – $130", "$85 – $150",
             "Roofer", "General Contractor", "Carpenter (finish)", "Flooring Installer", "Painter",
             "Landscaper</td>", "$55 – $90", "rough illustrations",
             "$5,891", "$102,425", "$103,000", "$73.57", "$88.28",
             "$3,561", "$101,164", "$102,000", "$72.86", "$87.43"],
    SETAX: ["$14,600", "$57,889", "$7,788", "$2,362", "$23,209", "$54,791", "29.8%", "5.8%",
            "2024", "$160,000–$170,000", "full tax burden", "gross payments", "Enter your SE tax rate",
            "price it into every job", "$4,134", "$22,273", "$55,727", "$55,700", "28.6%",
            "71 cents", "about $71", "$0.71", "$714", "$357",
            "$7,118", "$22,018", "$55,982", "28.2%", "$718", "$359",
            "$3,879", "$20,065", "$57,935", "25.7%", "$743", "$371", "$0.74"],
    ESTIMATE: ["and tax rates"],
    OVERHEAD: ["before profit and taxes", "(labor + materials) on every job", "5–8 percentage points",
               "5–8 points", "Studies of trade contractor", "3–5 points", "a healthy range is"],
    QUOTE: ["Material markup (35%)", "$1,566 marked up", "+$29", "three to four times larger",
            "$168 of margin", "about 55% of total job cost", "Keep the same markup"],
    PROFIT: ["Taxes set aside on this job"],
    "how-to-use-the-job-profit-calculator.html": [
        "very top of the calculator", "Adjust them once", "stored anywhere", "stored on a server",
        "Revisit your default inputs", "settings and defaults are dialed in"],
    JOB: ["$1,933.28", "$1,546.62", "$386.66", "$208.12", "$812.50", "$85/hr", "$25,500"],
    SNOW: ["$102.60", "$136.80", "$34.20", "$85.50", "$17.10", "$1,710.00", "$342.00",
           "$2,052.00", "$2,736.00", "$684.00", "$5,472.00", "$1,231.20", "$1,504.80",
           "$2,667.60", "$68.40", "$2,872.80", "$1,641.60", "$1,094.40", "$3,830.40",
           "$3,283.20", "$410.40", "$125.40", "$11.40", "$8.33%", "$2,508.00", "$228.00",
           "$155.80", "$30.40", "$19.51%", "$167.20", "$3,009.60", "$273.60"],
    # Pulse sourcing check, Oct 3 2026: contradicted or unsourced wording on these pages.
    HVAC_PAGE: [
        "$65–$120", "$35–$55", "~30% net", "25–40% net", "highest-margin", "15–22% are typical",
        "$85 to $175", "$125 to $250", "25–50% above", "$95 to $150", "below $95", "$95–$150",
        "$250 – $425", "$280 – $395", "$265 – $395", "$175 – $250", "$325 – $550", "$550 – $850",
        "$600 – $950", "$450 – $750", "$150 – $275", "$250 – $375", "$650 – $1,100+",
        "$500 – $1,200", "$375 – $750", "$375 – $900", "$750 – $1,500", "$1,000 – $2,100",
        "$4,370", "$6,225", "$2,700", "$1,350", "10 hrs × $110", "$240</td>", "$480", "$270",
        "marked up 30–50%", "Mark up equipment", "marked up significantly", "5–10 years",
        "Most HVAC businesses establish", "manufactured in the U.S. can no longer",
        "taxes already in the number", "$75–$175", "prices have increased substantially",
        "Rough benchmarks for residential installation labor",
        "manufactured or imported in the U.S. from January 1, 2025",
        "current market rate",
        "Comfort Time</a> (Whittier",
        "$200 to $675",
        "$100 to $325"],
    PLUMBER_PAGE: [
        "between $75 and $150", "$100–$200", "$75–$150", "taxes already in the quote",
        "overhead, drive, and tax", "no material run, and no tax", "command higher margins",
        "this page doesn't quote one"],
    MARGINS: [
        "18% – 28%", "18% – 25%", "15% – 25%", "12% – 20%", "15% – 22%", "8% – 15%",
        "20% – 30%", "14% – 22%", "12% – 22%", "10% – 18%", "10% – 16%", "12% – 18%",
        "Service / Repair Work", "should be the floor", "Margins below 15%",
        "under more pressure in 2026", "18–28%", "20–25% net", "have higher margins than drywall",
        "28–32%", "15–30% above your cost", "your tax rates", "12–18 months", "18 months ago",
        "estimates based on industry data", "overhead, and taxes through the calculator",
        "almost certainly underpricing",
        "7.9% to 8.4%",
        "7.6% to 8.4%",
        "4.8% to 6.0%",
        "tax year 2022",
        "22co51ccr.xlsx",
        "plumbing and HVAC at 4.8%"],
    MARKUP: [
        "15–30% markup on materials is standard", "20–35%", "20–30%", "15–25%", "15–20%",
        "25–35%", "typically 10–15%", "set your markup percentage", "uses markup on cost",
        "Markup and profit margin are separate things in the calculator",
        "material cost and markup percentage", "passing materials through at cost",
        "72% average", "every source we found runs higher", "about 15% to 20% on bid work"],
}
# Approved estimate copy names the optional Material Markup field.
STALE_ALLOW = {
    ESTIMATE: ["Material Markup"],
    JOB: ["Material Markup"],
    DIAG: ["Material Markup"],
    SNOW: ["Material Markup"],
    PLOW: ["0% markup"],
    # The related card says "20% markup", which contains the old label "0% markup".
    # The pump example says "markup at 0", not that label.
    FURNACE: ["0% markup"],
}
# #52 defines STALE_EXEMPT and page_path; they are not on this branch yet.
if 'STALE_EXEMPT' not in globals():
    STALE_EXEMPT = {}

# Files that are not full engine posts. Check only these strings (not STALE_EVERYWHERE).
EXTRA_STALE = {
    os.path.join(ROOT, "index.html"): ["Mark up plants 25–35%"],
    os.path.join(BLOG, "index.html"): ["15–30% material markup is standard"],
    os.path.join(BLOG, MARKUPVM): ["type 25% into a markup field", "Two fields, two jobs"],
}


def main():
    summary = "--summary" in sys.argv[1:]
    missing = 0
    current_post = None
    ordered = []
    for post in POSTS:
        ordered += [e for e in EXAMPLES if e[0] == post]
        if post in DERIVED:
            ordered.append((post, "Derived figures", None, DERIVED[post]))
    for post, name, inputs, fn in ordered:
        path = page_path(post) if 'page_path' in globals() else os.path.join(BLOG, post)
        html = open(path, encoding="utf-8").read()
        if post != current_post:
            print("=" * 72)
            print(post)
            print("=" * 72)
            current_post = post
        if inputs is None:
            figures = fn()
            print("\n  {}".format(name))
        else:
            r = price_job(**inputs)
            figures = fn(r)
            print("\n  {}".format(name))
            print("    inputs: " + ", ".join("{}={}".format(k, v) for k, v in inputs.items()))
            print("    labor {}  drive labor {}  materials {}  direct {}  overhead {}  fuel {}".format(
                usd(r["labor"]), usd(r["drive_labor"]), usd(r["materials"]), usd(r["direct"]),
                usd(r["overhead"]), usd(r["fuel"])))
            print("    total cost {}  price {}  profit {}  margin {:.1f}%  set-aside {}".format(
                usd(r["total_cost"]), usd(r["price"]), usd(r["profit"]), r["margin_pct"],
                usd(r["set_aside"])))
        found = 0
        for label, text in figures.items():
            ok = text in html
            if ok:
                found += 1
            else:
                missing += 1
            if not summary or not ok:
                print("    [{}] {:<38} {}".format("ok" if ok else "MISSING", label, text))
        if summary:
            print("    {}/{} figures found in post".format(found, len(figures)))
    print()
    print("=" * 72)
    print("Stale strings from the old engine")
    print("=" * 72)
    stale_found = 0
    for post in POSTS:
        html = open(page_path(post) if 'page_path' in globals() else os.path.join(BLOG, post), encoding="utf-8").read()
        allow = set(STALE_EXEMPT.get(post, ())) | set(STALE_ALLOW.get(post, []))
        hits = [t for t in STALE_EVERYWHERE + STALE.get(post, []) if t in html and t not in allow]
        stale_found += len(hits)
        print("  [{}] {}{}".format("ok" if not hits else "STALE", post,
                                    "" if not hits else ": " + ", ".join(hits)))
    for path, strings in EXTRA_STALE.items():
        html = open(path, encoding="utf-8").read()
        hits = [t for t in strings if t in html]
        stale_found += len(hits)
        label = os.path.relpath(path, ROOT)
        print("  [{}] {}{}".format("ok" if not hits else "STALE", label,
                                    "" if not hits else ": " + ", ".join(hits)))
    print()
    missing += stale_found
    if missing:
        print("FAIL: {} problem(s): missing figures or stale strings.".format(missing))
        return 1
    print("PASS: every figure appears in its post and no stale strings remain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
