#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Финансовая модель Silver Song Flowers для проверки стратегии ×5.
Данные: факт выручки по месяцам янв-окт 2026 (кассы), доли затрат из «карты прибыли».
Горизонт: декабрь 2026 — ноябрь 2027 (12 месяцев).
Каждый из 10 сценариев: 12 месяцев P&L + денежный поток + 3 000 Монте-Карло.
Все допущения — в strategiya-5x.md.
"""
import json
import math
import random
from statistics import mean

A = 2_771_964            # средняя выручка/мес, факт янв-окт 2026
BASE_PROFIT = 288_000    # средняя прибыль/мес, факт янв-окт 2026
TARGET_5X = BASE_PROFIT * 5
TARGET_3X = BASE_PROFIT * 3

MONTHS = ["дек", "янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя"]
RAW_SEAS = [1.25, 0.78, 0.98, 2.02, 0.80, 1.10, 0.74, 0.84, 0.98, 0.88, 0.89, 1.00]
SEAS = [x / (sum(RAW_SEAS) / 12) for x in RAW_SEAS]

START_CASH = 500_000
MIN_CASH = 300_000
TAX_RATE = 0.08
OTHER_RATE = 0.01
START_COGS = 0.50
WC_RATE = 0.12


def growth_path(end, curve=0.95):
    return [1 + (end - 1) * (i / 11) ** curve for i in range(12)]


def k(x):
    """Тысячи рублей."""
    return x * 1000


SCENARIOS = {
    "control": {
        "name": "1. Контроль: ничего не меняем",
        "growth": [1.0] * 12,
        "cogs_end": 0.500,
        "salary": [k(568)] * 12,
        "rent": [k(280)] * 12,
        "mkt": [0.002] * 12,
        "invest": [0] * 12,
        "prob": 0.00,
    },
    "plan": {
        "name": "2. План ×5 (база)",
        "growth": growth_path(2.05),
        "cogs_end": 0.415,
        "salary": [k(568), k(568), k(658), k(658), k(748), k(748), k(808), k(808), k(858), k(858), k(858), k(858)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.020, 0.020, 0.025, 0.025, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030],
        "invest": [108_000] * 6 + [0] * 6,
        "prob": 0.25,
    },
    "optimistic": {
        "name": "3. Оптимистичный (всё сработало)",
        "growth": growth_path(2.20),
        "cogs_end": 0.408,
        "salary": [k(568), k(568), k(690), k(690), k(775), k(775), k(838), k(838), k(900), k(900), k(900), k(900)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.025, 0.025, 0.030, 0.030, 0.032, 0.032, 0.032, 0.032, 0.032, 0.032, 0.032, 0.032],
        "invest": [116_000] * 6 + [0] * 6,
        "prob": 0.07,
    },
    "weak": {
        "name": "4. Слабое исполнение (половина рычагов)",
        "growth": growth_path(1.60),
        "cogs_end": 0.445,
        "salary": [k(568)] * 4 + [k(650)] * 8,
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.015, 0.015, 0.020, 0.020, 0.020, 0.020, 0.020, 0.020, 0.020, 0.020, 0.020, 0.020],
        "invest": [66_000] * 6 + [0] * 6,
        "prob": 0.20,
    },
    "march_fail": {
        "name": "5. 8 Марта провалено (−30% к плану)",
        "growth": growth_path(2.05),
        "march_factor": 0.70,
        "cogs_end": 0.415,
        "salary": [k(568), k(568), k(658), k(658), k(748), k(748), k(808), k(808), k(858), k(858), k(858), k(858)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.020, 0.020, 0.025, 0.025, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030],
        "invest": [108_000] * 6 + [0] * 6,
        "prob": 0.08,
    },
    "cost_shock": {
        "name": "6. Закупка +4 п.п., аренда и зарплата +10%",
        "growth": growth_path(2.05),
        "cogs_end": 0.455,
        "salary": [k(625), k(625), k(724), k(724), k(823), k(823), k(889), k(889), k(944), k(944), k(944), k(944)],
        "rent": [k(308)] * 12,
        "mkt": [0.020, 0.020, 0.025, 0.025, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030],
        "invest": [108_000] * 6 + [0] * 6,
        "prob": 0.10,
    },
    "online_fail": {
        "name": "7. Онлайн не пошёл (4% вместо 18%)",
        "growth": growth_path(1.75),
        "cogs_end": 0.435,
        "salary": [k(568), k(568), k(658), k(658), k(748), k(748), k(808), k(808), k(858), k(858), k(858), k(858)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.025, 0.025, 0.030, 0.030, 0.035, 0.035, 0.035, 0.035, 0.035, 0.035, 0.035, 0.035],
        "invest": [108_000] * 6 + [0] * 6,
        "extra_cost": {6: 300_000},
        "prob": 0.09,
    },
    "b2b": {
        "name": "8. B2B выстрелил, но с отсрочкой 60 дней",
        "growth": growth_path(2.05),
        "cogs_end": 0.415,
        "salary": [k(568), k(568), k(658), k(658), k(748), k(748), k(868), k(868), k(918), k(918), k(918), k(918)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.020, 0.020, 0.025, 0.025, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030, 0.030],
        "invest": [108_000] * 6 + [0] * 6,
        "receivables_share": 0.25,
        "bad_debt": 0.02,
        "prob": 0.08,
    },
    "capacity": {
        "name": "9. Не хватило флористов (потолок 4,95 млн)",
        "growth": growth_path(1.82),
        "cogs_end": 0.430,
        "salary": [k(568), k(568), k(680), k(680), k(780), k(780), k(860), k(860), k(950), k(950), k(950), k(950)],
        "rent": [k(280)] * 6 + [k(294)] * 6,
        "mkt": [0.020, 0.020, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025, 0.025],
        "invest": [108_000] * 6 + [0] * 6,
        "revenue_cap": 4_950_000,
        "prob": 0.07,
    },
    "crisis": {
        "name": "10. Комбинированный кризис",
        "growth": growth_path(0.95),
        "cogs_end": 0.520,
        "salary": [k(625)] * 12,
        "rent": [k(308)] * 12,
        "mkt": [0.008] * 12,
        "invest": [0] * 12,
        "prob": 0.06,
    },
}


def cogs_path(end, months=12, start=START_COGS):
    return [start - (start - end) * min(1.0, i / 8.0) for i in range(months)]


def run(sc, rev_noise=1.0, cogs_noise=0.0, salary_noise=1.0, mkt_noise=1.0,
        invest_noise=1.0, march_noise=1.0, detail=False):
    rows = []
    cash = START_CASH
    wc_prev = WC_RATE * A
    b2b_annual = 0.0
    for i, m in enumerate(MONTHS):
        rev = A * SEAS[i] * sc["growth"][i] * rev_noise
        if i == 2:
            rev *= 1 + (march_noise - 1) * 0.5
        if i == 3:
            rev *= march_noise * sc.get("march_factor", 1.0)
        if "revenue_cap" in sc:
            rev = min(rev, sc["revenue_cap"])
        c = cogs_path(sc["cogs_end"] + cogs_noise)[i]
        salary = sc["salary"][i] * salary_noise
        rent = sc["rent"][i]
        mkt = rev * sc["mkt"][i] * mkt_noise
        invest = sc["invest"][i] * invest_noise
        extra = sc.get("extra_cost", {}).get(i + 1, 0)
        profit = rev - rev * c - salary - rent - mkt - rev * TAX_RATE - rev * OTHER_RATE - invest - extra
        if "receivables_share" in sc:
            b2b_annual += rev * sc["receivables_share"]
        wc = WC_RATE * rev
        dwc = wc - wc_prev
        wc_prev = wc
        cash += profit - dwc
        rows.append({"month": m, "revenue": rev, "profit": profit, "cash": cash, "cogs": rev * c})
    if "receivables_share" in sc:
        cash -= b2b_annual / 12 * 2
        rows[-1]["profit"] -= b2b_annual * sc.get("bad_debt", 0)
        rows[-1]["cash"] = cash
    if detail:
        return rows
    m12 = rows[-1]["profit"]
    annual = sum(r["profit"] for r in rows)
    min_cash = min(r["cash"] for r in rows)
    return {"m12_profit": m12, "annual_profit": annual, "min_cash": min_cash,
            "m12_revenue": rows[-1]["revenue"], "annual_revenue": sum(r["revenue"] for r in rows)}


def mc(sc, n=3000, seed=42):
    rnd = random.Random(seed)
    res = []
    for _ in range(n):
        rev_noise = max(0.7, min(1.3, rnd.gauss(1.0, 0.06)))
        month_noise = max(0.85, min(1.15, rnd.gauss(1.0, 0.025)))
        cogs_noise = rnd.gauss(0.0, 0.010)
        salary_noise = max(0.9, min(1.15, rnd.gauss(1.0, 0.03)))
        mkt_noise = max(0.7, min(1.3, rnd.gauss(1.0, 0.15)))
        invest_noise = max(0.8, min(1.3, rnd.gauss(1.0, 0.15)))
        march_noise = max(0.75, min(1.25, rnd.gauss(1.0, 0.10)))
        res.append(run(sc, rev_noise * month_noise, cogs_noise, salary_noise,
                       mkt_noise, invest_noise, march_noise))
    return res


def pct(vals, q):
    vals = sorted(vals)
    kk = (len(vals) - 1) * q
    f, c = math.floor(kk), math.ceil(kk)
    if f == c:
        return vals[int(kk)]
    return vals[f] * (c - kk) + vals[c] * (kk - f)


def main():
    print("Сезонность (нормированная):", [round(x, 3) for x in SEAS])
    print(f"База: выручка {A:,.0f} ₽/мес, прибыль {BASE_PROFIT:,.0f} ₽/мес, цель 5× = {TARGET_5X:,.0f} ₽".replace(",", " "))

    results = {}
    for key, sc in SCENARIOS.items():
        base = run(sc)
        sims = mc(sc)
        p3 = sum(1 for r in sims if r["m12_profit"] >= TARGET_3X) / len(sims)
        p5 = sum(1 for r in sims if r["m12_profit"] >= TARGET_5X) / len(sims)
        pcash = sum(1 for r in sims if r["min_cash"] < MIN_CASH) / len(sims)
        m12_vals = [r["m12_profit"] for r in sims]
        results[key] = {
            "name": sc["name"], "prob": sc["prob"],
            "base_m12_profit": base["m12_profit"], "base_m12_revenue": base["m12_revenue"],
            "base_annual_profit": base["annual_profit"], "base_min_cash": base["min_cash"],
            "mean_m12": mean(m12_vals), "p10": pct(m12_vals, 0.10),
            "p50": pct(m12_vals, 0.50), "p90": pct(m12_vals, 0.90),
            "p3": p3, "p5": p5, "pcash": pcash,
        }

    print("\n=== 10 ПРОВЕРОК ===")
    print(f"{'Сценарий':40} {'P':>4} {'Выр.12':>8} {'Приб.12':>8} {'×':>4} {'Год':>8} {'P10':>8} {'P90':>8} {'P(3×)':>5} {'P(5×)':>5} {'Cash<':>5}")
    for r in results.values():
        print(f"{r['name'][:40]:40} {r['prob']:4.0%} {r['base_m12_revenue']/1e6:8.2f} "
              f"{r['base_m12_profit']/1e6:8.2f} {r['base_m12_profit']/BASE_PROFIT:4.1f} {r['base_annual_profit']/1e6:8.2f} "
              f"{r['p10']/1e6:8.2f} {r['p90']/1e6:8.2f} {r['p3']:5.0%} {r['p5']:5.0%} {r['pcash']:5.0%}")

    total_p = sum(r["prob"] for r in results.values())
    exp_profit = sum(r["prob"] * r["mean_m12"] for r in results.values()) / total_p
    p5 = sum(r["prob"] * r["p5"] for r in results.values()) / total_p
    p3 = sum(r["prob"] * r["p3"] for r in results.values()) / total_p
    pcash = sum(r["prob"] * r["pcash"] for r in results.values()) / total_p
    print(f"\nВзвешенно: E[прибыль 12] = {exp_profit:,.0f} ₽ ({exp_profit/BASE_PROFIT:.1f}×), "
          f"P(3×)={p3:.0%}, P(5×)={p5:.0%}, P(касса<300 тыс.)={pcash:.0%}".replace(",", " "))

    # Сравнение моделей
    models = {
        "A. Только розница": (1.15, 0.440, 0.015, 0, 250_000, 0),
        "B. Онлайн-витрина": (1.45, 0.450, 0.030, 80_000, 450_000, 0),
        "C. B2B-упор": (1.55, 0.450, 0.025, 140_000, 450_000, 0),
        "D. Гибрид (план ×5)": (2.05, 0.415, 0.030, 290_000, 650_000, 0),
        "D+. Гибрид + подписка/события": (2.20, 0.405, 0.032, 330_000, 700_000, 0),
        "E. Четвёртая точка": (1.70, 0.440, 0.025, 250_000, 3_000_000, 120_000),
    }
    print("\n=== СРАВНЕНИЕ МОДЕЛЕЙ ===")
    for name, (end, cogs, mkt, sal_add, inv, rent_add) in models.items():
        sc = {
            "name": name, "growth": growth_path(end), "cogs_end": cogs,
            "salary": [k(568) + (sal_add if i >= 4 else 0) for i in range(12)],
            "rent": [k(280) + (rent_add if i >= 4 else 0) for i in range(12)],
            "mkt": [mkt] * 12, "invest": [inv / 6] * 6 + [0] * 6, "prob": 0,
        }
        b = run(sc)
        sims = mc(sc, n=1500)
        p5m = sum(1 for r in sims if r["m12_profit"] >= TARGET_5X) / len(sims)
        pc = sum(1 for r in sims if r["min_cash"] < MIN_CASH) / len(sims)
        print(f"{name:36} выр.12 {b['m12_revenue']/1e6:5.2f} млн  приб.12 {b['m12_profit']/1e6:5.2f} млн  "
              f"×{b['m12_profit']/BASE_PROFIT:4.1f}  P(5×) {p5m:4.0%}  cash<300 {pc:4.0%}")


    print("\n=== ЧУВСТВИТЕЛЬНОСТЬ (план ×5, 12-й месяц) ===")
    base_plan = run(SCENARIOS["plan"])
    base_annual = base_plan["annual_profit"]
    variants = [
        ("Выручка −10%", dict(rev_noise=0.90)),
        ("Выручка +10%", dict(rev_noise=1.10)),
        ("Себестоимость +2 п.п.", dict(cogs_noise=0.02)),
        ("Себестоимость −2 п.п.", dict(cogs_noise=-0.02)),
        ("Зарплата +10%", dict(salary_noise=1.10)),
        ("Зарплата −10%", dict(salary_noise=0.90)),
        ("Маркетинг +50%", dict(mkt_noise=1.50)),
        ("Маркетинг −50%", dict(mkt_noise=0.50)),
        ("Март −30%", dict(march_noise=0.70)),
    ]
    for label, kw in variants:
        r = run(SCENARIOS["plan"], **kw)
        print(f"{label:24} прибыль 12: {r['m12_profit']/1e6:6.2f} млн (Δ {(r['m12_profit']-base_plan['m12_profit'])/1000:+7.0f} тыс.)  "
              f"год: {r['annual_profit']/1e6:6.2f} млн (Δ {(r['annual_profit']-base_annual)/1000:+7.0f} тыс.)")

    print("\n=== ТОЧКА БЕЗУБЫТОЧНОСТИ НА 12-Й МЕСЯЦ ===")
    for key in ["control", "plan", "optimistic", "cost_shock", "crisis"]:
        sc = SCENARIOS[key]
        i = 11
        c = cogs_path(sc["cogs_end"])[i]
        fixed = sc["salary"][i] + sc["rent"][i]
        contrib = 1 - c - TAX_RATE - OTHER_RATE - sc["mkt"][i]
        be = fixed / contrib if contrib > 0 else float("inf")
        rev = A * SEAS[i] * sc["growth"][i]
        print(f"{sc['name'][:40]:40} выручка {rev/1e6:5.2f} млн  безубыток {be/1e6:5.2f} млн  запас {1-be/rev:6.0%}")

    with open("proverka-10-scenariev.json", "w", encoding="utf-8") as f:
        json.dump({"results": results,
                   "weighted": {"exp_profit": exp_profit, "p3": p3, "p5": p5, "pcash": pcash}},
                  f, ensure_ascii=False, indent=2)

    with open("proverka-10-scenariev.csv", "w", encoding="utf-8") as f:
        f.write("scenario;prob;revenue_m12;profit_m12;multiple;p10;p50;p90;p3;p5;p_cash_below\n")
        for r in results.values():
            f.write(f"{r['name']};{r['prob']:.2f};{r['base_m12_revenue']:.0f};{r['base_m12_profit']:.0f};"
                    f"{r['base_m12_profit']/BASE_PROFIT:.2f};{r['p10']:.0f};{r['p50']:.0f};{r['p90']:.0f};"
                    f"{r['p3']:.3f};{r['p5']:.3f};{r['pcash']:.3f}\n")


if __name__ == "__main__":
    main()
