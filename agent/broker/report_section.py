"""Compact, READ-ONLY 'Conta de testes Alpaca' section for the daily v3 report (pt-PT).

Uses only GET endpoints of the PAPER adapter (account, positions, open orders, clock); it never submits, cancels or
closes anything and never writes the broker ledger (it only reads the 'open' record for the starting equity).
Any failure degrades to a one-line 'indisponível' note; error text is passed through guard.redact so keys never leak."""
from __future__ import annotations

from datetime import datetime, timezone

from ..common.timeutil import LISBON

TITLE = "Conta de testes Alpaca (dinheiro fictício, só leitura)"


def _f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _usd(x):
    return f"{x:,.2f}".replace(",", " ") + " USD"


def _signed(x):
    return ("+" if x >= 0 else "−") + _usd(abs(x))


def _pct(x):
    return f"{100 * x:+.2f}%".replace("-", "−")


def _num(x):
    return f"{x:.6g}"


def section_pt(broker=None, start_equity: float | None = None, now: datetime | None = None, kill: str | None = None,
               heading: str = "##", max_orders_listed: int = 30) -> list[str]:
    """-> markdown lines. `broker` needs account()/positions()/orders(status=...)/clock(); defaults to AlpacaPaper()."""
    now = (now or datetime.now(timezone.utc)).astimezone(LISBON)
    L = [f"{heading} {TITLE}"]
    try:
        if broker is None:
            from .alpaca_paper import AlpacaPaper
            broker = AlpacaPaper()
        acct = broker.account()
        pos = broker.positions()
        ords = broker.orders(status="open")
        clock = broker.clock()
    except Exception as e:  # noqa: BLE001 — the report must never fail because the paper account is unreachable
        try:
            from . import guard
            msg = guard.redact(str(e))[:160]
        except Exception:  # noqa: BLE001
            msg = ""
        L.append(f"Indisponível agora ({type(e).__name__}{': ' + msg if msg else ''}). Sem dados da conta nesta edição.")
        return L
    eq, last_eq, cash = _f(acct.get("equity")), _f(acct.get("last_equity")), _f(acct.get("cash"))
    inv = _f(acct.get("long_market_value"))
    sess = "mercado dos EUA aberto" if clock.get("is_open") else "mercado dos EUA fechado"
    L.append(f"*Leitura às {now:%H:%M} de Lisboa ({sess}).*")
    line = f"- **Valor:** {_usd(eq)}"
    if start_equity:
        line += f" ({_signed(eq - start_equity)}, {_pct(eq / start_equity - 1)} desde o início com {_usd(start_equity)})"
    if last_eq:
        line += f"; vs fecho anterior {_signed(eq - last_eq)}"
    L.append(line + f". Dinheiro {_usd(cash)}; investido {_usd(inv)}.")
    if kill:
        L.append(f"- **Travão de emergência ativo:** {kill}.")
    if pos:
        L.append("- **Posições:** " + "; ".join(
            f"{p.get('symbol')} {_num(_f(p.get('qty')))} un. (entrada {_f(p.get('avg_entry_price')):.2f}, agora {_f(p.get('current_price')):.2f}; "
            f"vale {_usd(_f(p.get('market_value')))}, {_signed(_f(p.get('unrealized_pl')))} / {_pct(_f(p.get('unrealized_plpc')))})"
            for p in sorted(pos, key=lambda p: -_f(p.get("market_value")))) + ".")
    else:
        L.append("- **Posições:** nenhuma.")
    if ords:
        tot = sum(_f(o.get("notional")) or _f(o.get("qty")) * _f(o.get("limit_price")) for o in ords)
        side = {o.get("side") for o in ords}
        kind = "compra" if side == {"buy"} else ("venda" if side == {"sell"} else "compra/venda")
        big = sorted(ords, key=lambda o: -(_f(o.get("notional")) or _f(o.get("qty")) * _f(o.get("limit_price"))))
        def one(o):
            v = _f(o.get("notional")) or _f(o.get("qty")) * _f(o.get("limit_price"))
            return f"{o.get('symbol')} ≈{v:,.0f}".replace(",", " ")
        shown = big[:max_orders_listed]
        more = f" e mais {len(big) - len(shown)}" if len(big) > len(shown) else ""
        nxt = clock.get("next_open")
        when = ""
        if nxt and not clock.get("is_open"):
            try:
                when = f", à espera da abertura ({datetime.fromisoformat(nxt).astimezone(LISBON):%d/%m %H:%M} de Lisboa)"
            except ValueError:
                pass
        L.append(f"- **Ordens em aberto:** {len(ords)} de {kind}, ≈{_usd(tot)} no total{when}, todas limitadas: "
                 + ", ".join(one(o) for o in shown) + more + " (USD).")
    else:
        L.append("- **Ordens em aberto:** nenhuma.")
    L.append("- A demo não simula derrapagem nem dividendos; não é prova de vantagem.")
    try:
        from . import guard
        return [guard.redact(x) for x in L]
    except Exception:  # noqa: BLE001
        return L


def start_equity_from_ledger(path=None) -> float | None:
    """Starting equity from the broker ledger's 'open' record (read only)."""
    try:
        from .ledger import BrokerLedger, DEFAULT
        st = BrokerLedger(path or DEFAULT).state()
        return float(st["open"]["start_equity"]) if st["open"] else None
    except Exception:  # noqa: BLE001
        return None
