#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║   SÚPER SIMULADOR — PAPER TRADING — EMA 9/21                 ║
║   BYBIT TESTNET · BTC · ETH · SOL · DOGE                     ║
║   Capital: $1.000 por moneda (simulado, sin riesgo real)     ║
╚══════════════════════════════════════════════════════════════╝
"""

import ccxt
import time
import numpy as np
from datetime import datetime

# ══════════════════════════════════════════════════════════════
#  CONFIGURACIÓN (Adaptada para Bybit Perpetuals)
# ══════════════════════════════════════════════════════════════
PARES         = ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT", "DOGE/USDT:USDT"]
TIMEFRAME     = "5m"
EMA_RAPIDA    = 9
EMA_LENTA     = 21
CAPITAL_INI   = 1000.0    # dólares virtuales por moneda
RIESGO_OP     = 0.10      # 10% del capital por operación
STOP_LOSS     = 0.02      # corta pérdida en -2%
TAKE_PROFIT   = 0.04      # toma ganancia en +4%
INTERVALO_SEG = 60        # segundos entre cada análisis
# ══════════════════════════════════════════════════════════════

# Colores para la terminal
def c(txt, col):
    cols = {
        "verde":    "\033[92m", "rojo":     "\033[91m",
        "amarillo": "\033[93m", "cyan":     "\033[96m",
        "gris":     "\033[90m", "bold":     "\033[1m",
        "reset":    "\033[0m",
    }
    return f"{cols.get(col,'')}{txt}\033[0m"

# Conexión pública a la red de pruebas de BYBIT (Testnet)
exchange = ccxt.bybit({
    "enableRateLimit": True,
    "options": {"defaultType": "linear"},
})
exchange.set_sandbox_mode(True) # Activa modo Testnet/Sandbox para evitar bloqueos

# Estado individual por moneda
estado = {
    par: {
        "capital":  CAPITAL_INI,
        "posicion": None,        # {"entry", "qty", "size"}
        "trades":   [],          # lista de ganancias/pérdidas
        "wins":     0,
        "inicio":   datetime.now(),
    }
    for par in PARES
}

inicio_global = datetime.now()

# ──────────────────────────────────────────────────────────────
def ts():
    return datetime.now().strftime("%H:%M:%S")

def calc_ema(closes, period):
    k   = 2 / (period + 1)
    ema = closes[0]
    for p in closes[1:]:
        ema = p * k + ema * (1 - k)
    return ema

def get_closes(par, limit=60):
    try:
        velas = exchange.fetch_ohlcv(par, timeframe=TIMEFRAME, limit=limit)
        return [float(v[4]) for v in velas[:-1]]
    except Exception as e:
        print(f"  {c('ERROR', 'rojo')} {par}: {e}")
        return None

def analizar(par):
    closes = get_closes(par)
    if not closes or len(closes) < EMA_LENTA + 5:
        return None

    precio    = closes[-1]
    ema9      = calc_ema(closes,        EMA_RAPIDA)
    ema21     = calc_ema(closes,        EMA_LENTA)
    ema9_ant  = calc_ema(closes[:-1],   EMA_RAPIDA)
    ema21_ant = calc_ema(closes[:-1],   EMA_LENTA)

    cruce_alcista = ema9_ant <= ema21_ant and ema9 > ema21
    cruce_bajista = ema9_ant >= ema21_ant and ema9 < ema21

    return {
        "precio":        precio,
        "ema9":           ema9,
        "ema21":           ema21,
        "cruce_alcista":   cruce_alcista,
        "cruce_bajista":   cruce_bajista,
        "tendencia":       "▲ alcista" if ema9 > ema21 else "▼ bajista",
    }

def operar(par, d):
    e      = estado[par]
    precio = d["precio"]
    sym    = par.split("/")[0]
    accion = None
    razon  = ""

    if e["posicion"]:
        pos = e["posicion"]
        pct = (precio - pos["entry"]) / pos["entry"]

        if pct <= -STOP_LOSS:
            accion = "cierre"; razon = f"Stop Loss  −{STOP_LOSS*100:.0f}%"
        elif pct >= TAKE_PROFIT:
            accion = "cierre"; razon = f"Take Profit +{TAKE_PROFIT*100:.0f}%"
        elif d["cruce_bajista"]:
            accion = "cierre"; razon = "Cruce EMA bajista"

    else:
        if d["cruce_alcista"]:
            accion = "compra"; razon = "Cruce EMA alcista"

    if accion == "compra":
        monto = e["capital"] * RIESGO_OP
        if monto < 0.5:
            return
        qty = monto / precio
        e["posicion"] = {"entry": precio, "qty": qty, "size": monto}
        e["capital"] -= monto
        print(f"  {c('●  COMPRA', 'verde')}  {c(sym,'bold')}  "
              f"{qty:.6f} unidades @ ${precio:>12,.4f}  "
              f"({c(razon,'amarillo')})  [{ts()}]")

    elif accion == "cierre" and e["posicion"]:
        pos    = e["posicion"]
        salida = pos["qty"] * precio
        profit = salida - pos["size"]
        e["capital"] += salida
        e["trades"].append(profit)
        if profit >= 0:
            e["wins"] += 1
        icono  = c("▲  CIERRE", "verde") if profit >= 0 else c("▼  CIERRE", "rojo")
        res    = c(f"{profit:+.2f} USDT", "verde" if profit >= 0 else "rojo")
        cap    = c(f"(capital: ${e['capital']:,.2f})", "gris")
        print(f"  {icono}   {c(sym,'bold')}  @ ${precio:>12,.4f}  "
              f"resultado: {res}  {cap}  [{ts()}]  — {razon}")
        e["posicion"] = None

def imprimir_resumen(final=False):
    titulo = "RESUMEN FINAL" if final else "RESUMEN PARCIAL"
    elapsed = str(datetime.now() - inicio_global).split(".")[0]
    print()
    print(c("╔" + "═"*62 + "╗", "cyan"))
    print(c(f"║  {titulo} — tiempo corriendo: {elapsed}".ljust(63) + "║", "cyan"))
    print(c("╠" + "═"*62 + "╣", "cyan"))

    total_pnl = 0.0
    for par in PARES:
        e   = estado[par]
        sym = par.split("/")[0]
        pnl = e["capital"] - CAPITAL_INI
        n   = len(e["trades"])
        wr  = f"{e['wins']/n*100:.0f}%" if n > 0 else " — "
        pnl_str = c(f"{pnl:>+8.2f}", "verde" if pnl >= 0 else "rojo")
        pct_str = c(f"({pnl/CAPITAL_INI*100:>+.2f}%)", "verde" if pnl >= 0 else "rojo")
        pos_str = c("  [pos. abierta]", "amarillo") if e["posicion"] else ""
        print(c("║  ", "cyan") +
              f"{c(sym.ljust(5),'bold')}  "
              f"${e['capital']:>9,.2f}  "
              f"P&L: {pnl_str} {pct_str}  "
              f"Ops: {n:>3}  WR: {wr:>4}"
              f"{pos_str}")
        total_pnl += pnl

    print(c("╠" + "═"*62 + "╣", "cyan"))
    total_pct = total_pnl / (CAPITAL_INI * len(PARES)) * 100
    col_tot   = "verde" if total_pnl >= 0 else "rojo"
    print(c("║  ", "cyan") +
          f"{'TOTAL COMBINADO'.ljust(16)}  "
          f"P&L: {c(f'{total_pnl:>+8.2f} USDT', col_tot)}  "
          f"{c(f'({total_pct:>+.2f}% sobre ${CAPITAL_INI*len(PARES):,.0f})', col_tot)}")
    print(c("╚" + "═"*62 + "╝", "cyan"))
    print()

def main():
    print(c("\n╔" + "═"*62 + "╗", "cyan"))
    print(c("║    SÚPER SIMULADOR — BYBIT TESTNET                         ║", "bold"))
    print(c("║    EMA 9/21 · BTC · ETH · SOL · DOGE · 5 minutos           ║", "cyan"))
    print(c("╠" + "═"*62 + "╣", "cyan"))
    print(c("║", "cyan") + f"  Capital por moneda : ${CAPITAL_INI:,.0f}  (total: ${CAPITAL_INI*len(PARES):,.0f} virtuales)")
    print(c("║", "cyan") + f"  Riesgo por op.     : {RIESGO_OP*100:.0f}%  del capital disponible")
    print(c("║", "cyan") + f"  Stop Loss          : −{STOP_LOSS*100:.0f}%   |   Take Profit: +{TAKE_PROFIT*100:.0f}%")
    print(c("║", "cyan") + f"  Estratosférico     : Cruce EMA {EMA_RAPIDA} / EMA {EMA_LENTA}")
    print(c("║", "cyan") +  "  Modo               : BYBIT TESTNET — 100% libre de bloqueos")
    print(c("╚" + "═"*62 + "╝\n", "cyan"))

    ciclo = 0
    while True:
        try:
            ciclo += 1
            print(c(f"── Ciclo #{ciclo}  {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} " + "─"*28, "amarillo"))

            for par in PARES:
                d = analizar(par)
                if d:
                    sym       = par.split("/")[0]
                    tend_col  = "verde" if "alcista" in d["tendencia"] else "rojo"
                    pos_info  = ""
                    if estado[par]["posicion"]:
                        p      = estado[par]["posicion"]
                        pct    = (d["precio"] - p["entry"]) / p["entry"] * 100
                        pc     = "verde" if pct >= 0 else "rojo"
                        pos_info = c(f"  [abierta {pct:+.2f}%]", pc)
                    print(f"  {c(sym.ljust(5),'bold')}  "
                          f"${d['precio']:>12,.4f}  "
                          f"EMA{EMA_RAPIDA}: {d['ema9']:>10,.4f}  "
                          f"EMA{EMA_LENTA}: {d['ema21']:>10,.4f}  "
                          f"{c(d['tendencia'], tend_col)}"
                          f"{pos_info}")
                    operar(par, d)
                time.sleep(0.4)

            if ciclo % 20 == 0:
                imprimir_resumen()
            else:
                def cap_str(p):
                    cap = estado[p]['capital']
                    col = 'verde' if cap >= CAPITAL_INI else 'rojo'
                    return f"{c(p.split('/')[0],'bold')}: {c(f'${cap:,.0f}', col)}"
                caps = "  ".join(cap_str(p) for p in PARES)
                print(f"\n  Capitales → {caps}\n")

            print(c(f"  Próximo ciclo en {INTERVALO_SEG}s...\n", "gris"))
            time.sleep(INTERVALO_SEG)

        except KeyboardInterrupt:
            imprimir_resumen(final=True)
            break
        except Exception as ex:
            print(f"  {c('Error inesperado:', 'rojo')} {ex}")
            time.sleep(30)

if __name__ == "__main__":
    main()
