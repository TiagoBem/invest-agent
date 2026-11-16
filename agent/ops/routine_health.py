"""Routine failure alerting (D-155).

Why: on 4-6 Nov the report, DAC, EXE open/midday/close and Saturday Dreaming all failed and nobody noticed until
9 Nov; EXE has no alert when a cycle does not run. This check reads only files on disk and, for every routine whose
deadline has passed today, says whether its artifact exists. It sends nothing: the calling routine relays the
printed alert lines (pt-PT) to the owner only when `alerts` is non-empty.

Exit 0 = all due routines ran; 1 = at least one alert; 2 = usage error.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")


def _nyse_open(d: date) -> bool:
    from scripts.historical_sim.sessions import nyse_holidays
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def _mtime(p: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(p.stat().st_mtime, LISBON)
    except OSError:
        return None


def _broker_cycles(base: Path, d: str) -> set[str]:
    p = base / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl"
    out = set()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if '"cycle"' not in line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("record_type") == "cycle" and str(r.get("created_at_lisbon", ""))[:10] == d:
                out.add(str(r.get("phase")))
    return out


def _open_tactical_overnight(base: Path, d: str) -> list[str]:
    """Tactical day-trade buys on `d` with no sell the same day (exits depend on the routine running)."""
    p = base / "studies" / "paper" / "broker_ALPACA-PAPER-001.jsonl"
    if not p.exists():
        return []
    intents, fills = {}, []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if str(r.get("created_at_lisbon", ""))[:10] != d:
            continue
        if r.get("record_type") == "intent":
            intents[r.get("cid")] = r
        elif r.get("record_type") == "fill":
            fills.append(r)
    tact = {c for c, r in intents.items() if r.get("pre_debate_p") is not None or r.get("day_trade")}
    bought = {f["symbol"] for f in fills if f.get("cid") in tact and f.get("side") == "buy"}
    sold = {f["symbol"] for f in fills if f.get("side") == "sell"}
    return sorted(bought - sold)


def checks(base: Path, now: datetime) -> dict:
    base = Path(base)
    now = now.astimezone(LISBON)
    d = now.date()
    ds = d.isoformat()
    due = []
    alerts = []

    def chk(name: str, deadline: str, ok: bool, detail: str):
        hh, mm = (int(x) for x in deadline.split(":"))
        if now.time() < time(hh, mm):
            return
        due.append({"routine": name, "deadline_lisbon": deadline, "ok": ok, "detail": detail})
        if not ok:
            alerts.append(f"Rotina «{name}» de {ds} não deixou o resultado esperado até às {deadline} "
                          f"(hora de Lisboa): {detail}")

    trading = _nyse_open(d)
    if trading:
        man = base / "daily" / ds / "manifest.json"
        rep = base / "daily" / ds / "report.md"
        chk("Relatório 07:30", "08:20", rep.exists(),
            "report.md em falta" + ("; manifest existe (pipeline parado à espera)" if man.exists() else "; nem manifest"))
        pk = base / "debate" / ds / "00_pacote.json"
        mt = _mtime(pk)
        chk("Pré-DAC 09:00", "09:35", bool(mt and mt.time() >= time(9, 0)),
            "pacote não foi re-congelado depois das 09:00" if mt else "pacote em falta")
        st = base / "debate" / ds / "status.json"
        try:
            sj = json.loads(st.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            sj = {}
        chk("DAC 09:30", "13:50", (base / "debate" / ds / "90_veredicto.json").exists(), "sem 90_veredicto.json")
        if sj:
            chk("Fecho do DAC (fan-in)", "14:00", sj.get("status") == "COMPLETE",
                f"status {sj.get('status')}: {'; '.join(sj.get('reasons') or [])[:200]}")
        cyc = _broker_cycles(base, ds)
        chk("EXE abertura 15:00", "15:30", "open" in cyc, "sem registo de ciclo 'open' no livro do broker")
        chk("EXE saídas 17:45", "18:15", "midday" in cyc, "sem registo de ciclo 'midday'")
        chk("EXE fecho 20:30", "21:00", "close" in cyc, "sem registo de ciclo 'close'")
        left = _open_tactical_overnight(base, ds)
        chk("Posições táticas fechadas", "21:05", not left, f"ficaram abertas: {', '.join(left)}")
        chk("Placar do JUI", "21:30", (base / "debate" / "placar.json").exists() and
            (_mtime(base / "debate" / "placar.json") or datetime.min.replace(tzinfo=LISBON)).date() == d,
            "debate/placar.json não foi atualizado hoje (bot_board --refresh)")
    if d.weekday() == 5:
        props = list((base / "docs" / "proposals").glob("*")) + list((base / "learning").glob("*"))
        chk("Dreaming de sábado", "12:00", any((_mtime(p) or datetime.min.replace(tzinfo=LISBON)).date() == d
                                               for p in props), "nenhuma proposta escrita hoje")
    # model questions overdue for settlement (> 1 business day after the expected label)
    mq = base / "debate" / "model_questions" / "ledger.jsonl"
    overdue = []
    if mq.exists():
        rows = [json.loads(x) for x in mq.read_text(encoding="utf-8").splitlines() if x.strip()]
        settled = {r["fid"] for r in rows if r.get("kind") == "settle"}
        for r in rows:
            if r.get("kind") != "forecast" or r["fid"] in settled or r.get("channel"):
                continue
            exp = date.fromisoformat(r["made"])
            n = 0
            while n < int(r.get("horizon_obs") or 1) + 2:  # horizon + 1 publication day + 1 day of grace
                exp += timedelta(days=1)
                n += int(_nyse_open(exp))
            if exp < d:
                overdue.append(r["fid"])
    if overdue:
        alerts.append(f"{len(overdue)} pergunta(s) do modelo vencida(s) por liquidar há mais de 1 dia útil: "
                      f"{', '.join(overdue[:6])}")
    return {"schema": "routine_health/1", "date": ds, "at_lisbon": now.isoformat(timespec="minutes"),
            "trading_day": trading, "due": due, "mq_overdue": overdue, "alerts": alerts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Routine failure alerting (D-155)")
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--now", help="ISO time (default now, Lisbon)")
    a = ap.parse_args(argv)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(LISBON)
    if now.tzinfo is None:
        now = now.replace(tzinfo=LISBON)
    rep = checks(Path(a.base_dir), now)
    out = Path(a.base_dir) / "state" / "routine_health"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{rep['date']}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    return 1 if rep["alerts"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
