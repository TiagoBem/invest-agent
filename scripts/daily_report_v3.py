#!/usr/bin/env python3
"""Daily report v3 — OPT-IN prototype (t18u, D-097). NOT wired into scripts/daily_routine.sh or agent/daily before 28 Oct.

Concise, actionable, pt-PT: 'Tiago, hoje a minha atenção vai para X, Y e Z', each with what the signal is, why it should
work, what OUR tests say (evidence grade), who disagrees, a probability/range, a € amount for the SIMULATED portfolio
(half-Kelly on a shrunk edge, -20 % drawdown brake, D-093/D-096) and an exit/review rule; then a review of open paper
positions; a one-line-per-asset board of competing theories; new experiment results; facts/estimates/opinions.
Never says 'certain'. When nothing passes the evidence bar it says so and only proposes small exploratory paper positions.

Usage: daily_report_v3.py [--notional 10000] [--apply-ledger] [--no-alpaca] [--out reports/daily_v3/<date>.md]
  --apply-ledger writes the proposed paper entries/exits/marks to studies/paper/ledger.jsonl (hash-chained).
  Section 7 is a READ-ONLY snapshot of the Alpaca PAPER account (agent/broker/report_section.py; GET only); --no-alpaca skips it.

Fix 2026-10-22 (blocking, D-105): from day 2 on, assets already held in the paper portfolio are no longer re-entered
(the generator used to append a second '<today>-SPY' etc. entry every day, doubling exposure). Held assets are shown as
'já em carteira → manter'; sizing changes happen only at the monthly review. Section 3 now shows the EUR marks."""
import argparse, json, math, re, sys
from datetime import date, datetime
from pathlib import Path
from statistics import NormalDist
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from agent.paper import sizing as SZ
from agent.paper.ledger import PaperLedger
from agent.views import build as VB, buyback_screen as BB, market_data as MD, perspectives as PV

LIS = ZoneInfo("Europe/Lisbon")
BANNED = re.compile(r"\b(certo|certa|garantid[oa]s?|sem risco|de certeza|infalível)\b", re.I)
WHY = {  # one-line theory explanations (teaching), pt-PT
    "momentum": "o que subiu nos últimos 12 meses tende a continuar a subir alguns meses (investidores reagem devagar à informação)",
    "trend": "estar acima da média de 10 meses indica tendência de subida; regra simples que historicamente evitou parte das grandes quedas",
    "reversal": "movimentos fortes num mês tendem a corrigir parcialmente no seguinte (excesso de reação de curto prazo)",
    "sentiment": "quando a volatilidade recente dispara acima do normal, o medo costuma estar exagerado (contrário)",
    "flows": "se os especuladores estão a aumentar posições, o fluxo de compra pode continuar no curto prazo",
    "crowding": "quando todos já estão posicionados do mesmo lado, sobra pouco comprador (contrário)",
    "macro": "o ciclo (emprego, inflação) favorece certos ativos: crescimento ajuda ações, abrandamento ajuda obrigações",
    "carry": "ativos que pagam mais juro ou rendimento compensam quem os detém, se o preço não se mexer",
    "value": "comprar barato face ao rendimento real tende a compensar a longo prazo",
    "fundamentals": "empresas a surpreender nas receitas costumam continuar a ser revistas em alta",
}
LONGABLE = set(MD.ETFS) | set(MD.CRYPTO)


def pct(x, n=1):
    return "n/d" if x is None else f"{100 * x:+.{n}f}%"


def eur(x):
    return f"€{x:,.0f}".replace(",", " ")


def eur2(x):
    return f"€{x:,.2f}".replace(",", " ")


def load_px1():
    p = ROOT / "reports/study_PX1_2026-10-21.json"
    return json.loads(p.read_text()) if p.exists() else None


def load_ev3m():
    """H-EV3M evidence (PX1-A1 + red team) if both reports exist and the hypothesis passed both."""
    a, r = ROOT / "reports/study_PX1A1_2026-10-21.json", ROOT / "reports/redteam_PX1A1_EV3M_2026-10-21.json"
    if not (a.exists() and r.exists()):
        return None
    t = next((x for x in json.loads(a.read_text())["trials"] if x["hypothesis_id"] == "H-EV3M" and x["config"].get("quantile") == 10), None)
    rt = json.loads(r.read_text()).get("q10", {})
    if not t or t["verdict_dev"] != "SUPPORTED-in-dev" or not rt.get("survives"):
        return None
    return {"ann": t["base"]["ann"], "t": t["base"]["nw_t"], "rw_p": t["romano_wolf"]["p_adj"], "pop_adj_ann": rt["pop_adj_ann"],
            "pop_adj_t": rt["pop_adj_t"], "size_adj_ann": rt["size_adj_ann"], "perm_p": rt["perm_p"], "per_year": rt["per_year_pop_adj_ann"]}


def fx_eur_per_usd():
    eur, _ = MD.ecb_eurusd()
    d, usd_per_eur = eur[-1]
    return 1 / usd_per_eur, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notional", type=float, default=10000.0)
    ap.add_argument("--apply-ledger", action="store_true")
    ap.add_argument("--ledger", default=str(ROOT / "studies/paper/ledger.jsonl"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-alpaca", action="store_true", help="skip the read-only Alpaca paper-account section")
    a = ap.parse_args()
    now = datetime.now(LIS)
    today = now.date().isoformat()
    assets, meta = VB.board()
    verdicts = PV.registry_status()
    led = PaperLedger(Path(a.ledger))
    st = led.state()
    fx, fx_d = fx_eur_per_usd()
    nav = st["equity_eur"] if st["open"] else a.notional
    dd = st["drawdown"] if st["open"] else 0.0

    # ---------- candidates ----------
    validated = []   # grade A/B with a returns test (none today unless PX1 produced SUPPORTED-in-dev at asset level)
    cands = []
    for s, x in assets.items():
        c = x["consensus"]
        if s not in LONGABLE or c["score"] is None or x["vol"] is None:
            continue
        stale = x["last"][0] < (meta["iex_latest_day"] or "") if s in MD.ETFS else False
        if c["score"] > 0.15 and c["bulls"] > c["bears"] and not stale:
            mu = SZ.exploratory_edge(c["score"], x["vol"])
            sz = SZ.size(mu, x["vol"], "exploratory", dd)
            cands.append((c["score"], s, x, mu, sz))
    cands.sort(key=lambda t: -t[0])
    top = cands[:3]
    w = SZ.scale_exploratory({s: sz["weight"] for _, s, _, _, sz in top})

    ev = load_ev3m()
    held_basket = any(p["asset"] == "BASKET:H-EV3M" for p in st["positions"].values())
    scr = BB.screen() if ev else None
    L = []
    L.append(f"# Tiago, hoje ({now:%d/%m/%Y}) — relatório v3 (protótipo · carteira **simulada**)")
    L.append("")
    L.append(f"*Dados:* ações/ETF IEX {meta['iex_latest_day']} (T+1, cache) · cripto Binance {meta['crypto_latest'].get('BTCUSDT')} · "
             f"BCE {meta['ecb_latest']} · Tesouro EUA {meta['macro'].get('asof_treasury')} · COT {meta['cot_latest']} (publicado à sexta) · "
             f"BLS {meta['macro'].get('asof_bls')}. Nada é em tempo real."
             + (f" Sem análise de preço (meses em falta no cache): {', '.join(meta['price_gaps'])}." if meta.get("price_gaps") else ""))
    L.append("")
    L.append("## 1. Veredicto")
    if not validated and ev:
        L.append("**Nenhum candidato passou ainda o teste final** (dados 2024-10..2026-09 guardados e por abrir). O mais próximo é o "
                 "**cabaz de recompras** (passou o teste de desenvolvimento e o red team): proponho-o com tamanho limitado. "
                 f"O resto são **posições exploratórias pequenas** (máx. {SZ.CAPS['exploratory']:.0%} cada, {SZ.EXPLORATORY_TOTAL:.0%} no total); a maior parte fica em liquidez.")
    elif not validated:
        L.append("**Nenhum candidato passou a fasquia de evidência** (sinal de retorno validado fora da amostra e depois de custos). "
                 f"Por isso, a carteira simulada fica sobretudo em liquidez e só proponho **posições exploratórias pequenas** "
                 f"(máx. {SZ.CAPS['exploratory']:.0%} cada, {SZ.EXPLORATORY_TOTAL:.0%} no total) para aprendermos com resultados reais.")
    if dd <= SZ.BRAKE_DD:
        L.append(f"**Travão de perdas ativo** (queda de {pct(dd)} desde o máximo).")
    L.append("")
    nm = ([f"**recompras de ações (cabaz)**"] if ev else []) + [f"**{x['name']} ({s})**" for _, s, x, _, _ in top]
    names = (", ".join(nm[:-1]) + " e " + nm[-1]) if len(nm) > 1 else (nm[0] if nm else "nenhum ativo")
    L.append(f"## 2. Tiago, hoje a minha atenção vai para {names}")
    entries = []
    _n = date.fromisoformat(today).replace(day=28) + __import__("datetime").timedelta(days=4)
    review_day = (_n - __import__("datetime").timedelta(days=_n.day)).isoformat()   # last day of this month
    # ---------- strongest internal candidate: buyback basket (dev-supported, holdout closed) ----------
    if ev:
        spy_vol = assets.get("SPY", {}).get("vol") or 0.18
        mu = 0.5 * ev["pop_adj_ann"]
        sz = SZ.size(mu, spy_vol, "dev_supported", dd)
        amt = nav * sz["weight"]
        hb = next((p for p in st["positions"].values() if p["asset"] == "BASKET:H-EV3M"), None)
        head = (f"já em carteira desde {hb['decision_date']} ({eur(hb['eur_amount'])}) → **manter**, sem compra nova (alvo de hoje {sz['weight']:.1%}; "
                "ajusto só na revisão mensal)") if hb else f"sugestão: **{eur(amt)}** ({sz['weight']:.1%})"
        L.append(f"### Recompras de ações: cabaz de {len(scr['members'])} empresas americanas — {head} · "
                 "grau: **B− (passou o teste de desenvolvimento e o red team; teste final por abrir)**")
        L.append(f"- **O sinal:** empresas que, no último relatório anual (10-K na SEC), gastaram em recompra de ações ≥ {scr['threshold']:.1%} dos seus ativos "
                 f"(10% mais intensas de {scr['with_signal']} empresas elegíveis em {scr['day']}). Maiores: "
                 + ", ".join(m["symbol"] for m in scr["members"][:8]) + ".")
        L.append("- **Porque deveria funcionar:** a gestão sabe mais do que o mercado; recomprar muito é um sinal de que acha a ação barata, "
                 "e o mercado reage devagar (Ikenberry, Lakonishok e Vermaelen, 1995).")
        L.append(f"- **O que dizem os nossos testes:** 2017–2024, preços IEX, pré-registado: {pct(ev['ann'])}/ano acima da média das ações, "
                 f"líquido de custos (t={ev['t']:.1f}; corrigido para comparações múltiplas, p={ev['rw_p']:.3f}). Red team: {pct(ev['size_adj_ann'])}/ano contra empresas do mesmo tamanho, "
                 f"{pct(ev['pop_adj_ann'])}/ano contra empresas com dados de recompras (t={ev['pop_adj_t']:.1f}); placebo aleatório p={ev['perm_p']:.3f}. "
                 f"Anos fracos: 2016 e 2024. **Os dados de 2024-10 a 2026-09 continuam fechados**: só tu podes autorizar abri-los.")
        L.append("- **Quem discorda:** parte deste efeito pode ser o prémio de 'qualidade/rentabilidade' (não temos dados licenciados para separar); "
                 "o efeito é conhecido há 30 anos e pode ter encolhido; usamos preços sem dividendos.")
        L.append(f"- **[E] Próximo mês:** vantagem esperada ≈ {pct(mu / 12, 2)} sobre o mercado (metade da estimativa histórica); "
                 "o cabaz sobe e desce sobretudo com o mercado.")
        L.append(f"- **Tamanho:** meio-Kelly daria {sz['half_kelly']:.0%}; " + ("; ".join(sz["notes"]) or "sem limites ativos") + ".")
        L.append("- **Rever/sair se:** rebalancear no fim de cada mês; sair se o teste final (holdout) falhar. Para dinheiro real seria um ETF UCITS de "
                 "recompras/qualidade ou ações individuais, nunca 200+ ordens.")
        L.append("")
        if not held_basket and amt > 0:
            entries.append({"position_id": f"{today}-BASKET-EV3M", "asset": "BASKET:H-EV3M", "side": "long", "qty": amt / (100 * fx),
                            "price": 100.0, "price_ccy": "USD", "fx_eur": fx, "eur_amount": amt, "date": scr["day"], "decision_date": today,
                            "price_source": "IEX HIST last regular-session trades; EW basket index = 100 at entry", "fx_source": f"ECB reference rate {fx_d}",
                            "thesis": "H-EV3M buyback top decile (PX1-A1 SUPPORTED-in-dev, red team survived, holdout closed)", "grade": "B-",
                            "label": "dev_supported", "sizing": {"mu_ann": mu, "vol_ann": spy_vol, **sz},
                            "review_rule": "rebalance monthly; exit if the H-EV3M holdout fails",
                            "members": [{"symbol": m["symbol"], "cik": m["cik"], "price": m["price"]} for m in scr["members"]]})

    held = {p["asset"]: p for p in st["positions"].values()}
    for score, s, x, mu, sz in top:
        wt = w[s]
        amt = nav * wt
        hp = held.get(s)
        vol_m = x["vol"] / math.sqrt(12)
        mu_m = mu / 12
        p_up = NormalDist().cdf(mu_m / vol_m) if vol_m else 0.5
        lo, hi = mu_m + NormalDist().inv_cdf(0.1) * vol_m, mu_m + NormalDist().inv_cdf(0.9) * vol_m
        c = x["consensus"]
        bull = [k for k, v in x["views"].items() if v[0] is not None and v[0] > 0.15]
        bear = [k for k, v in x["views"].items() if v[0] is not None and v[0] < -0.15]
        lead = max(bull, key=lambda k: x["views"][k][0])
        ucits = MD.ETFS.get(s, (None, None, None))[2]
        head = (f"já em carteira desde {hp['decision_date']} ({eur(hp['eur_amount'])}) → **manter**, sem compra nova (alvo de hoje {wt:.1%})"
                if hp else f"sugestão: **{eur(amt)}** ({wt:.1%} da carteira simulada)")
        L.append(f"### {x['name']} ({s}) — {head} · grau: **exploratório, não validado**")
        L.append(f"- **O sinal:** {c['bulls']} de {c['n']} perspetivas a favor, {c['bears']} contra (consenso {c['score']:+.2f}). "
                 f"A mais forte: {PV.NAMES_PT[lead]} — {x['views'][lead][1]}.")
        L.append(f"- **Porque deveria funcionar:** {WHY[lead]}.")
        L.append(f"- **O que dizem os nossos testes:** {x['evidence'][lead]}. Por isso trato isto como hipótese, não como facto.")
        if bear:
            L.append(f"- **Quem discorda:** " + "; ".join(f"{PV.NAMES_PT[k]} ({x['views'][k][1]})" for k in bear[:2]) + ".")
        coin = " (na prática, moeda ao ar)" if abs(p_up - 0.5) < 0.03 else ""
        L.append(f"- **[E] Próximo mês:** probabilidade de subir ≈ {p_up:.0%}{coin}; intervalo de 80% entre {pct(lo)} e {pct(hi)} "
                 f"(volatilidade histórica; a vantagem estimada é pequena e não validada).")
        L.append(f"- **Tamanho:** meio-Kelly daria {sz['half_kelly']:.0%}; " + ("; ".join(sz["notes"]) or "sem limites ativos") + ".")
        L.append(f"- **Rever/sair se:** o preço fechar abaixo da média de 10 meses num fim de mês; revisão a {review_day}."
                 + (f" Para dinheiro real usarias o equivalente UCITS ({ucits}), não o ETF dos EUA." if ucits else ""))
        L.append("")
        if hp:
            continue
        last_d, last_p = x["last"]
        px_ccy = "USD"
        fxv = fx
        entries.append({"position_id": f"{today}-{s}", "asset": s, "side": "long", "qty": amt / (last_p * fxv), "price": last_p,
                        "price_ccy": px_ccy, "fx_eur": fxv, "eur_amount": amt, "date": last_d, "decision_date": today,
                        "price_source": "IEX HIST last regular-session trade" if s in MD.ETFS else "Binance Vision daily close (UTC)",
                        "fx_source": f"ECB reference rate {fx_d}", "thesis": f"consensus {c['score']:+.2f}; lead {lead}", "grade": "exploratory",
                        "label": "exploratory", "prob_up_1m": p_up, "range80_1m": [lo, hi],
                        "sizing": {"mu_ann": mu, "vol_ann": x["vol"], **sz, "final_weight": wt},
                        "review_rule": "exit if close < 10-month SMA at a month-end; review monthly"})
    if not top:
        L.append("Nenhum ativo tem hoje maioria de perspetivas a favor sem dados desatualizados. **Fico em liquidez** (é uma decisão, não uma falha).")
        L.append("")

    # ---------- previous positions ----------
    L.append("## 3. Posições anteriores")
    exits = []
    basket_px = {}
    if not st["positions"]:
        L.append("Ainda não há posições anteriores: a carteira simulada abre hoje com " + eur(nav) + ".")
    else:
        rows, eq_now = [], st["cash_eur"]
        for pid, p in st["positions"].items():
            if p["asset"].startswith("BASKET:"):
                bv = BB.basket_value(p.get("members", []))
                basket_px[p["asset"]] = bv["index"]
                v = p["qty"] * bv["index"] * fx; eq_now += v
                rows.append(f"- Cabaz {p['asset'][7:]}: {pct(bv['index'] / 100 - 1)} em USD desde a entrada (preços de {bv['day']}); "
                            f"marcação {eur2(v)} ({v - p['eur_amount']:+.2f} €); {bv['missing']} nomes sem preço. Hipótese continua de pé → **manter** (rebalanceio no fim do mês).")
                continue
            x = assets.get(p["asset"])
            if not x:
                eq_now += p["last_eur_value"]
                rows.append(f"- {p['asset']}: sem preço hoje (mantenho a última marcação, {eur(p['last_eur_value'])}).")
                continue
            cur_d, cur = x["last"]; ret = cur / p["price"] - 1
            v = p["qty"] * cur * fx; eq_now += v
            trend_ok = x["views"].get("trend", (1,))[0] > 0
            call = "manter" if trend_ok else "sair"
            rows.append(f"- {p['asset']}: {pct(ret)} em USD desde a entrada ({p['price']:.2f} → {cur:.2f}, preço de {cur_d}); marcação {eur2(v)} "
                        f"({v - p['eur_amount']:+.2f} €). Tendência {'intacta' if trend_ok else 'quebrada'} → **{call}**.")
            if not trend_ok:
                exits.append((pid, x["last"]))
        peak = max(st["peak_eur"], eq_now)
        spy0 = next((m["benchmark_eur"] for m in st["marks"] if m.get("benchmark_eur")), None)
        spy_now = (assets["SPY"]["last"][1] * fx) if "SPY" in assets else None
        bench = f"; S&P 500 em euros no mesmo período {pct(spy_now / spy0 - 1, 2)}" if spy0 and spy_now else ""
        L.append(f"**{st['open']['portfolio_id']}** (marcação de {today}, BCE {fx_d}): {eur2(eq_now)} ({pct(eq_now / st['open']['notional_eur'] - 1, 2)} desde a abertura "
                 f"com {eur(st['open']['notional_eur'])}){bench}; liquidez {eur2(st['cash_eur'])}; queda desde o máximo {pct(eq_now / peak - 1, 2)}. "
                 "Valores em euros incluem o efeito do câmbio.")
        L.extend(rows)
    L.append("")

    # ---------- board ----------
    L.append("## 4. Quadro de perspetivas (teorias concorrentes)")
    L.append("| Ativo | Consenso | A favor / contra | Mais otimista | Mais pessimista |")
    L.append("|---|---|---|---|---|")
    for s, x in sorted(assets.items(), key=lambda t: -(t[1]["consensus"]["score"] or -9)):
        c = x["consensus"]
        if c["score"] is None:
            continue
        stale = " (preço antigo)" if (s in MD.ETFS and x["last"][0] < (meta["iex_latest_day"] or "")) else ""
        L.append(f"| {x['name']} ({s}){stale} | {c['score']:+.2f} | {c['bulls']} / {c['bears']} | {PV.NAMES_PT[c['most_bull']]} | {PV.NAMES_PT[c['most_bear']]} |")
    L.append("")
    L.append("Nos nossos próprios testes pré-registados, **momentum, carry, tendência e sinais COT foram rejeitados** em FX, obrigações e índices; "
             "por isso nenhuma destas perspetivas, sozinha, justifica dinheiro real.")
    L.append("")

    # ---------- experiments ----------
    px1 = load_px1()
    L.append("## 5. Experiências novas (pré-registadas, só dados 2017–2024-09)")
    if px1:
        sup = [r for r in px1["trials"] if r["verdict_dev"].startswith("SUPPORTED")]
        L.append(f"- Ações com preços gratuitos IEX (plano PX1, 16 testes): passou só **recompras**; falharam compras de insiders, avisos de atraso (NT), "
                 f"emissão de ações, surpresa de receitas, momentum e reversão. Um bug de sobrevivência foi corrigido (A1) e recompras continua a passar.")
    px2 = ROOT / "reports/study_PX2_2026-10-21.json"
    if px2.exists():
        t2 = json.loads(px2.read_text())["trials"]
        nsup = sum(r["verdict_dev"].startswith("SUPPORTED") for r in t2)
        L.append(f"- Regras de tendência (plano PX2, 9 testes: bitcoin, ether, 10 ETF): {nsup} passaram. Sair abaixo da média reduziu as quedas máximas "
                 "mas **não aumentou o retorno** face a simplesmente manter.")
    L.append("")

    # ---------- F/E/O ----------
    m = meta["macro"]
    L.append("## 6. Factos · estimativas · opiniões")
    L.append(f"- [F] Tesouro EUA 10 anos {m.get('y10', 0) * 100:.2f}%, 3 meses {m.get('y3m', 0) * 100:.2f}% ({m.get('asof_treasury')}); "
             f"inflação EUA {pct(m.get('cpi_yoy'))} a/a, core {pct(m.get('core_yoy'))} ({m.get('asof_bls')}); EUR/USD {1 / fx:.4f} (BCE {fx_d}).")
    if meta.get("sur_breadth"):
        sb = meta["sur_breadth"]
        L.append(f"- [F] {sb['share_positive']:.0%} de {sb['n']} empresas americanas com surpresa de receita positiva nos últimos 90 dias (SEC).")
    L.append("- [E] Probabilidades e intervalos acima vêm da volatilidade histórica com uma vantagem pequena e encolhida; não são previsões validadas.")
    L.append("- [O] O meu juízo: sem sinal validado, o maior risco é sobre-apostar. Primeiro provar, depois aumentar.")
    if not a.no_alpaca:
        from agent.broker import guard as BG, report_section as RS
        L.append("")
        L.extend(RS.section_pt(start_equity=RS.start_equity_from_ledger(), kill=BG.kill_active(), heading="## 7."))
    text = "\n".join(L) + "\n"
    assert not BANNED.search(text), BANNED.search(text)

    out = Path(a.out) if a.out else ROOT / f"reports/daily_v3/{today}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    if a.apply_ledger:
        if not st["open"]:
            led.open("PAPER-v3-001", a.notional, {"sizing": "half-Kelly on shrunk edge", "caps": SZ.CAPS, "exploratory_total": SZ.EXPLORATORY_TOTAL,
                                                  "brake_dd": SZ.BRAKE_DD, "stop_dd": SZ.STOP_DD, "long_only": True, "decisions": ["D-093", "D-096"]},
                     {"id": "SPY_in_EUR", "note": "S&P 500 ETF (IEX close) converted at ECB reference rate"})
        for pid, (d, px) in exits:
            led.exit(pid, d, px, fx, "trend broken (close < 10-month SMA)")
        for e in entries:
            led.enter(**e)
        spy = assets.get("SPY")
        marks = {k: v["last"][1] for k, v in assets.items() if k in LONGABLE}
        marks.update(basket_px)
        for e in entries:
            if e["asset"].startswith("BASKET:"):
                marks[e["asset"]] = 100.0
        led.mark(today, marks, {"USD": fx},
                 (spy["last"][1] * fx) if spy else None)
    print(out)
    print(text)


if __name__ == "__main__":
    main()
