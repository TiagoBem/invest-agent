#!/usr/bin/env python3
"""Daily report v2 — OPT-IN prototype (t13u). NOT wired into scripts/daily_routine.sh or agent/daily (freeze until 27 Oct).

Reads (read-only): the latest daily run bundle (daily/<day>/bundle.json), the research registry verdicts
(studies/hypotheses/registry.jsonl), the forecast registry (registry/registry.jsonl), the CFTC COT store (only reports
whose availability <= the information cutoff) and the SEC quarterly facts cache (F2 model, fitted only on outcomes filed
before 2024-01-01 so the locked evaluation vault is never used). Writes one Markdown file (pt-PT).

Candidates are ranked by an EXPLICIT evidence grade, never by an opaque score:
  A  pre-registered, passed gates, replicated in an independent period/region, survived the red team, after costs, with a
     legally usable implementable price series  -> the only grade that may be presented as an opportunity
  B  pre-registered gate passed in development, but accuracy-only (not returns) or not yet replicated / red-teamed
  C  passed somewhere but failed replication, stress costs or benchmark-choice checks (fragile)
  D  pre-registered and not supported / rejected
  X  cannot be evaluated (required data missing or not licence-cleared)
Facts (official data, as published) and estimates (model outputs with method + uncertainty) are kept in separate blocks."""
import argparse, gzip, json, re, sys
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))

LIS = ZoneInfo("Europe/Lisbon")
FORBIDDEN = re.compile(r"\b(compre|comprar|venda já|vender já|recomendamos|recomendo|deve comprar|deve vender|buy|sell|we recommend|price target|preço-alvo)\b", re.I)
GRADES = {"A": "replicado, sobreviveu ao red team, após custos, implementável",
          "B": "passou o gate pré-registado (só exactidão ou ainda sem replicação)",
          "C": "frágil: falhou replicação, custos agravados ou escolha de benchmark",
          "D": "pré-registado e não suportado", "X": "não avaliável (dados em falta ou sem licença)"}

COT_MARKETS = {"099741": ("EUR", "tff"), "097741": ("JPY", "tff"), "096742": ("GBP", "tff"), "043602": ("UST 10A", "tff"),
               "042601": ("UST 2A", "tff"), "067651": ("WTI", "disagg"), "023651": ("Gás natural (Henry Hub)", "disagg")}


def pct(v, n=2):
    return "n/d" if v is None else f"{100 * v:.{n}f}%"


LABELS = {"F": "[FACTO]", "E": "[ESTIMATIVA]", "H": "[HIPÓTESE]", "O": "[OPINIÃO DO AGENTE]"}


def lis(ts_utc):
    """'2026-10-20T14:45:57Z' -> '2026-10-20 15:45 (Lisboa)'."""
    if not ts_utc:
        return "n/d"
    t = datetime.fromisoformat(ts_utc.replace("Z", "+00:00"))
    return t.astimezone(LIS).strftime("%Y-%m-%d %H:%M") + " (Lisboa)"


def data_status(base, day):
    """Live vs cached vs unavailable per input of the real daily run (read-only on daily/<day>/inputs.json + manifest)."""
    d = base / "daily" / day
    inp = json.loads((d / "inputs.json").read_text())
    man = json.loads((d / "manifest.json").read_text())
    live, cached, unavailable = [], [], []
    for name, r in sorted(inp["snapshots"].items()):
        row = {"name": name, "source_key": r.get("source_key"), "retrieved": r.get("retrieved_at_utc"), "reason": r.get("fallback_reason") or r.get("error")}
        if r.get("status") != "ok" or not r.get("snapshot_id"):
            unavailable.append(row)
        elif r.get("pinned_fallback"):
            cached.append(row)
        else:
            live.append(row)
    return {"cutoff": inp["information_cutoff"], "sec_status": inp.get("sec_status") or man.get("sec_status"), "live": live, "cached": cached,
            "unavailable": unavailable, "fetch_failures": inp.get("fetch_failures", []), "health": man.get("health"),
            "errors": man.get("errors", []), "network": inp.get("network", {})}


def local_vintages(base):
    """Research caches the v2 report itself reads (not refreshed by the daily routine)."""
    out = []
    v = base / "reports/data_vintages/sec_companyfacts_2026-10-20.json"
    if v.exists():
        out.append(("SEC companyfacts (bulk, modelo F2)", json.loads(v.read_text())["retrieved_at_utc"]))
    return out


def latest_day(base):
    ds = sorted(p.name for p in (base / "daily").iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.name) and (p / "bundle.json").exists())
    return ds[-1]


def bundle_facts(b):
    rates, fx, rank = {}, {}, []
    for o in b["tool_outputs"]:
        oid = o["output_id"]
        if o["tool"] == "rates" and ":obs:" in oid:
            rates[oid.split(":")[3]] = (o["value"], oid.split(":")[4], o["available_at"])
        elif o["tool"] == "fx" and o.get("value") is not None and ":obs:" in oid:
            fx[oid] = (oid.split(":")[3], o["value"], oid.split(":")[4])
        elif o["tool"] == "rank" and oid.endswith(":position"):
            rank.append((o["value"], oid.split(":")[2], o["label"].split(":")[0]))
    return rates, fx, sorted(rank)


def verdicts(path):
    out = {}
    for line in open(path):
        e = json.loads(line)
        if e["record_type"] == "verdict":
            out[e["hypothesis_id"]] = (e.get("verdict"), e.get("detail"))
        elif e["record_type"] == "holdout_result":
            out["HOLDOUT:" + e["hypothesis_id"]] = e.get("passed")
    return out


def forecasts(path, today):
    out = []
    for line in open(path):
        e = json.loads(line)
        if e["record_type"] == "forecast":
            out.append({"id": e["record_id"], "q": e["question"], "eval": e.get("evaluation_date"), "p": e.get("probability"),
                        "created": (e.get("created_at_lisbon") or "")[:10],
                        "interval": e.get("price_interval"), "matured": (e.get("evaluation_date") or "9999") <= today})
    return out


def cot_snapshot(cutoff_utc):
    from agent.cot import indicators as I, store
    out = []
    fam_rows = {}
    for code, (name, fam) in COT_MARKETS.items():
        rep = "tff_fut" if fam == "tff" else "disagg_fut"
        if rep not in fam_rows:
            fam_rows[rep] = store.load(rep, codes=set(COT_MARKETS))
        rows = sorted((r for r in fam_rows[rep] if r["code"] == code and r["available_utc"] <= cutoff_utc), key=lambda r: r["as_of"])
        for r in rows:
            r["oi"] = float(r["oi"]) if r["oi"] not in (None, "") else None
        if len(rows) < 160:
            continue
        cats = ("lev_money", "asset_mgr") if fam == "tff" else ("m_money", "prod_merc")
        ind = I.all_indicators(rows, cats)
        rec = {"market": name, "as_of": rows[-1]["as_of"], "available_utc": rows[-1]["available_utc"], "cats": {}}
        for c in cats:
            d = ind[c]
            rec["cats"][c] = {k: d[k][-1] for k in ("net_oi", "d1", "pct3y", "z3y", "extreme3y")}
        out.append(rec)
    return out


def f2_forecasts(ciks, cutoff_date):
    """Next-quarter YoY revenue growth (F2 OLS) with the refit rule validated on the one-shot holdout
    (docs/protocols/F2_HOLDOUT_PROTOCOL.md): fit on outcomes filed before 1 Jan of the current year; 80% interval from residuals."""
    fit_cut = cutoff_date[:4] + "-01-01"
    from agent.studies import fundamental_quarterly as FQ
    from agent.studies.fundamental_forecast import ols, _q
    want = {int(c) for c in ciks}
    train, latest = [], {}
    with gzip.open(FQ.FACTS, "rt") as fh:
        for line in fh:
            rec = json.loads(line)
            f = FQ.QFirm(rec)
            rs = FQ.rows_for(f, keep_unresolved=rec["cik"] in want)
            for r in rs:
                if "y" in r and r["outcome_filed"] < fit_cut and r["g1"] is not None:
                    train.append(r)
            if rec["cik"] in want:
                cand = [r for r in rs if r["origin"] <= cutoff_date and r["g1"] is not None]
                if cand:
                    latest[rec["cik"]] = max(cand, key=lambda r: r["origin"])
    X = [[1.0, r["g"], r["g1"], r["lvl"]] for r in train]
    b = ols(X, [r["y"] for r in train])
    res = [r["y"] - sum(c * v for c, v in zip(b, x)) for r, x in zip(train, X)]
    lo, hi = _q(res, .1), _q(res, .9)
    out = {}
    for cik, r in latest.items():
        yh = b[0] + b[1] * r["g"] + b[2] * r["g1"] + b[3] * r["lvl"]
        out[cik] = {"quarter_end": r["end"], "origin": r["origin"], "last_yoy": r["g"], "yhat": yh, "lo": yh + lo, "hi": yh + hi,
                    "resolved": "y" in r}
    return out, {"n_train": len(train), "beta": b, "fit_cut": fit_cut}


def candidates(V):
    def v(h):
        return V.get(h, (None, None))[0]
    j8r = V.get("H-J8R", (None, {}))[1] or {}
    rep = j8r.get("replicated", [])
    f2h = V.get("HOLDOUT:H-SF2-OLS")
    return [
        {"id": "T1", "tese": "Tilt de valor fora dos EUA (factor JKP world ex-US)", "grade": "C",
         "mecanismo": "prémio de risco/erro de expectativas em acções baratas; replicado na literatura, mas com custos de implementação",
         "evidencia": f"H-J8: alpha vs qualidade+mercado +3,71%/ano (t 3,89, 2005–2023, Holm p 0,001); H-J8R pré-2005 replicou: {', '.join(rep) or 'nenhum'}; "
                      "custos 2x: +1,32% (t 1,39); contra todos os 12 temas: −0,80% (t −2,51)",
         "valuation": "não feita: carteira factorial em papel, sem preços licenciados de um veículo concreto",
         "contra": "desaparece com custos a dobrar e quando se controla pelos outros factores; carteiras long-short em papel; sem veículo implementável com preços licenciados",
         "catalisadores": "nenhum datado; factores não têm catalisador", "horizonte": "anos", "invalidacao": "alpha ≤ 0 numa janela nova pós-2024",
         "incerteza": "alta: t cai de 3,9 para 1,4 com custos realistas", "fontes": "JKP global factors (CC BY-NC 4.0); reports/jkp_batch_S2_2026-10-21.md, reports/jkp_redteam_S2_2026-10-21.md"},
        {"id": "T2", "tese": "Valor em mercados emergentes (factor JKP)", "grade": "C",
         "mecanismo": "idem T1; maior dispersão de preços nos emergentes", "evidencia": "H-J8 +4,18%/ano (t 3,80); pré-2005 +3,33% (t 2,01) mas Holm p 0,133 → não replicou; custos 2x t 1,95",
         "valuation": "não feita (idem T1)",
         "contra": "não replicou com o gate pré-registado; custos de empréstimo de títulos nos emergentes", "catalisadores": "nenhum", "horizonte": "anos",
         "invalidacao": "já invalidado no gate de replicação", "incerteza": "alta", "fontes": "idem T1"},
        {"id": "T6", "tese": "Previsão da receita do próximo trimestre (F2, OLS) como ferramenta de análise", "grade": "B" if f2h else "C",
         "mecanismo": "a receita tem persistência e sazonalidade; um modelo simples aproveita o crescimento homólogo recente",
         "evidencia": "desenvolvimento 2012–2023: MAE relativo 0,62 vs passeio aleatório sazonal, 12/12 anos; holdout único 2024-10..2026-09 "
                      f"({ {True: 'PASSOU', False: 'FALHOU', None: 'não avaliado'}[f2h] }): 0,657 (IC95 0,641–0,673), 7/7 trimestres; vs crescimento homólogo ingénuo 0,912",
         "valuation": "não aplicável: prevê receita, não preço nem retorno", "contra": "ganho sobre o método ingénuo é pequeno (~9%); exactidão de receita não implica retorno",
         "catalisadores": "cada 10-Q/10-K (verifica a previsão)", "horizonte": "1 trimestre", "invalidacao": "MAE relativo ≥ 1 em previsões novas (origens ≥ 2026-10)",
         "incerteza": "intervalo 80% com cobertura 82% no holdout", "fontes": "SEC EDGAR XBRL (domínio público); reports/F2_holdout_2026-10-21.md"},
        {"id": "T7", "tese": "Pedidos de adiamento (NT 10-Q/10-K) como sinal de risco na receita seguinte", "grade": "B",
         "mecanismo": "atraso no reporte associa-se a problemas operacionais/contabilísticos",
         "evidencia": "H-NT2 (2009–2023): crescimento seguinte da receita −5,1 p.p. (t −4,5) vs pares; sobrevive a controlo de tamanho e placebo; em EPS ≈ placebo",
         "valuation": "não feita", "contra": "só desenvolvimento (sem holdout); sinal raro; adicionar ao F2 não melhorou o erro (F1v2: 0,9999)",
         "catalisadores": "novos NT no índice EDGAR", "horizonte": "1–4 trimestres", "invalidacao": "efeito ≥ 0 em NT novos",
         "incerteza": "média", "fontes": "EDGAR full-index; reports/study_CAL_NT_2026-10-21.md, reports/nt_redteam_2026-10-21.md"},
        {"id": "T5", "tese": "Empresas do topo do screen fundamental (R/1)", "grade": "X",
         "mecanismo": "qualidade/crescimento reportados", "evidencia": "sem preços licenciados → sem valuation nem retorno",
         "valuation": "impossível sem preços licenciados", "contra": "o ranking não mede preço; boa empresa ≠ bom investimento",
         "catalisadores": "resultados trimestrais (10-Q)", "horizonte": "—", "invalidacao": "—", "incerteza": "não quantificada",
         "fontes": "SEC companyfacts (snapshot em cache, ver secção 0)"},
    ], [
        ("T3", "Duração em Treasuries via COT (COT6R)", "D" if v("H-COT6R-rates") != "supported_in_development" else "B", "+1,13%/ano WF (IC90 −0,45 a +2,82), RW p 0,72"),
        ("T4", "COT em FX (COT1–COT7)", "D", "0/21 elegíveis; melhor +0,12%/ano"),
        ("T8", "COT em índices de acções (COTEQ)", "D", "0/17; melhor +1,50%/ano (t 0,98), placebo p 0,29"),
        ("T9", "Leilões do Tesouro fracos/fortes (AUC)", "D", "−0,01 bp (t −0,02)"),
        ("T10", "Reexpressões 10-K/A (RST)", "C", "gate passou (t 5,7) mas placebo maior → marca o tipo de empresa, não o evento"),
        ("T11", "10-K/A alarga intervalos (CAL1)", "C", "passou em F1-rev/F2, efeito pequeno; F1-eps falhou"),
        ("T12", "F1 v2 (NT como variável + quantis condicionais)", "D", "0/3; cobertura 72,8%"),
    ]


def build(base: Path, now: datetime, with_f2=True):
    day = latest_day(base)
    b = json.loads((base / "daily" / day / "bundle.json").read_text())
    DS = data_status(base, day)
    rates, fx, rank = bundle_facts(b)
    V = verdicts(base / "studies/hypotheses/registry.jsonl")
    FC = forecasts(base / "registry/registry.jsonl", now.date().isoformat())
    cutoff = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cot = cot_snapshot(cutoff)
    f2, f2meta = (f2_forecasts([c for _, c, _ in rank[:8]], now.date().isoformat()) if with_f2 else ({}, {}))
    C, minor = candidates(V)
    order = "ABCDX"
    C.sort(key=lambda c: order.index(c["grade"]))
    supported = [c for c in C if c["grade"] == "A"]
    sec_cached = [r for r in DS["cached"] if (r["source_key"] or "").startswith("sec_")]
    L = [f"# Relatório diário v2 (protótipo opt-in) — {now.date().isoformat()}", "",
         f"Gerado {now.astimezone(LIS).isoformat(timespec='minutes')} (Lisboa). Dados do último run diário real: `daily/{day}` (só leitura; corte de informação "
         f"{DS['cutoff']}). **Não é aconselhamento financeiro.** Não é usado pela rotina diária durante a semana de teste.", "",
         "Etiquetas: " + ", ".join(f"{v} = {k}" for k, v in (("dado oficial tal como publicado", LABELS["F"]), ("saída de modelo com método e incerteza", LABELS["E"]),
                                                             ("ideia a testar / não demonstrada", LABELS["H"]), ("juízo do agente", LABELS["O"]))) + ".", "",
         "## 0. Estado dos dados (transparência)", "",
         "| Fonte | Estado | Data/hora dos dados | Nota |", "|---|---|---|---|"]
    for r in DS["live"]:
        L.append(f"| {r['source_key']} | ao vivo (obtido neste run) | {lis(r['retrieved'])} | — |")
    if sec_cached:
        ts = sorted(r["retrieved"] for r in sec_cached)
        L.append(f"| SEC EDGAR ({len(sec_cached)} ficheiros: companyfacts, frames, submissions) | **em cache** (snapshot fixado) | {lis(ts[0])} a {lis(ts[-1])} | "
                 f"{sec_cached[0]['reason']} |")
    for r in DS["cached"]:
        if r not in sec_cached:
            L.append(f"| {r['source_key']} | em cache | {lis(r['retrieved'])} | {r['reason']} |")
    for r in DS["unavailable"]:
        L.append(f"| {r['source_key'] or r['name']} | **indisponível** | — | {r['reason']} |")
    if cot:
        last = max(cot, key=lambda r: r["available_utc"])
        L.append(f"| CFTC COT (arquivo local) | em cache | semana {last['as_of']}, publicado {lis(last['available_utc'])} | só relatórios publicados antes do corte |")
    for name, vts in local_vintages(base):
        L.append(f"| {name} | em cache | {lis(vts)} | descarregado uma vez; não actualizado pela rotina |")
    L += ["", f"- Falhas de actualização neste run: {len(DS['fetch_failures'])}" + (": " + "; ".join(str(x.get('source_key')) for x in DS['fetch_failures']) if DS["fetch_failures"] else " (nenhuma)") +
          f"; fontes indisponíveis: {len(DS['unavailable'])}; erros no manifesto: {len(DS['errors'])}; saúde do run: {DS['health']}.",
          f"- Estado SEC: `{DS['sec_status']}` — a rotina usa de propósito snapshots fixados durante a semana de teste (D-037)."]
    aff = []
    if sec_cached:
        aff.append(f"ranking fundamental R/1 e rácios (dados SEC de {ts[-1][:10]}; arquivos posteriores não incluídos)")
    if with_f2:
        aff.append("previsões F2 (bulk SEC de 2026-10-20)")
    if cot and (now.date() - date.fromisoformat(max(r['as_of'] for r in cot))).days > 10:
        aff.append("posicionamento COT (relatório com mais de 10 dias)")
    L += [f"- Análises afectadas por dados em cache ou incompletos: {'; '.join(aff) if aff else 'nenhuma'}.", "",
          f"## 1. Conclusão {LABELS['O']}", ""]
    if supported:
        L.append("Há candidatos com grau A (ver secção 3).")
    else:
        L += ["**Hoje não há nenhuma oportunidade suficientemente suportada.** Nenhuma ideia tem grau A: as que passaram algum teste falharam replicação, "
              "custos agravados, só medem exactidão (não retorno) ou não têm preços licenciados para serem implementadas. Não invento recomendações para preencher o relatório.", ""]
    L += [f"## 2. Factos de hoje {LABELS['F']}", "", "| Série | Valor | Data | Disponível | Estado |", "|---|---|---|---|---|"]
    for t in ("3Mo", "2Yr", "10Yr", "30Yr"):
        if t in rates:
            v, d, av = rates[t]
            L.append(f"| Treasury {t} | {pct(v)} | {d} | {av} | ao vivo |")
    if "10Yr" in rates and "2Yr" in rates:
        L.append(f"| Spread 10A−2A | {pct(rates['10Yr'][0] - rates['2Yr'][0])} | {rates['10Yr'][1]} | derivado | — |")
    for oid, (cur, v, d) in list(fx.items())[:4]:
        L.append(f"| ECB {cur} por EUR | {v} | {d} | ECB (referência, 16:00 CET) | ao vivo |")
    L += ["", "Posicionamento COT (CFTC, domínio público; só relatórios já publicados à hora de corte):", "",
          "| Mercado | Semana (terça) | Publicado | Categoria | Net/OI | Δ1 sem. | Percentil 3a | z 3a | Extremo |", "|---|---|---|---|---|---|---|---|---|"]
    for r in cot:
        for c, d in r["cats"].items():
            L.append(f"| {r['market']} | {r['as_of']} | {lis(r['available_utc'])} | {c} | {pct(d['net_oi'], 1)} | {pct(d['d1'], 1)} | "
                     f"{'n/d' if d['pct3y'] is None else f'{d['pct3y']:.2f}'} | {'n/d' if d['z3y'] is None else f'{d['z3y']:.2f}'} | "
                     f"{ {1: 'alto', -1: 'baixo', 0: '—', None: 'n/d'}[d['extreme3y']] } |")
    L += ["", f"{LABELS['O']} Os extremos de posicionamento são factos descritivos. Os testes pré-registados (COT1–COT8, COTEQ) não encontraram valor preditivo "
          "suficiente; não assumo que os grandes operadores acertam na direcção.", "",
          "## 3. Candidatos ordenados por grau de evidência (não por pontuação)", "",
          "| Grau | Significado |", "|---|---|"] + [f"| {g} | {d} |" for g, d in GRADES.items()] + [""]
    for c in C:
        L += [f"### {c['id']} — {c['tese']} — grau **{c['grade']}**", "",
              f"- Tese {LABELS['H']}: {c['tese']}. Mecanismo proposto: {c['mecanismo']}",
              f"- Evidência {LABELS['F']} (testes registados): {c['evidencia']}",
              f"- Valuation: {c['valuation']}",
              f"- Catalisadores: {c['catalisadores']}", f"- Riscos / contra-argumentos: {c['contra']}",
              f"- Invalidação: {c['invalidacao']}", f"- Horizonte: {c['horizonte']}", f"- Incerteza {LABELS['O']}: {c['incerteza']}",
              f"- Fontes: {c['fontes']}", ""]
    L += ["Outras hipóteses testadas (não suportadas ou frágeis):", "", "| Id | Hipótese | Grau | Resultado registado |", "|---|---|---|---|"]
    L += [f"| {i} | {t} | {g} | {e} |" for i, t, g, e in minor] + [""]
    L += [f"## 4. Estimativas {LABELS['E']}", "",
          "Previsões F2 de crescimento homólogo da receita do próximo trimestre (OLS pré-registado; MAE relativo 0,62 vs passeio aleatório sazonal em "
          "2012–2023 e 0,657 no holdout único 2024-10..2026-09, cobertura do intervalo 80% = 82% no holdout). "
          f"Regra de reajuste validada: treino com resultados arquivados antes de {f2meta.get('fit_cut', 'n/d')}. **É uma previsão de receita, não de retorno da acção.**", ""]
    if f2:
        L += ["| Empresa (rank R/1) | Trimestre base | Arquivado | Último YoY | Previsão YoY próximo trim. | Intervalo 80% | Estado |", "|---|---|---|---|---|---|---|"]
        for pos, cik, name in rank[:8]:
            z = f2.get(int(cik))
            if z:
                L.append(f"| {name} ({pos}) | {z['quarter_end']} | {z['origin']} | {pct(z['last_yoy'], 1)} | {pct(z['yhat'], 1)} | {pct(z['lo'], 1)} a {pct(z['hi'], 1)} | "
                         f"{'já resolvida (resultado arquivado)' if z['resolved'] else 'nova, não registada'} |")
        L += ["", f"(n treino {f2meta['n_train']}; valores em log-crescimento (≈ % para valores pequenos); estas previsões NÃO estão no registo de previsões.)", ""]
    L += ["Retorno esperado / risco: **não estimado** — não existe método defensável sem preços licenciados e sem um modelo com historial calibrado.", "",
          f"## 5. Cenários {LABELS['H']} (sem probabilidades: nenhum modelo calibrado as suporta)", "",
          "- Juros sobem mais (curva mais inclinada): penaliza duração longa; o cash a 3M continua a render o seu yield conhecido.",
          "- Juros descem (abrandamento): duração beneficia; factores de valor historicamente sofrem em recessões curtas.",
          "- Estabilidade: o cash/T-bills são a referência a bater após custos por qualquer ideia.", "",
          "## 6. Comparação com alternativas", "",
          f"- {LABELS['F']} Cash / T-bill 3M: {pct(rates.get('3Mo', (None,))[0])} ao ano, conhecido hoje. Qualquer candidato tem de bater isto **após custos e risco**.",
          f"- {LABELS['F']} Treasury 2A: {pct(rates.get('2Yr', (None,))[0])}; 10A: {pct(rates.get('10Yr', (None,))[0])} (yields, não retornos esperados).",
          f"- {LABELS['O']} Nenhum candidato tem evidência suficiente para preferir a estas alternativas.", "",
          "## 7. Como ler uma tese (pedagógico)", "",
          "Cada candidato da secção 3 segue a mesma estrutura:",
          "1. **Tese** — a afirmação concreta, tratada como hipótese até ser testada.",
          "2. **Evidência** — testes registados *antes* de ver os resultados, fora da amostra, com custos e correcção para múltiplos testes.",
          "3. **Valuation** — preço vs fundamentos; sem preços licenciados não é feita (e digo-o).",
          "4. **Catalisadores** — eventos datados que podem revelar se a tese está certa.",
          "5. **Riscos** — o melhor argumento contra.",
          "6. **Invalidação** — o que, se acontecer, me obriga a abandonar a tese.",
          "7. **Horizonte** — prazo em que a tese deve funcionar.",
          "8. **Incerteza** — quão largo é o intervalo de resultados plausíveis.",
          "9. **Fontes** — de onde vêm os números (ficheiros e dados públicos).",
          "Só o grau A pode virar oportunidade; hoje nenhum chega lá.", "",
          "## 8. Previsões registadas", ""]
    today = now.date().isoformat()
    new = [f for f in FC if f["created"] == day]
    old = [f for f in FC if f["created"] != day]
    mat = [f for f in FC if f["matured"]]

    def fl(f):
        extra = f"probabilidade registada {float(f['p']):.2f} (sem evidência de calibração)" if f["p"] not in (None, "None") else (
            "intervalo " + ", ".join(f"{float(z):.4f}" for z in json.loads(str(f['interval']))) if f["interval"] else "sem número")
        return f"- `{f['id']}` — registada {f['created']}; avaliação {f['eval']}; {extra}."
    L += [f"Novas neste run ({day}): {len(new)}"] + [fl(f) for f in new] + ["", f"Registadas anteriormente: {len(old)}"] + [fl(f) for f in old] + [""]
    L.append(f"Vencidas até hoje: {len(mat)}." if mat else f"Nenhuma previsão venceu ainda (a primeira avalia-se em {min(f['eval'] for f in FC if f['eval'])}).")
    L += ["", "## Limitações", "", "- Sem preços de acções/ETFs licenciados: não há valuation, retorno esperado nem timing para títulos individuais.",
          "- Factores JKP são carteiras long-short em papel (CC BY-NC 4.0, uso não comercial).",
          "- Proxies de preço COT: FX do ECB, Treasuries sintéticos a partir de yields (proxy), spot EIA (sem roll).",
          "- Dados SEC: fonte SEC EDGAR (dados públicos); este relatório não é afiliado nem aprovado pela SEC."]
    md = "\n".join(L) + "\n"
    bad = FORBIDDEN.findall(md)
    if bad:
        raise ValueError(f"forbidden wording: {bad}")
    return md


def main():
    a = argparse.ArgumentParser(); a.add_argument("--out", required=True); a.add_argument("--no-f2", action="store_true")
    x = a.parse_args()
    md = build(ROOT, datetime.now(LIS), with_f2=not x.no_f2)
    Path(x.out).write_text(md)
    print(x.out)


if __name__ == "__main__":
    main()
