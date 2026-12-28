# ==================== V61.2 IDEA MADRE PARTE 1 - SIN CANDADO GENERAL + 8 POR MONEDA + REGIMEN ANTICIPADO ====================
# V61.2: SIN FRENO GENERAL 40/40. CADA BESTIA CAZA EN SU REGIMEN.
# SOLO 8 MOJARRAS POR MONEDA. MADRES LIBRES EN SU REGIMEN.
# BAJISTA_SUAVE ANTICIPADO: precio < EMA200 + RSI1H < 50 + cambio24 <= -0.3%
# FIX V61.2 PARTE 1 - LOBO:
# FIX 1: LINEAL_MUERTO tiene prioridad si ADX<12. No parpadea a BAJISTA_SUAVE.
# FIX 2: SHORT en BAJISTA_SUAVE exige ADX>=15. Sin fuerza no hay SHORT.
# FIX 3: REG_CONFIRMADO / REG_PENDIENTE para confirmacion 2 vueltas en Parte 2.
# FIX 4 V61.2 RANGOS NEGRAS ESCALABLE: detectar_SHORT_sym y LOBO_NEGRO leen RANGOS_DESDE_HASTA de arriba, no 20-68 / 30-70 fijo.
# FIXES FIJADOS CON LOBO: SOLO BTC Y BNB / CUPO 4+4 TECHO 8 POR MONEDA / BAJISTA_SUAVE REORDENADO ANTES DEL BAJISTA_FUERTE GENERICO
# RATA_NEGRA 65-70 / SL TODAS LAS NEGRAS -1.5% / COMPOUND MOJARRA $10 A $20 A LOS $100 DE PROFIT / PROXY SOLO POR VARIABLE DE ENTORNO
# FIX RSI: EXTREMOS 5 Y 92 EN rsi_calc, NO 32 Y 68 / SUPERVIVENCIA LEE RSI 7 COMO EL DASHBOARD, NO 14
import os, json, threading, time, requests, math
from datetime import datetime
from flask import Flask, render_template_string, jsonify, request
import telebot
from telebot import types
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Argentina/Buenos_Aires")
except:
    import pytz; TZ = pytz.timezone('America/Argentina/Buenos_Aires')
try:
    from binance.client import Client; BINANCE_LIB = True
except:
    BINANCE_LIB = False

TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN") or "dummy_token_for_build"
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

def clean_key(v):
    if not v: return ""
    return str(v).strip().replace('"','').replace("'","").replace("\n","").replace("\r","").strip()

BINANCE_API_KEY = clean_key(os.getenv("BINANCE_API_KEY") or os.getenv("BINANCE_TESTNET_API_KEY"))
BINANCE_API_SECRET = clean_key(os.getenv("BINANCE_API_SECRET") or os.getenv("BINANCE_TESTNET_SECRET_KEY") or os.getenv("BINANCE_TESTNET_API_SECRET"))
IS_TESTNET = (os.getenv("BINANCE_TESTNET", "False") or "False").lower().strip() == "true"
WEB_URL = os.getenv("WEB_URL", "https://bot-v22.onrender.com").strip().rstrip("/")

# --- FIX: SOLO BTC Y BNB PARA ARRANCAR ---
MONEDAS_ACTIVAS = ["BTCUSDT", "BNBUSDT"]
TP_BASE_V594 = 0.5
TP_RESCATE_V594 = 0.3
HORAS_RESCATE_V594 = 12
CICLO_VUELTA_H = 6
TP_FIJO_LOBO = 1.2
TP_FIJO_TIBURON_MIN = 5.0
TP_FIJO_TIBURON_MAX = 10.0
TP_FIJO_RATA = 0.8
TP_FIJO_KRAKEN = 3.0

# --- V61.2 CUPO POR MONEDA - SOLO MOJARRAS ---
MAX_MOJARRAS_POR_MONEDA_V612 = 8
# --- FIX CUPO 4+4 CON TECHO DE 8 POR MONEDA ---
TOPES_POR_BESTIA_V612 = {
    "MOJARRA": 4,
    "MOJARRITA": 4,
    "MOJARRA_NEGRA": 4,
    "PIRANA_BLANCA": 4,
    "PIRANA": 4,
    "PIRANA_NEGRA": 4,
    "PIRAÑA_NEGRA": 4,
    "RATITA": 4,
    "RATITA_BLANCA": 4,
    "RATITA_NEGRA": 4,
    "RATA": 4,
    "RATA_NEGRA": 4,
    "LOBO": 3,
    "LOBO_NEGRO": 3,
    "TIBURON": 2,
    "TIBURON_NEGRO": 2,
    "KRAKEN": 1,
    "MOJARRITA_SUPERVIVENCIA": 4,
}
CORTE_HORAS_V614 = 24
CORTE_HORAS_CRASH_V614 = 36
TP_RESCATE_PISO_V614 = 0.2

CANDIDATAS = ["ETHUSDT","SOLUSDT","DOGEUSDT","ADAUSDT","LINKUSDT","DOTUSDT","LTCUSDT","TRXUSDT","MATICUSDT","SHIBUSDT","PEPEUSDT","SUIUSDT","APTUSDT","ARBUSDT","OPUSDT","NEARUSDT","FILUSDT","INJUSDT","BONKUSDT"]
MAX_MONEDAS = 40
META_PROFIT_PARA_EXPANDIR = 100.0
META_TP_PARA_EXPANDIR = META_PROFIT_PARA_EXPANDIR
CONTADOR_TP_EXPANSION = 0.0
TANQUE_POR_MONEDA = 2.0
TANQUE_BNB_USDT = 50.0
TANQUE_BNB_MIN = 5.0
TANQUE_BNB_RECARGA = 8.0
TANQUE = TANQUE_BNB_USDT
MOJARRA_USDT = 10.0
MOJARRA_USDT_VIEJA = 350.0
TRAILING_CONFIG = {
    "TIBURON": {"activacion": 2.5, "trailing": 1.5, "activo": False},
    "TIBURON_NEGRO": {"activacion": 2.5, "trailing": 1.5, "activo": False},
    "LOBO": {"activacion": 1.0, "trailing": 0.8, "activo": False},
    "LOBO_NEGRO": {"activacion": 1.0, "trailing": 0.8, "activo": False},
    "RATA": {"activacion": 1.0, "trailing": 0.8, "activo": False},
    "RATA_NEGRA": {"activacion": 1.0, "trailing": 0.8, "activo": False},
    "RATITA": {"activacion": 0.8, "trailing": 0.6, "activo": False},
    "RATITA_BLANCA": {"activacion": 0.8, "trailing": 0.6, "activo": False},
    "RATITA_NEGRA": {"activacion": 0.8, "trailing": 0.6, "activo": False},
    "PIRANA_BLANCA":{"activacion": 0.6, "trailing": 0.5, "activo": False},
    "PIRANA_NEGRA": {"activacion": 0.6, "trailing": 0.5, "activo": False},
    "MOJARRA": {"activo": False},
    "MOJARRITA": {"activo": False},
    "MOJARRA_NEGRA":{"activo": False},
    "KRAKEN": {"activo": False},
}
COMISION_TOTAL = 0.15
FILTRO_NETO_MIN = 0.5
FILTRO_NETO_MIN_MOJARRA = 0.10
MOJARRITA_NIVELES = [20, 16, 12, 8, 3]
DISTANCIA_CARDUMEN_PCT = 0
DISTANCIA_PIRANA_PCT = 0
DISTANCIA_MOJARRA_PCT = 0
DISTANCIA_MOJARRA_NEGRA_PCT = 0
DISTANCIA_PIRANA_NEGRA_PCT = 0
DISTANCIA_EXCLUSIVA_PCT = 0
ESTADO_PIRANA = {}
ESTADO_PIRANA_NEGRA = {}
BANDAS_TIEMPO_FUERA = {}
ESCAPE_BLOCK = {}
ESCAPES_TIMELINE = []
PAUSA_GLOBAL_HASTA = 0
BTC_PRECIOS_15M = []
TIEMPO_BLOQUEO_MONEDA = 7200
TIEMPO_PAUSA_PANICO = 1800
EVOLUCION_NIVEL_NEGRA = {}
CONTADOR_NEGRA_POR_REGIMEN = {}
BAJISTA_PROFUNDO_HASTA = 0
BLOQUEO_LONG_TOTAL_HASTA = 0
BAJISTA_PROFUNDO_POR_MONEDA = {}
BLOQUEO_LONG_POR_MONEDA = {}
CONTADOR_SL_NEGRA_SEGUIDOS = 0

def is_moneda_bloqueada(sym): return False
def registrar_escape(sym): return True
def hay_pausa_global(): return False
def es_bajista_profundo_activo(sym=None): return False
def es_bloqueo_long_total(sym=None):
    if sym:
        reg = ESTADO.get("regimenes",{}).get(sym,"").split()[0]
        return reg in ["BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"]
    return False

def btc_crash_15m(umbral=-2.5):
    try:
        if len(BTC_PRECIOS_15M) < 2: return False
        ahora = time.time()
        recientes = [(p,t) for p,t in BTC_PRECIOS_15M if ahora - t < 900]
        if len(recientes) < 2: return False
        p_viejo = recientes[0][0]; p_nuevo = recientes[-1][0]
        if p_viejo == 0: return False
        caida = (p_nuevo - p_viejo)/p_viejo*100
        return caida <= umbral
    except: return False

TIEMPO_FUERA_NORMAL = 720
TIEMPO_FUERA_BAJISTA = 360
CANDIDATAS_CACHE = {"_ultimo_scan": 0, "_aviso_meta": 0, "proxima": None}
TIEMPO_ESCANEO_CANDIDATAS = 600
KRAKEN_SL_COUNT = 0
KRAKEN_BLOQUEO_HASTA = 0
CONTADOR_POR_REGIMEN = {}
EVOLUCION_NIVEL = {}
REG_ANT = {}
REG_CONFIRMADO = {}
REG_PENDIENTE = {}
ESTRATEGIAS_V45 = {
    "MOJARRA": {"tf": "1m", "desc": "MOJARRA 0.5% LONG LINEAL_MUERTO 52/58/65 V61.2 IDEA MADRE DESDE 52 HASTA 65","rango_tp": (0.5, 0.5), "sl_neto": -2.5, "max_dia": 300,"cooldown": 15, "cooldown_rec": 15,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.5},
    "MOJARRITA": {"tf": "5m", "desc": "MOJARRITA 0.5% LINEAL_MUERTO V61.2 5-28 x1 DESDE 3 HASTA 28","rango_tp": (0.5, 0.5), "sl_neto": -1.5, "max_dia": 200,"cooldown": 15, "cooldown_rec": 15,"mercado_ideal": "LINEAL_MUERTO", "tp_fijo_banda": 0.5},
    "PIRANA_BLANCA": {"tf": "3m", "desc": "PIRANA BLANCA 0.8% FIJO LONG V61.2 DESDE 36 HASTA 45","rango_tp": (0.8, 0.8), "sl_neto": -2.8, "max_dia": 150,"cooldown": 90, "cooldown_rec": 90,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATITA": {"tf": "5m", "desc": "RATITA 0.8% FIJO LONG V61.2 DESDE 30 HASTA 35","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 40,"cooldown": 120, "cooldown_rec": 120,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATITA_BLANCA": {"tf": "5m", "desc": "RATITA BLANCA 0.8% FIJO LONG V61.2 DESDE 30 HASTA 35","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 40,"cooldown": 120, "cooldown_rec": 120,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATA": {"tf": "5m", "desc": "Madre RATA 0.8% FIJO LONG V61.2 DESDE 22 HASTA 30","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 30,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "LOBO": {"tf": "1h", "desc": "Madre LOBO 1.2% FIJO LONG V61.2 DESDE 48 HASTA 62","rango_tp": (1.2, 1.2), "sl_neto": -5.0, "max_dia": 100,"cooldown": 300, "cooldown_rec": 300,"mercado_ideal": "ALCISTA", "tp_fijo_banda": 1.2},
    "TIBURON": {"tf": "1d", "desc": "Madre TIBURON 5-10% FIJO LONG V61.2 DESDE 60 HASTA 80","rango_tp": (5.0, 10.0), "sl_neto": -8.0, "max_dia": 2,"cooldown": 14400, "cooldown_rec": 14400,"mercado_ideal": "ALCISTA_FUERTE"},
    "TIBURON_NEGRO": {"tf": "1d", "desc": "TIBURON NEGRO 5-10% FIJO SHORT V61.2 DESDE 75 HASTA 90","rango_tp": (5.0, 10.0), "sl_neto": -1.5, "max_dia": 2,"cooldown": 14400, "cooldown_rec": 14400,"mercado_ideal": "CRASH"},
    "KRAKEN": {"tf": "1h", "desc": "Madre KRAKEN 3% FIJO LONG REBOTE V61.2 DESDE 20 HASTA 32","rango_tp": (3.0, 3.0), "sl_neto": -8.0, "max_dia": 2,"cooldown": 3600, "cooldown_rec": 3600,"mercado_ideal": "CRASH"},
    "MOJARRA_NEGRA": {"tf": "5m", "desc": "MOJARRA NEGRA 0.3-0.5% SHORT V61.2 DESDE 52 HASTA 68","rango_tp": (0.3, 0.5), "sl_neto": -1.5, "max_dia": 200,"cooldown": 60, "cooldown_rec": 60,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.3},
    "PIRANA_NEGRA": {"tf": "5m", "desc": "PIRANA NEGRA 0.8% FIJO SHORT V61.2 DESDE 53 HASTA 68","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 600, "cooldown_rec": 600,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.8},
    "RATA_NEGRA": {"tf": "5m", "desc": "RATA NEGRA 0.8% FIJO SHORT V61.2 DESDE 65 HASTA 70","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "BAJISTA_FUERTE", "tp_fijo_banda": 0.8},
    "RATITA_NEGRA": {"tf": "5m", "desc": "RATITA NEGRA 0.8% FIJO SHORT V61.2 DESDE 63 HASTA 67","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.8},
    "LOBO_NEGRO": {"tf": "1h", "desc": "LOBO NEGRO 1.2% FIJO SHORT V61.2 DESDE 70 HASTA 85","rango_tp": (1.2, 1.2), "sl_neto": -1.5, "max_dia": 100,"cooldown": 300, "cooldown_rec": 300,"mercado_ideal": "BAJISTA_FUERTE", "tp_fijo_banda": 1.2},
}
ESTRATEGIAS_V45["PIRANA"] = ESTRATEGIAS_V45["PIRANA_BLANCA"]
ESTRATEGIAS_V45["PIRAÑA_NEGRA"] = ESTRATEGIAS_V45["PIRANA_NEGRA"]
BLANCAS = {"MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA","LOBO","TIBURON"}
NEGRAS = {"MOJARRA_NEGRA","PIRANA_NEGRA","PIRAÑA_NEGRA","RATITA_NEGRA","RATA_NEGRA","LOBO_NEGRO","KRAKEN","TIBURON_NEGRO"}
MADRES_LIBRES_V52 = {"LOBO","TIBURON","KRAKEN","LOBO_NEGRO","TIBURON_NEGRO"}

RANGOS_DESDE_HASTA = {
    "MOJARRA": (52, 68),
    "MOJARRITA": (3, 28),
    "RATA": (22, 30),
    "PIRANA_BLANCA": (36, 45),
    "RATITA_BLANCA": (30, 35),
    "RATITA": (30, 35),
    "LOBO": (48, 62),
    "TIBURON": (60, 80),
    "MOJARRA_NEGRA": (52, 68),
    "PIRANA_NEGRA": (53, 68),
    "RATITA_NEGRA": (63, 67),
    "RATA_NEGRA": (65, 70),
    "LOBO_NEGRO": (70, 85),
    "TIBURON_NEGRO": (75, 90),
    "KRAKEN": (20, 32),
}

def candado(est, regimen, sym=None):
    r = regimen.split()[0] if regimen else "LINEAL"
    if r == "BAJISTA": r = "BAJISTA_FUERTE"
    if est == "MOJARRITA_SUPERVIVENCIA": return r in ["BAJISTA_SUAVE", "BAJISTA_FUERTE", "CRASH", "SUPERVIVENCIA"]
    if r == "LINEAL_MUERTO": return est in ["MOJARRA","MOJARRITA"]
    if r == "LINEAL": return est in ["MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA"]
    if r == "ALCISTA": return est in ["MOJARRA","PIRANA_BLANCA","RATITA_BLANCA","RATITA","RATA","LOBO"]
    if r == "ALCISTA_FUERTE": return est in ["MOJARRA","PIRANA_BLANCA","RATITA_BLANCA","RATITA","RATA","LOBO","TIBURON"]
    if r == "BAJISTA_SUAVE":
        return est in ["MOJARRA_NEGRA","PIRANA_NEGRA","PIRAÑA_NEGRA","RATITA_NEGRA","MOJARRITA_SUPERVIVENCIA"]
    if r in ["BAJISTA_FUERTE","CRASH"]:
        return est in ["MOJARRA_NEGRA","PIRANA_NEGRA","PIRAÑA_NEGRA","RATITA_NEGRA","RATA_NEGRA","LOBO_NEGRO","TIBURON_NEGRO","KRAKEN","MOJARRITA_SUPERVIVENCIA"]
    if r == "SUPERVIVENCIA": return est in ["MOJARRITA_SUPERVIVENCIA"]
    return True

def tp_rescate_escalonado(pos):
    try:
        dt_entry = pos.get("hora") or pos.get("timestamp")
        if isinstance(dt_entry, str):
            try: dt_entry = datetime.fromisoformat(dt_entry).timestamp()
            except: dt_entry = time.time()
        horas = (time.time() - float(dt_entry))/3600
    except:
        horas = 0
    if horas >= 18:
        pos["es_rescate"] = True
        pos["cartel_rescate"] = f"RESCATE 18H {horas:.1f}H -> TP 0.2% PISO COMISION"
        return TP_RESCATE_PISO_V614
    if horas >= 12:
        pos["es_rescate"] = True
        pos["cartel_rescate"] = f"RESCATE 12H {horas:.1f}H -> TP 0.3%"
        return TP_RESCATE_V594
    return TP_RESCATE_V594

def get_tp_variable_mojarra(pos):
    try:
        dt_entry = pos.get("hora") or pos.get("timestamp") or pos.get("dt")
        if isinstance(dt_entry, str):
            try:
                dt_entry = datetime.fromisoformat(dt_entry).timestamp()
            except:
                dt_entry = time.time()
        horas = (time.time() - float(dt_entry))/3600
    except:
        horas = 0
    if horas >= 18:
        pos["es_rescate"] = True
        pos["cartel_rescate"] = f"RESCATE 18H {horas:.1f}H -> TP 0.2% PISO"
        return TP_RESCATE_PISO_V614
    if horas >= 12:
        pos["es_rescate"] = True
        pos["cartel_rescate"] = f"RESCATE 12H {horas:.1f}H -> TP 0.3%"
        return TP_RESCATE_V594
    pos["es_rescate"] = False
    return TP_BASE_V594

def es_rango_exclusivo_FIX(sym, precio_nuevo): return True
def get_usdt_compound_mojarra(balance_actual):
    try:
        profit = max(0.0, balance_actual - 10000.0)
        return 20.0 if profit >= 100.0 else 10.0
    except: return 10.0

def contar_total_real_V614():
    total = 0
    try:
        for uid in POSICIONES_ABIERTAS:
            for p in POSICIONES_ABIERTAS[uid]:
                total += 1
    except: pass
    return total

# --- FIX CUPO 4+4 CON TECHO DE 8 POR MONEDA ---
def puede_abrir_V614(sym, estrategia):
    if estrategia == "PIRAÑA_NEGRA":
        estrategia = "PIRANA_NEGRA"
    count_sym = 0
    count_bestia = 0
    try:
        for uid in POSICIONES_ABIERTAS:
            for p in POSICIONES_ABIERTAS[uid]:
                if p.get("symbol") != sym:
                    continue
                count_sym += 1
                est_p = p.get("estrategia")
                if est_p == "PIRAÑA_NEGRA":
                    est_p = "PIRANA_NEGRA"
                if est_p == estrategia:
                    count_bestia += 1
    except: pass
    if count_sym >= MAX_MOJARRAS_POR_MONEDA_V612:
        return False, f"{count_sym}/8 EN {sym} - TECHO POR MONEDA, ESPERA QUE CIERRE UNA"
    tope = TOPES_POR_BESTIA_V612.get(estrategia, 4)
    if count_bestia >= tope:
        return False, f"{count_bestia}/{tope} {estrategia} EN {sym} - TOPE, ESPERA QUE CIERRE UNA"
    return True, "OK"

def contar_inmortal_40():
    return contar_total_real_V614(), {}

def puede_abrir_inmortal(sym):
    return puede_abrir_V614(sym, "MOJARRA")

def cierre_market_cambio(sym, reg_nuevo, reg_viejo_override=None):
    try:
        reg_nuevo_simple = reg_nuevo.split()[0] if reg_nuevo else ""
        if reg_nuevo_simple == "BAJISTA": reg_nuevo_simple = "BAJISTA_FUERTE"
        reg_viejo_simple = (reg_viejo_override.split()[0] if reg_viejo_override else REG_ANT.get(sym,"")).split()[0]
        if reg_viejo_simple == "BAJISTA": reg_viejo_simple = "BAJISTA_FUERTE"
        if not reg_viejo_simple: return
        for uid in POSICIONES_ABIERTAS:
            for pos in POSICIONES_ABIERTAS[uid]:
                if pos.get("symbol")!=sym: continue
                est = pos.get("estrategia","")
                if est in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]: continue
                if reg_viejo_simple in ["ALCISTA","ALCISTA_FUERTE"] and reg_nuevo_simple in ["BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"]:
                    if est in ["LOBO","TIBURON","RATA","PIRANA_BLANCA","RATITA_BLANCA","RATITA"]:
                        if pos.get("profit_pct",0) < 0:
                            pos["es_rescate"] = True
                            pos["tp_original"] = pos.get("tp", TP_FIJO_LOBO)
                            pos["dt_rescate"] = time.time()
                if reg_viejo_simple in ["BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"] and reg_nuevo_simple in ["ALCISTA","ALCISTA_FUERTE","LINEAL"]:
                    if est in ["LOBO_NEGRO","TIBURON_NEGRO","RATA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA"]:
                        if pos.get("profit_pct",0) < 0:
                            pos["es_rescate"] = True
                            pos["tp_original"] = pos.get("tp", TP_FIJO_LOBO)
                            pos["dt_rescate"] = time.time()
    except Exception as e: print(f"Error cierre V61: {e}")
    return
def cierre_forzado_por_candado(): return

def reset_si_cambio_regimen(sym, reg_nuevo):
    global CONTADOR_POR_REGIMEN, EVOLUCION_NIVEL, REG_ANT
    reg_nuevo_simple = reg_nuevo.split()[0]
    reg_ant = REG_ANT.get(sym, "")
    if reg_ant and reg_ant!= reg_nuevo_simple:
       if {reg_ant, reg_nuevo_simple} <= {"LINEAL", "LINEAL_MUERTO"}:
           EVOLUCION_NIVEL.setdefault(sym, {})[reg_nuevo_simple] = EVOLUCION_NIVEL.get(sym, {}).get(reg_ant, 1)
       EVOLUCION_NIVEL.setdefault(sym, {})[reg_nuevo_simple] = EVOLUCION_NIVEL.get(sym, {}).get(reg_nuevo_simple, 1)
    REG_ANT[sym] = reg_nuevo_simple

def registrar_caza_V51(sym, estrategia, regimen):
    global CONTADOR_POR_REGIMEN, EVOLUCION_NIVEL
    if sym not in CONTADOR_POR_REGIMEN: CONTADOR_POR_REGIMEN[sym] = {}
    if regimen not in CONTADOR_POR_REGIMEN[sym]: CONTADOR_POR_REGIMEN[sym][regimen] = {}
    if sym not in EVOLUCION_NIVEL: EVOLUCION_NIVEL[sym] = {}
    if regimen not in EVOLUCION_NIVEL[sym]: EVOLUCION_NIVEL[sym][regimen] = 1
    CONTADOR_POR_REGIMEN[sym][regimen][estrategia] = CONTADOR_POR_REGIMEN[sym][regimen].get(estrategia, 0) + 1
def candado_evolucion_V51(sym, estrategia, regimen): return False
def registrar_caza_negra_V56_4(sym, estrategia, regimen):
    global CONTADOR_NEGRA_POR_REGIMEN, EVOLUCION_NIVEL_NEGRA
    reg_simple = regimen.split()[0]
    if reg_simple == "BAJISTA": reg_simple = "BAJISTA_FUERTE"
    if reg_simple not in ["BAJISTA_SUAVE", "BAJISTA_FUERTE", "CRASH"]: return
    if sym not in CONTADOR_NEGRA_POR_REGIMEN: CONTADOR_NEGRA_POR_REGIMEN[sym] = {}
    if reg_simple not in CONTADOR_NEGRA_POR_REGIMEN[sym]: CONTADOR_NEGRA_POR_REGIMEN[sym][reg_simple] = {}
    if sym not in EVOLUCION_NIVEL_NEGRA: EVOLUCION_NIVEL_NEGRA[sym] = {}
    if reg_simple not in EVOLUCION_NIVEL_NEGRA[sym]: EVOLUCION_NIVEL_NEGRA[sym][reg_simple] = 1
    CONTADOR_NEGRA_POR_REGIMEN[sym][reg_simple][estrategia] = CONTADOR_NEGRA_POR_REGIMEN[sym][reg_simple].get(estrategia, 0) + 1
def candado_evolucion_negra_V56_4(sym, estrategia, regimen): return False
def activar_kraken_stradivarius_V56_4(motivo="2 SL", sym=None): print(f"V61.2 {sym or 'GLOBAL'} {motivo} - Sin bloqueo global")

MAPA_ANIDADO_V50_9 = {
    "LINEAL_MUERTO": ["MOJARRA", "MOJARRITA"],
    "LINEAL": ["MOJARRA", "PIRANA_BLANCA", "RATITA_BLANCA", "RATA"],
    "ALCISTA": ["MOJARRA", "PIRANA_BLANCA","RATITA_BLANCA","RATITA", "RATA", "LOBO"],
    "ALCISTA_FUERTE": ["MOJARRA", "PIRANA_BLANCA","RATITA_BLANCA","RATITA", "RATA", "LOBO", "TIBURON"],
    "BAJISTA_SUAVE": ["MOJARRA_NEGRA", "PIRANA_NEGRA", "RATITA_NEGRA", "MOJARRITA_SUPERVIVENCIA"],
    "BAJISTA_FUERTE": ["MOJARRA_NEGRA", "PIRANA_NEGRA", "RATITA_NEGRA", "RATA_NEGRA", "LOBO_NEGRO", "MOJARRITA_SUPERVIVENCIA"],
    "BAJISTA": ["MOJARRA_NEGRA", "PIRANA_NEGRA", "RATITA_NEGRA", "RATA_NEGRA", "LOBO_NEGRO", "MOJARRITA_SUPERVIVENCIA"],
    "CRASH": ["MOJARRA_NEGRA", "PIRANA_NEGRA", "RATITA_NEGRA", "RATA_NEGRA", "LOBO_NEGRO", "TIBURON_NEGRO", "KRAKEN", "MOJARRITA_SUPERVIVENCIA"],
    "SUPERVIVENCIA": ["MOJARRITA_SUPERVIVENCIA"]
}
MAPA_ESTRATEGIA = {
"LINEAL_MUERTO": "01 LINEAL_MUERTO - MOJARRA 52/58/65 + MOJARRITA 5-28 RSI TP 0.5%->12H 0.3% V61.2 INMORTAL 8 POR MONEDA DESDE-HASTA",
"LINEAL": "02 GREEN - MOJARRA -> PIRANA_BLANCA 36-45 -> RATITA_BLANCA 30-35 -> RATA 22-30 0.8% FIJO V61.2",
"ALCISTA": "REGIMEN 3 - LOBO 1.2% FIJO V61.2 SIN FILTRO FALSO 48-62",
"ALCISTA_FUERTE": "REGIMEN 4 - LOBO 1.2% 48-62 + TIBURON 5-10% 60-80 FIJO V61.2 SIN FALSO",
"BAJISTA_SUAVE": "REGIMEN BAJISTA_SUAVE - MOJARRA_NEGRA + PIRANA_NEGRA + RATITA_NEGRA SHORT V61.2 IDEA MADRE AL REVES",
"BAJISTA_FUERTE": "REGIMEN BAJISTA_FUERTE - RATA_NEGRA + LOBO_NEGRO 1.2% FIJO SHORT V61.2",
"BAJISTA": "REGIMEN BAJISTA_FUERTE - RATA_NEGRA + LOBO_NEGRO 1.2% FIJO SHORT V61.2",
"CRASH": "REGIMEN 6 CRASH - TIBURON_NEGRO 5-10% 75-90 FIJO + KRAKEN 3% 20-32 FIJO V61.2",
"SUPERVIVENCIA": "SUPERVIVENCIA V61.2 RANURA 20-3 DISTRIBUIDA REAL RSI 20/17/14/11/8/5/3 DESDE-HASTA"
}
ESTRATEGIAS_V45["MOJARRITA_SUPERVIVENCIA"] = {
    "nombre": "MOJARRITA_SUPERVIVENCIA", "riesgo": 0.05, "tp": 0.008, "sl": 0.015,
    "rsi_compra": 20, "rsi_venta": 60, "tipo": "SCALP_SUPERVIVENCIA", "cap": 0.25, "reciclable": 1
}
ULTIMO_SCANNER_V58 = 0
TOP_MONEDAS_V58 = []
TIEMPO_SCANNER_V58 = 300
def calcular_score_v58(adx, rsi, atr, vol):
    if rsi > 85: return -1000
    score_rsi = 25 if 45 <= rsi <= 55 else (15 if 40 <= rsi <= 60 else 0)
    score = (adx * 1.5) + score_rsi + (atr * 100 * 0.30) + (vol * 15)
    if vol < 0.90: score -= 20
    return score
def scanner_mejor_oportunidad_v58():
    global ULTIMO_SCANNER_V58, TOP_MONEDAS_V58
    ahora = time.time()
    if ahora - ULTIMO_SCANNER_V58 < TIEMPO_SCANNER_V58: return TOP_MONEDAS_V58
    scores = []
    for symbol in MONEDAS_ACTIVAS:
        try:
            velas = get_velas(symbol, "5m", 100)
            if not velas or len(velas.get("closes", [])) < 50: continue
            closes = velas.get("closes", [])
            if len(closes) < 30: continue
            rsi_v = rsi_calc(closes, 14)
            if rsi_v > 85: continue
            try: adx_v = adx_calc(velas["highs"], velas["lows"], closes, 14)
            except: adx_v = 20
            try: atr_v = atr_calc(velas, 14)
            except: atr_v = 0.5
            vol_v = 1.0
            if 3 <= rsi_v <= 20:
                reg = ESTADO.get("regimenes",{}).get(symbol,"").split()[0]
                if reg in ["BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH","SUPERVIVENCIA"]:
                    score = 999
                    scores.append((symbol, score, {"adx":adx_v,"rsi":rsi_v,"atr":atr_v,"vol":vol_v, "tipo":"SUPERVIVENCIA_RANURA"}))
                    continue
            score = calcular_score_v58(adx_v, rsi_v, atr_v, vol_v)
            scores.append((symbol, score, {"adx":adx_v,"rsi":rsi_v,"atr":atr_v,"vol":vol_v}))
        except: continue
    scores.sort(key=lambda x: x[1], reverse=True)
    TOP_MONEDAS_V58 = scores[:2] if scores else TOP_MONEDAS_V58
    ULTIMO_SCANNER_V58 = ahora
    return TOP_MONEDAS_V58
def get_mejor_estrategia_v58(symbol, rsi_5m, adx, atr, regimen):
    if 18 <= rsi_5m <= 20: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":20,"cap":0.35,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRA"}
    if 15 <= rsi_5m <= 17: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":17,"cap":0.25,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRITA"}
    if 12 <= rsi_5m <= 14: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":14,"cap":0.35,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRA"}
    if 9 <= rsi_5m <= 11: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":11,"cap":0.25,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRITA"}
    if 6 <= rsi_5m <= 8: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":8,"cap":0.35,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRA"}
    if 3 <= rsi_5m <= 5: return {"nombre":"MOJARRITA_SUPERVIVENCIA","nivel":5,"cap":0.25,"tp":[0.003,0.005,0.008],"reciclable":1,"tipo":"MOJARRA"}
    return None
def es_mercado_supervivencia(symbol="BTCUSDT"):
    try:
        velas = get_velas(symbol, "1h", 50)
        if not velas or len(velas.get("closes", [])) < 30: return False
        closes = velas.get("closes", [])
        if len(closes) < 24: return False
        var_24h = abs(closes[-1] - closes[-24]) / closes[-24] if closes[-24]!=0 else 0
        rsi_val = rsi_calc(closes, 14)
        return var_24h < 0.006 and 40 < rsi_val < 60
    except: return False
def senal_mojarrita_supervivencia(symbol):
    try:
        reg = ESTADO.get("regimenes",{}).get(symbol,"").split()[0]
        if reg not in ["BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH","SUPERVIVENCIA"]: return None
        velas = get_velas(symbol, "5m", 100)
        if not velas: return None
        closes = velas.get("closes", [])
        # FIX: RSI 7 COMO EL DASHBOARD, NO 14
        rsi_v = rsi_calc(closes, 7)
        if 18 <= rsi_v <= 20: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":20,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 15 <= rsi_v <= 17: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":17,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRITA"}
        if 12 <= rsi_v <= 14: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":14,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 9 <= rsi_v <= 11: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":11,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRITA"}
        if 6 <= rsi_v <= 8: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":8,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 3 <= rsi_v <= 5: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":5,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        return None
    except: return None

print("[OK] BLOQUE V61.2 IDEA MADRE - SIN CANDADO GENERAL + 8 POR MONEDA + RESCATE 0.5%->0.3%->0.2% + CORTE 24H")

def estrategia_prevista(regimen_txt):
    reg = regimen_txt.split()[0] if regimen_txt else "LINEAL_MUERTO"
    return MAPA_ESTRATEGIA.get(reg, MAPA_ESTRATEGIA["LINEAL_MUERTO"])
BLANCAS_SET = {"MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA","LOBO","TIBURON"}
def mercado_esta_rojo(sym=None):
    if sym:
        reg = ESTADO.get("regimenes",{}).get(sym,"")
        rs = reg.split()[0] if reg else ""
        if rs in ("BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"): return True, f"REGIMEN {sym} {reg}"
        banda = BANDAS_ACTIVAS.get(sym,{})
        if banda.get("activa"):
            tipo = str(banda.get("tipo","")).upper()
            if "BAJISTA" in tipo or "CRASH" in tipo: return True, f"BANDA {sym} {tipo}"
        return False, ""
    for s, reg in ESTADO.get("regimenes", {}).items():
        rs = reg.split()[0] if reg else ""
        if rs in ("BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"): return True, f"{s} {reg}"
    return False, ""

# --- FIX: PROXY SOLO POR VARIABLE DE ENTORNO, SIN CREDENCIALES EN EL CODIGO ---
PROXY_LIST_RAW = os.getenv("PROXY_LIST") or os.getenv("PROXY_URL") or os.getenv("HTTPS_PROXY") or ""
RAW_SPLIT = [clean_key(c) for c in PROXY_LIST_RAW.split(",") if clean_key(c)]
def probar_proxy(proxy_url):
    try:
        if not proxy_url.startswith("http"): proxy_url = "http://" + proxy_url
        proxies = {"http": proxy_url, "https": proxy_url}
        r = requests.get("https://testnet.binance.vision/api/v3/ping", proxies=proxies, timeout=12)
        return r.status_code == 200, proxy_url
    except: return False, proxy_url
PROXY_URL=""; PROXIES=None
for p in RAW_SPLIT:
    ok,url = probar_proxy(p)
    if ok: PROXY_URL=url; PROXIES={"http":url,"https":url}; break
client=None
CLIENT_ERROR="No iniciado"; REAL_BALANCE_USDT=10000.00; REAL_BALANCE_BNB=0.0
if BINANCE_LIB and BINANCE_API_KEY and BINANCE_API_SECRET:
    try:
        req_params = {"proxies": PROXIES, "timeout": 25} if PROXIES else {"timeout": 15}
        client = Client(BINANCE_API_KEY, BINANCE_API_SECRET, testnet=IS_TESTNET, requests_params=req_params)
        if PROXIES: client.session.proxies.update(PROXIES)
        client.ping()
        acc=client.get_account()
        for b in acc['balances']:
            if b['asset']=='USDT': REAL_BALANCE_USDT=float(b['free'])+float(b['locked'])
            if b['asset']=='BNB': REAL_BALANCE_BNB=float(b['free'])+float(b['locked'])
        CLIENT_ERROR="OK"
    except Exception as e: CLIENT_ERROR=str(e)[:200]
CAPITAL_BASE = 10000.0
if REAL_BALANCE_USDT < 100: REAL_BALANCE_USDT = CAPITAL_BASE
BALANCE_INICIAL = CAPITAL_BASE
ADMINS_IDS=[6530209116]
DATA_DIR="/opt/render/project/src/data" if os.path.exists("/opt/render/project/src/data") else "./data"
DATA_FILE=os.path.join(DATA_DIR,"manada_v40.json")
POS_FILE=os.path.join(DATA_DIR,"posiciones_abiertas.json")
BANDA_FILE=os.path.join(DATA_DIR,"bandas_v45.json")
CONTADOR_FILE=os.path.join(DATA_DIR,"contador_expansion.json")
os.makedirs(DATA_DIR,exist_ok=True)
ESTADO={"btc":0,"bnb":0,"regimen":"LINEAL","regimen_detalle":"Iniciando","regimenes":{},"estrategias_activas":{}}
USUARIOS={}; LOCK=threading.Lock()
POSICIONES_ABIERTAS = {}; BANDAS_ACTIVAS = {}; ULTIMO_TRADE = {}; ULTIMO_PENSAMIENTO = 0; ULTIMO_CAZANDO = {}
def ahora_art(): return datetime.now(TZ)

FALLBACK_PRECIOS = {"BTCUSDT": 65000.0, "BNBUSDT": 600.0, "AVAXUSDT": 20.0, "XRPUSDT": 1.0, "MBLUSDT": 0.05, "ETHUSDT": 3000.0, "SOLUSDT": 150.0, "DOGEUSDT": 0.15, "ADAUSDT": 0.5, "LINKUSDT": 15.0, "DOTUSDT": 5.0, "LTCUSDT": 80.0, "TRXUSDT": 0.25, "MATICUSDT": 0.5, "SHIBUSDT": 0.00002, "PEPEUSDT": 0.00001, "SUIUSDT": 1.0, "APTUSDT": 8.0, "ARBUSDT": 1.0, "OPUSDT": 2.0, "NEARUSDT": 4.0, "FILUSDT": 4.0, "INJUSDT": 20.0, "BONKUSDT": 0.00002}

def get_precio_robusto(symbol):
    fallback_default = FALLBACK_PRECIOS.get(symbol, 100.0)
    try:
        if client:
            p = float(client.get_symbol_ticker(symbol=symbol)['price'])
            if p > 0:
                ESTADO[symbol] = p
                if symbol == "BTCUSDT": ESTADO["btc"] = p
                if symbol == "BNBUSDT": ESTADO["bnb"] = p
                if "BTC" in symbol:
                    BTC_PRECIOS_15M.append((p, time.time()))
                return p
    except: pass
    for base in ["https://data-api.binance.vision","https://api.binance.com","https://api1.binance.com","https://api2.binance.com","https://api3.binance.com"]:
        try:
            r = requests.get(f"{base}/api/v3/ticker/price?symbol={symbol}", timeout=4)
            if r.status_code==200:
                p = float(r.json()['price'])
                if p > 0:
                    ESTADO[symbol] = p
                    if symbol == "BTCUSDT": ESTADO["btc"] = p
                    if symbol == "BNBUSDT": ESTADO["bnb"] = p
                    return p
        except: pass
    ultimo = ESTADO.get(symbol, 0) or ESTADO.get("btc" if "BTC" in symbol else "bnb", 0)
    if ultimo and ultimo > 0:
        return float(ultimo)
    return fallback_default

def get_velas(symbol="BTCUSDT", interval="5m", limit=200):
    for base in ["https://data-api.binance.vision","https://api.binance.com","https://api1.binance.com","https://api2.binance.com","https://api3.binance.com"]:
        try:
            r = requests.get(f"{base}/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}", timeout=8)
            if r.status_code==200:
                klines=r.json()
                if klines and len(klines) >= 20:
                    return {"closes": [float(k[4]) for k in klines],"highs": [float(k[2]) for k in klines],"lows": [float(k[3]) for k in klines],"vols": [float(k[5]) for k in klines]}
        except: continue
    if PROXIES:
        for base in ["https://data-api.binance.vision","https://api.binance.com"]:
            try:
                r = requests.get(f"{base}/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}", timeout=8, proxies=PROXIES)
                if r.status_code==200:
                    klines=r.json()
                    if klines and len(klines) >= 20:
                        return {"closes": [float(k[4]) for k in klines],"highs": [float(k[2]) for k in klines],"lows": [float(k[3]) for k in klines],"vols": [float(k[5]) for k in klines]}
            except: continue
    try:
        if client:
            klines=client.get_klines(symbol=symbol, interval=interval, limit=limit)
            if klines and len(klines) >= 20:
                return {"closes": [float(k[4]) for k in klines],"highs": [float(k[2]) for k in klines],"lows": [float(k[3]) for k in klines],"vols": [float(k[5]) for k in klines]}
    except: pass
    return None

def rsi_calc(closes, period=14):
    try:
        if not closes or len(closes) < period+2: return 55.0
        deltas = [closes[i]-closes[i-1] for i in range(1,len(closes))]
        gains = [d if d>0 else 0 for d in deltas[-period:]]
        losses = [-d if d<0 else 0 for d in deltas[-period:]]
        avg_gain = sum(gains)/period
        avg_loss = sum(losses)/period
        if avg_gain == 0 and avg_loss == 0: return 55.0
        # FIX: EXTREMOS REALES, NO 68 Y 32
        if avg_loss == 0: return 92.0
        if avg_gain == 0: return 5.0
        rs = avg_gain/avg_loss
        rsi = 100-(100/(1+rs))
        return max(5.0, min(92.0, rsi))
    except: return 55.0

def adx_calc(highs, lows, closes, period=14):
    if len(closes) < period*2 + 1: return 15.0
    tr_list, plus_dm_list, minus_dm_list = [], [], []
    for i in range(1, len(closes)):
        hl = highs[i] - lows[i]
        hc = abs(highs[i] - closes[i-1])
        lc = abs(lows[i] - closes[i-1])
        tr = max(hl, hc, lc)
        up = highs[i] - highs[i-1]
        down = lows[i-1] - lows[i]
        plus_dm = up if up > down and up > 0 else 0
        minus_dm = down if down > up and down > 0 else 0
        tr_list.append(tr); plus_dm_list.append(plus_dm); minus_dm_list.append(minus_dm)
    atr = sum(tr_list[:period]) / period
    plus_dm_s = sum(plus_dm_list[:period]) / period
    minus_dm_s = sum(minus_dm_list[:period]) / period
    for i in range(period, len(tr_list)):
        atr = (atr * (period-1) + tr_list[i]) / period
        plus_dm_s = (plus_dm_s * (period-1) + plus_dm_list[i]) / period
        minus_dm_s = (minus_dm_s * (period-1) + minus_dm_list[i]) / period
    if atr == 0: return 15.0
    plus_di = 100 * plus_dm_s / atr
    minus_di = 100 * minus_dm_s / atr
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di) if (plus_di + minus_di)!= 0 else 0
    return round(dx, 2)

def atr_calc(d, period=14):
    if not d or len(d["closes"]) < period+1: return 0.0
    trs=[]
    for i in range(1, len(d["closes"])):
        hl = d["highs"][i]-d["lows"][i]
        hc = abs(d["highs"][i]-d["closes"][i-1])
        lc = abs(d["lows"][i]-d["closes"][i-1])
        trs.append(max(hl,hc,lc))
    return sum(trs[-period:])/period if trs else 0.0

def ema_calc(closes, period):
    if len(closes) < period: return sum(closes)/len(closes) if closes else 0
    k = 2/(period+1)
    ema = sum(closes[:period])/period
    for c in closes[period:]: ema = c*k + ema*(1-k)
    return ema

def tp_adaptativo(symbol, estrategia):
    try:
        if estrategia in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]:
            for uid in POSICIONES_ABIERTAS:
                for p in POSICIONES_ABIERTAS[uid]:
                    if p.get("symbol")==symbol and p.get("estrategia")==estrategia:
                        return get_tp_variable_mojarra(p)
            return TP_BASE_V594
        if estrategia in ["LOBO","LOBO_NEGRO"]: return TP_FIJO_LOBO
        if estrategia in ["TIBURON","TIBURON_NEGRO"]: return TP_FIJO_TIBURON_MIN
        if estrategia in ["RATA","RATA_NEGRA","RATITA","RATITA_BLANCA","RATITA_NEGRA","PIRANA_BLANCA","PIRANA","PIRANA_NEGRA","PIRAÑA_NEGRA"]: return TP_FIJO_RATA
        if estrategia == "KRAKEN": return TP_FIJO_KRAKEN
        rango = ESTRATEGIAS_V45[estrategia]["rango_tp"]
        return rango[0]
    except: return TP_BASE_V594

def tiempo_fuera_inteligente(symbol, tipo_actual):
    try:
        d1h = get_velas(symbol,"1h",60); d5 = get_velas(symbol,"5m",60)
        if not d1h or not d5: return TIEMPO_FUERA_NORMAL if tipo_actual=="NORMAL" else TIEMPO_FUERA_BAJISTA
        adx = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14); rsi_5 = rsi_calc(d5["closes"],7)
        atr = atr_calc(d1h,14); precio = d1h["closes"][-1]
        atr_pct = (atr/precio*100) if precio!=0 else 0
        vol_prom = sum(d1h["vols"][-20:])/20 if len(d1h["vols"])>=20 else 1
        vol_actual = d1h["vols"][-1]
        if tipo_actual == "NORMAL":
            if rsi_5 < 18 and adx > 32 and vol_actual > vol_prom*1.8: return 0.3*3600
            if rsi_5 < 28 and adx > 25: return 0.8*3600
            if rsi_5 < 35 and atr_pct > 1.5: return 1.0*3600
            if adx < 20: return 3.0*3600
            return 1.5*3600
        else:
            if rsi_5 > 55 and adx > 25: return 0.3*3600
            if rsi_5 > 45: return 0.6*3600
            return 1.0*3600
    except: return TIEMPO_FUERA_NORMAL if tipo_actual=="NORMAL" else TIEMPO_FUERA_BAJISTA

def get_cambio_24h(symbol):
    try:
        for base in ["https://data-api.binance.vision","https://api.binance.com","https://api1.binance.com"]:
            try:
                r = requests.get(f"{base}/api/v3/ticker/24hr?symbol={symbol}", timeout=4)
                if r.status_code == 200:
                    data = r.json()
                    return float(data.get("priceChangePercent", 0))
            except: continue
    except: pass
    try:
        d = get_velas(symbol, "1d", 3)
        if d and len(d["closes"]) >= 2 and d["closes"][-2]!= 0:
            return (d["closes"][-1] - d["closes"][-2]) / d["closes"][-2] * 100
    except: pass
    return 0.0

def get_umbral_adaptativo(regimen):
    reg = regimen.split()[0] if regimen else "LINEAL"
    if reg == "BAJISTA": reg = "BAJISTA_FUERTE"
    btc_delta = 0.0
    try:
        if 'BTC_PRECIOS' in globals() and len(BTC_PRECIOS) > 4:
            btc_delta = ((BTC_PRECIOS[-1] - BTC_PRECIOS[-5]) / BTC_PRECIOS[-5]) * 100
    except: btc_delta = 0.0
    ajuste = 0.0
    if btc_delta <= -1.2: ajuste = -4.0
    elif btc_delta <= -0.6: ajuste = -2.0
    elif btc_delta >= 1.0: ajuste = 1.0
    if reg == "ALCISTA_FUERTE": return {"rsi_kraken": max(20, 30.5 + ajuste), "rsi_pirana": 35, "rsi_pirana_negra": 30, "vsa_kraken_base": 1.3, "adx_tiburon": 25}
    elif reg == "ALCISTA": return {"rsi_kraken": max(20, 29.5 + ajuste), "rsi_pirana": 33, "rsi_pirana_negra": 29, "vsa_kraken_base": 1.4, "adx_tiburon": 22}
    elif reg == "BAJISTA_FUERTE": return {"rsi_kraken": max(18, 27.5 + ajuste), "rsi_pirana": 30, "rsi_pirana_negra": 35, "vsa_kraken_base": 1.6, "adx_tiburon": 20}
    elif reg == "BAJISTA_SUAVE": return {"rsi_kraken": max(18, 27.5 + ajuste), "rsi_pirana": 30, "rsi_pirana_negra": 32, "vsa_kraken_base": 1.6, "adx_tiburon": 20}
    elif reg == "CRASH": return {"rsi_kraken": max(18, 30.0 + ajuste), "rsi_pirana": 28, "rsi_pirana_negra": 40, "vsa_kraken_base": 1.3, "adx_tiburon": 20}
    elif reg == "LINEAL": return {"rsi_kraken": max(20, 29.0 + ajuste), "rsi_pirana": 38, "rsi_pirana_negra": 28, "vsa_kraken_base": 1.3, "adx_tiburon": 22}
    else: return {"rsi_kraken": max(18, 27.5 + ajuste), "rsi_pirana": 30, "rsi_pirana_negra": 28, "vsa_kraken_base": 1.6, "adx_tiburon": 20}

# ================= FIX 1 - REGIMEN POR MONEDA, LINEAL_MUERTO PRIMERO + BAJISTA_SUAVE REORDENADO =================
def detectar_regimen_sym(symbol):
    try:
        cambio24 = get_cambio_24h(symbol)
        d1h = get_velas(symbol,"1h",210); d1d = get_velas(symbol,"1d",15)
        if not d1h or not d1d:
            if cambio24 <= -5.0:
                return "BAJISTA_FUERTE", f"BAJISTA_FUERTE V61.2 PLAN B {cambio24:.1f}% SIN VELAS 1H | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_FUERTE']}"
            if cambio24 <= -1.0:
                return "BAJISTA_SUAVE", f"BAJISTA_SUAVE V61.2 PLAN B {cambio24:.1f}% SIN VELAS 1H | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_SUAVE']}"
            return "LINEAL_MUERTO", f"LINEAL_MUERTO V61.2 Iniciando - Sin velas 1h cambio {cambio24:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['LINEAL_MUERTO']}"
        closes_1h = d1h["closes"]; closes_1d = d1d["closes"]
        precio = closes_1h[-1]
        ema200 = ema_calc(closes_1h, 200); ema50 = ema_calc(closes_1h, 50)
        adx_1h = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14)
        atr = atr_calc(d1h, 14)
        atr_pct = (atr/precio*100) if precio!=0 else 0
        rent_14d = (closes_1d[-1]-closes_1d[0])/closes_1d[0] if closes_1d[0]!=0 else 0
        rsi_1h = rsi_calc(closes_1h,14)
        cambio_1h = 0
        if len(closes_1h) >= 2 and closes_1h[-2] != 0:
            cambio_1h = (precio - closes_1h[-2])/closes_1h[-2]*100
        # FIX 1: SI ADX<12 Y ATR BAJO = MUERTO, AUNQUE ESTE BAJO EMA200. VA ANTES QUE TODO.
        if adx_1h < 12 and atr_pct < 0.6:
            return "LINEAL_MUERTO", f"LINEAL_MUERTO V61.2 MUERTO ADX{adx_1h:.0f} ATR{atr_pct:.2f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['LINEAL_MUERTO']}"
        if rent_14d < -0.12 and precio < ema200 and adx_1h >= 18:
            return "CRASH", f"CRASH V61.2 ADX{adx_1h:.0f} {rent_14d*100:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['CRASH']}"
        if cambio24 <= -5.0 and adx_1h >= 30:
            return "BAJISTA_FUERTE", f"BAJISTA_FUERTE V61.2 -5% 24H ADX{adx_1h:.0f} {cambio24:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_FUERTE']}"
        if cambio_1h <= -2.0 and adx_1h >= 30:
            return "BAJISTA_FUERTE", f"BAJISTA_FUERTE V61.2 -2% 1H ADX{adx_1h:.0f} {cambio_1h:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_FUERTE']}"
        if cambio24 <= -8.0:
            return "BAJISTA_FUERTE", f"BAJISTA_FUERTE V61.2 -8% 24H {cambio24:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_FUERTE']}"
        # FIX REORDENADO: BAJISTA_SUAVE ANTES DEL BAJISTA_FUERTE GENERICO, SI NO NUNCA SE EJECUTA
        if precio < ema200 and adx_1h >= 12 and rsi_1h < 50 and cambio24 <= -0.3:
            return "BAJISTA_SUAVE", f"BAJISTA_SUAVE V61.2 ANTICIPADO <EMA200 {cambio24:.1f}% RSI{int(rsi_1h)} ADX{adx_1h:.0f} | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_SUAVE']}"
        if precio < ema200 and adx_1h >= 12 and cambio24 <= -1.0:
            return "BAJISTA_SUAVE", f"BAJISTA_SUAVE V61.2 <EMA200 {cambio24:.1f}% RSI{int(rsi_1h)} ADX{adx_1h:.0f} | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_SUAVE']}"
        if precio < ema200 and adx_1h >= 12 and cambio24 <= -0.5 and rsi_1h < 50:
            return "BAJISTA_SUAVE", f"BAJISTA_SUAVE V61.2 <EMA200 {cambio24:.1f}% RSI{int(rsi_1h)} ADX{adx_1h:.0f} | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_SUAVE']}"
        if precio < ema200 and adx_1h >= 12:
            return "BAJISTA_FUERTE", f"BAJISTA_FUERTE V61.2 EMA200 ADX{adx_1h:.0f} {rent_14d*100:.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['BAJISTA_FUERTE']}"
        # FIX 1: BORRADA la regla vieja "ADX 8-12 -> BAJISTA_SUAVE". Eso era el bug.
        if precio > ema200 and precio > ema50 and adx_1h >= 18 and rent_14d > 0.04 and rsi_1h >= 45:
            return "ALCISTA_FUERTE", f"FUERTE V61.2 ADX{adx_1h:.0f} {rent_14d*100:+.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['ALCISTA_FUERTE']}"
        if precio > ema200 and 12 <= adx_1h <= 40 and 40 <= rsi_1h <= 80:
            return "ALCISTA", f"ALCISTA V61.2 ADX{adx_1h:.0f} {rent_14d*100:+.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['ALCISTA']}"
        return "LINEAL", f"LINEAL V61.2 ADX{adx_1h:.0f} {rent_14d*100:+.1f}% | ESTRATEGIA: {MAPA_ESTRATEGIA['LINEAL']}"
    except Exception as e:
        return "LINEAL_MUERTO", f"LINEAL_MUERTO V61.2 Error {e}"

def get_vol_requerido_auto(estrategia, reg_simple, adx, atr_pct=0):
    if IS_TESTNET: return 0.0
    if estrategia == "MOJARRA": return 0.10
    if estrategia in ["PIRANA_BLANCA", "PIRANA", "MOJARRA", "MOJARRITA", "RATITA"]: return 0.25
    return 1.2

def detectar_RATA_sym(symbol, estrategia_nombre="RATA"):
    d5=get_velas(symbol,"5m",100)
    if not d5: return False,f"{symbol} Sin velas",0
    closes=d5["closes"]; rsi=rsi_calc(closes,7)
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    reg_simple = reg.split()[0] if reg else "LINEAL"
    if estrategia_nombre in RANGOS_DESDE_HASTA:
        r_min, r_max = RANGOS_DESDE_HASTA[estrategia_nombre]
        if not (r_min <= rsi <= r_max):
            return False,f"[{symbol}] {estrategia_nombre} RSI{int(rsi)} fuera de rango {r_min}-{r_max} {reg_simple} esperando", 0.30
    if estrategia_nombre in ["MOJARRA","MOJARRITA"] and rsi < 20:
        if reg_simple in ["BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH","SUPERVIVENCIA"]:
            return True,f"[{symbol}] {estrategia_nombre} EMERGENCIA SUPERVIVENCIA RSI{int(rsi)}<20 {reg_simple} CAZA DESDE {r_min} HASTA {r_max} V61.2", 0.99
    try:
        if reg_simple not in ["LINEAL_MUERTO","BAJISTA_SUAVE"]:
            d1h_f = get_velas(symbol,"1h",50)
            if d1h_f:
                adx_f = adx_calc(d1h_f["highs"], d1h_f["lows"], d1h_f["closes"], 14)
                vols_f = d1h_f["vols"]
                vol_prom_f = sum(vols_f[-20:])/20 if len(vols_f)>=20 else 1
                vol_act_f = vols_f[-1] if vols_f else 1
                if adx_f < 12:
                    return False,f"[{symbol}] {estrategia_nombre} SIN FALSO ADX{adx_f:.0f}<12", 0.30
                if vol_prom_f and vol_act_f < vol_prom_f*0.8:
                    return False,f"[{symbol}] {estrategia_nombre} SIN FALSO VOL bajo", 0.30
    except: pass
    return True,f"[{symbol}] {estrategia_nombre} CAZA RSI{int(rsi)} EN RANGO {RANGOS_DESDE_HASTA.get(estrategia_nombre)} {reg_simple} V61.2 TP{TP_FIJO_RATA}% FIJO", 0.90

# ================= FIX 2 - SHORT SOLO CON FUERZA + FIX 4 RANGOS NEGRAS ESCALABLE =================
def detectar_SHORT_sym(symbol, estrategia_nombre="MOJARRA_NEGRA"):
    d5=get_velas(symbol,"5m",100)
    d1h=get_velas(symbol,"1h",100)
    if not d5 or not d1h: return False,f"{symbol} Sin velas",0
    closes=d5["closes"]; rsi=rsi_calc(closes,7)
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    reg_simple = reg.split()[0] if reg else "LINEAL"
    if reg_simple not in ["BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"]:
        return False,f"[{symbol}] {estrategia_nombre} BLOQUEADO Solo BAJISTA_SUAVE/FUERTE/CRASH {reg_simple}", 0.10
    precio = d1h["closes"][-1]
    ema200 = ema_calc(d1h["closes"], 200)
    adx = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14)
    # FIX 4 ESCALABLE: lee DESDE-HASTA de RANGOS_DESDE_HASTA, no 20-68 fijo. Si cambias la tabla arriba, solo se aplica.
    est_key = estrategia_nombre
    if est_key == "PIRAÑA_NEGRA": est_key = "PIRANA_NEGRA"
    if est_key in RANGOS_DESDE_HASTA:
        r_min, r_max = RANGOS_DESDE_HASTA[est_key]
    else:
        r_min, r_max = 20, 68
    if not (r_min <= rsi <= r_max):
        return False,f"[{symbol}] {estrategia_nombre} RSI{int(rsi)} fuera de rango {r_min}-{r_max} {reg_simple} esperando", 0.30
    if reg_simple == "BAJISTA_SUAVE":
        if adx < 15:
            return False,f"[{symbol}] {estrategia_nombre} BLOQUEADO ADX{adx:.0f}<15 SIN FUERZA {reg_simple}", 0.30
        if precio < ema200:
            return True,f"[{symbol}] {estrategia_nombre} V61.2 SHORT SUAVE RSI{int(rsi)} EN RANGO {r_min}-{r_max} <EMA200 ADX{adx:.0f} {reg_simple}", 0.85
        return False,f"[{symbol}] {estrategia_nombre} SUAVE RSI{int(rsi)} ADX{adx:.0f} espera V61.2 {reg_simple}", 0.30
    if precio < ema200 and adx >= 12:
        return True,f"[{symbol}] {estrategia_nombre} V61.2 SHORT RSI{int(rsi)} EN RANGO {r_min}-{r_max} <EMA200 ADX{adx:.0f} {reg_simple}", 0.85
    return False,f"[{symbol}] {estrategia_nombre} RSI{int(rsi)} ADX{adx:.0f} espera V61.2 {reg_simple}", 0.30

def detectar_LOBO_sym(symbol):
    d=get_velas(symbol,"1h",100)
    if not d: return False,f"{symbol} Sin velas",0
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    reg_simple = reg.split()[0] if reg else "LINEAL"
    if reg_simple not in ["ALCISTA","ALCISTA_FUERTE"]: return False,f"[{symbol}] LOBO BLOQUEADO Solo ALCISTA {reg_simple}",0.10
    closes=d["closes"]; ema20=sum(closes[-20:])/20
    adx = adx_calc(d["highs"], d["lows"], d["closes"], 14); rsi = rsi_calc(closes,14)
    r_min, r_max = RANGOS_DESDE_HASTA["LOBO"]
    if closes[-1] > ema20 and r_min <= rsi <= r_max and adx >= 12:
        return True,f"[{symbol}] LOBO V61.2 {reg_simple} ADX{adx:.0f} RSI{int(rsi)} EN RANGO {r_min}-{r_max} TP1.2% FIJO", 0.75
    return False,f"[{symbol}] LOBO {reg_simple} ADX{adx:.0f} RSI{int(rsi)} fuera {r_min}-{r_max}",0.35

def detectar_LOBO_NEGRO_sym(symbol):
    d=get_velas(symbol,"1h",100)
    if not d: return False,f"{symbol} Sin velas",0
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    reg_simple = reg.split()[0] if reg else "LINEAL"
    if reg_simple not in ["BAJISTA","BAJISTA_FUERTE","CRASH"]: return False,f"[{symbol}] LOBO_NEGRO BLOQUEADO Solo BAJISTA_FUERTE {reg_simple}",0.10
    closes=d["closes"]; ema20=sum(closes[-20:])/20
    adx = adx_calc(d["highs"], d["lows"], d["closes"], 14); rsi = rsi_calc(closes,14)
    # FIX 4 ESCALABLE: antes 30-70 fijo, ahora lee RANGOS_DESDE_HASTA["LOBO_NEGRO"] = 70-85
    r_min, r_max = RANGOS_DESDE_HASTA.get("LOBO_NEGRO", (70, 85))
    if closes[-1] < ema20 and r_min <= rsi <= r_max and adx >= 12:
        return True,f"[{symbol}] LOBO_NEGRO V61.2 {reg_simple} ADX{adx:.0f} RSI{int(rsi)} EN RANGO {r_min}-{r_max} TP1.2% FIJO", 0.75
    return False,f"[{symbol}] LOBO_NEGRO {reg_simple} ADX{adx:.0f} RSI{int(rsi)} fuera {r_min}-{r_max} V61.2",0.35

def detectar_TIBURON_sym(symbol):
    d=get_velas(symbol,"1d",210); d1h=get_velas(symbol,"1h",50)
    if not d: return False,f"{symbol} Sin velas",0
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    closes=d["closes"]; ema50=sum(closes[-50:])/50; rsi14=rsi_calc(closes,14)
    r_min, r_max = RANGOS_DESDE_HASTA["TIBURON"]
    adx_1h = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14) if d1h else 20
    umb = get_umbral_adaptativo(reg)
    if closes[-1] > ema50 and r_min <= rsi14 <= r_max and adx_1h > umb["adx_tiburon"]:
        return True,f"[{symbol}] TIBURON V61.2 {reg.split()[0]} ADX{adx_1h:.0f}>{umb['adx_tiburon']} RSI{int(rsi14)} EN RANGO {r_min}-{r_max} FIJO 5-10%", 0.85
    return False,f"[{symbol}] TIBU {reg.split()[0]} ADX{adx_1h:.0f}/{umb['adx_tiburon']} RSI{int(rsi14)} fuera {r_min}-{r_max}", 0.25

def detectar_TIBURON_NEGRO_sym(symbol):
    d=get_velas(symbol,"1d",210); d1h=get_velas(symbol,"1h",50)
    if not d: return False,f"{symbol} Sin velas",0
    reg = ESTADO.get("regimenes",{}).get(symbol,"LINEAL")
    closes=d["closes"]; ema50=sum(closes[-50:])/50; rsi14=rsi_calc(closes,14)
    r_min, r_max = RANGOS_DESDE_HASTA["TIBURON_NEGRO"]
    adx_1h = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14) if d1h else 20
    umb = get_umbral_adaptativo(reg)
    if closes[-1] < ema50 and r_min <= rsi14 <= r_max and adx_1h > umb["adx_tiburon"]:
        return True,f"[{symbol}] TIBURON_NEGRO V61.2 {reg.split()[0]} ADX{adx_1h:.0f}>{umb['adx_tiburon']} RSI{int(rsi14)} EN RANGO {r_min}-{r_max} SHORT 5-10% FIJO", 0.85
    return False,f"[{symbol}] TIBURON_NEGRO {reg.split()[0]} ADX{adx_1h:.0f}/{umb['adx_tiburon']} RSI{int(rsi14)} fuera {r_min}-{r_max}", 0.25

def detectar_KRAKEN_sym(symbol):
    d1h=get_velas(symbol,"1h",210)
    if not d1h: return False,f"{symbol} Sin velas",0
    closes_1h=d1h["closes"]; vols_1h=d1h["vols"]
    rsi_1h=rsi_calc(closes_1h,14); adx_1h = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14)
    ema200 = ema_calc(closes_1h, 200); precio = closes_1h[-1]
    vol_prom_1h=sum(vols_1h[-21:-1])/20 if len(vols_1h)>=22 else sum(vols_1h)/len(vols_1h) if vols_1h else 1
    vsa_mult = vols_1h[-1]/vol_prom_1h if vol_prom_1h!=0 else 0
    r_min, r_max = RANGOS_DESDE_HASTA["KRAKEN"]
    panico_real = r_min <= rsi_1h <= r_max and vsa_mult > 1.15 and precio < ema200 and adx_1h > 15
    if panico_real: return True,f"[{symbol}] KRAKEN V61.2 PANICO REAL RSI{int(rsi_1h)} EN RANGO {r_min}-{r_max} VSA{vsa_mult:.1f}>1.15 <EMA200 ADX{adx_1h:.0f} FIJO 3%",0.99
    return False,f"[{symbol}] KRAKEN ESPERA PANICO RSI{int(rsi_1h)}/{r_min}-{r_max} VSA{vsa_mult:.1f}/1.15",0.05

def gestionar_bandas_moviles(): return
def es_rentable(tp_bruto, estrategia="RATA"):
    min_neto = FILTRO_NETO_MIN_MOJARRA if estrategia in ["MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","MOJARRA_NEGRA"] else FILTRO_NETO_MIN
    return (tp_bruto - COMISION_TOTAL) >= min_neto, tp_bruto - COMISION_TOTAL
def contar_posiciones_globales():
    counts = {}; total_tib = 0
    for uid, lista in POSICIONES_ABIERTAS.items():
        if not isinstance(lista, list): continue
        for p in lista:
            key = (p.get("symbol"), p.get("estrategia"))
            counts[key] = counts.get(key, 0) + 1
            if p.get("estrategia") in ["TIBURON","TIBURON_NEGRO"]: total_tib += 1
    return counts, total_tib
def banda_txt_display(k,v):
    base = f"BANDA {k} {v['entrada_tiburon']:.0f}->{v['tope']:.0f} {v['tipo']}"
    if v.get("origen_mov"): base += f" MOVIL"
    return base
def banda_txt_api(k,v): return f"{k.replace('USDT','')} {v.get('tipo','')}"
def notificar_caza(sym, tipo, precio, tp, sl, banda_txt, usdt, motivo=""):
    try:
        msg = f"🐺 PRESA CAZADA V61.2 8 POR MONEDA DESDE-HASTA\nPar: {sym}\nEstrategia: {tipo} RANGO {RANGOS_DESDE_HASTA.get(tipo)}\nEntrada: ${precio:.2f}\nMonto: ${usdt:.2f}\nTP: {tp:.1f}% | SL: {sl:.1}%\nBanda: {banda_txt}\n{motivo[:120]}\n{WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, msg)
                except: pass
    except Exception as e: print(f"Error notificar_caza: {e}")
def notificar_cierre(sym, tipo, precio_cierre, profit_usd, profit_pct, es_tp=True):
    try:
        if es_tp: msg = f"🔥 PRESA DEVORADA V61.2 8 POR MONEDA\nPar: {sym}\nEstrategia: {tipo}\nCierre: ${precio_cierre:.2f}\nProfit: ${profit_usd:.2f} ({profit_pct:.2f}%)\n{WEB_URL}"
        else: msg = f"💨 ESCAPÓ LA PRESA V61.2\nPar: {sym}\nEstrategia: {tipo}\nCierre: ${precio_cierre:.2f}\nPérdida: ${profit_usd:.2f} ({profit_pct:.2f}%)\n{WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, msg)
                except: pass
    except Exception as e: print(f"Error notificar_cierre: {e}")                
# --- PARTE 2 V61.2 IDEA MADRE - SIN CANDADO GENERAL + SL SOLO NEGRA + ROTACION NEGRAS ---
# FIX V61.2 PARTE 2 - LOBO:
# FIX 3: REGIMEN POR MONEDA CON CONFIRMACION 2 VUELTAS. No caza en el primer parpadeo.
# FIXES FIJADOS CON LOBO: SOLO BTC Y BNB AL ARRANCAR / SL -1.5% TODAS LAS NEGRAS / CUPO 4+4 TECHO 8 POR MONEDA
INDICE_RONDA_DISTRIBUIDA = 0
ESCALABLE_ESPERANDO_OK = False
CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}

def obtener_top_20_rentables_binance():
    for base in ["https://data-api.binance.vision","https://api.binance.com","https://api1.binance.com"]:
        try:
            r = requests.get(f"{base}/api/v3/ticker/24hr", timeout=8)
            data = r.json()
            out = []
            for t in data:
                s = t["symbol"]
                if not s.endswith("USDT"): continue
                if s in MONEDAS_ACTIVAS or s in ["USDTUSDT","USDCUSDT","FDUSDUSDT","BUSDUSDT"]: continue
                if is_moneda_bloqueada(s): continue
                out.append((s, float(t.get("priceChangePercent",0))))
            out.sort(key=lambda x: x[1], reverse=True)
            top_suben = [x[0] for x in out[:20]]
            top_caen = [x[0] for x in out[-20:]]
            top = top_suben + [s for s in top_caen if s not in top_suben]
            print(f"V61.2 IDEA MADRE TOP40: {top} SIN FALSO {base} - 20 SUBEN + 20 CAEN")
            return top
        except:
            continue
    print(f"V61.2 TOP40 error -> fallback CANDIDATAS")
    return CANDIDATAS

def analizar_rentabilidad_moneda(sym):
    try:
        d1h = get_velas(sym, "1h", 210)
        d5 = get_velas(sym, "5m", 100)
        if not d1h or not d5: return None
        closes_1h = d1h["closes"]
        closes_5m = d5["closes"]
        precio = closes_1h[-1]
        ema200 = ema_calc(closes_1h, 200)
        adx = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14)
        rsi = rsi_calc(closes_5m, 14)
        vols = d1h["vols"]
        vol_prom = sum(vols[-20:])/20 if len(vols)>=20 else 1
        vol_mult = vols[-1]/vol_prom if vol_prom else 1
        sobre_ema = (precio - ema200)/ema200*100 if ema200 else 0
        score_long = 0
        score_long += adx * 1.5
        score_long += vol_mult * 10
        if 48 <= rsi <= 62: score_long += 20
        elif 60 <= rsi <= 80: score_long += 25
        if precio > ema200: score_long += 15
        if sobre_ema > 2: score_long += 10
        score_short = 0
        score_short += adx * 1.5
        score_short += vol_mult * 10
        if 38 <= rsi <= 52: score_short += 20
        elif 20 <= rsi <= 40: score_short += 25
        if precio < ema200: score_short += 15
        if sobre_ema < -2: score_short += 10
        if score_short > score_long:
            return {"symbol": sym, "score": score_short, "adx": adx, "rsi": rsi, "sobre_ema": sobre_ema, "vol": vol_mult, "precio": precio, "direccion": "SHORT", "score_long": score_long, "score_short": score_short}
        return {"symbol": sym, "score": score_long, "adx": adx, "rsi": rsi, "sobre_ema": sobre_ema, "vol": vol_mult, "precio": precio, "direccion": "LONG", "score_long": score_long, "score_short": score_short}
    except:
        return None

def detectar_mejor_candidata_rentable():
    top20 = obtener_top_20_rentables_binance()
    resultados = []
    for sym in top20:
        if sym in MONEDAS_ACTIVAS: continue
        info = analizar_rentabilidad_moneda(sym)
        if info:
            resultados.append(info)
    if not resultados: return None, 0, {}
    resultados.sort(key=lambda x: x["score"], reverse=True)
    mejor = resultados[0]
    return mejor["symbol"], mejor["score"], mejor

def detectar_mejor_candidata():
    sym, score, _ = detectar_mejor_candidata_rentable()
    return sym, score

def calcular_profit_hoy_por_moneda(u):
    return {sym: {"profit": 0.0, "count": 0} for sym in MONEDAS_ACTIVAS}

def notificar_cazando(sym, regimen):
    try:
        ahora = time.time(); key = f"caz_{sym}"
        if key in ULTIMO_CAZANDO and ahora - ULTIMO_CAZANDO[key] < 300: return
        ULTIMO_CAZANDO[key] = ahora
    except: pass

def mandar_pensamiento_telegram():
    global ULTIMO_PENSAMIENTO
    try:
        ahora = time.time()
        if ahora - ULTIMO_PENSAMIENTO < 3600: return
        ULTIMO_PENSAMIENTO = ahora
        regs_txt = "\n".join([f"{k}: {v}" for k,v in ESTADO.get("regimenes",{}).items()]) or ESTADO.get("regimen","LINEAL")
        bandas_txt = "V61.2 IDEA MADRE 8 POR MONEDA - BAJISTA_SUAVE / BAJISTA_FUERTE / CRASH - TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H - RANGOS DESDE-HASTA - SL SOLO NEGRA -1.5%"
        motivo = ESTADO.get("ultimo_motivo", ESTADO.get("regimen_detalle","Acechando..."))
        monedas_txt = f"{len(MONEDAS_ACTIVAS)}/40"
        tanque_txt = f"PROFIT ${CONTADOR_TP_EXPANSION:.2f}/${META_PROFIT_PARA_EXPANDIR:.0f} Tanque {monedas_txt} V61.2 8 POR MONEDA TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H LOBO 1.2% FIJO"
        texto = f"🐺 ACECHANDO V61.2 IDEA MADRE\n{regs_txt}\n{bandas_txt}\n{motivo[:150]}\n{tanque_txt}\nDashboard: {WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, texto)
                except Exception as e_tg: print(f"[PENSAMIENTO] ERROR TG a {uid}: {e_tg}")
    except Exception as e: print(f"Error pensamiento V61.2: {e}")

def es_short_real(estrategia):
    return estrategia in NEGRAS and estrategia != "KRAKEN"

def detectar_BI_CEREBRO_DISTRIBUIDA(regimen):
    global INDICE_RONDA_DISTRIBUIDA, ESCALABLE_ESPERANDO_OK
    counts_global, _ = contar_posiciones_globales() if 'contar_posiciones_globales' in globals() else ({},0)
    total_real = contar_total_real_V614() if 'contar_total_real_V614' in globals() else 0
    monedas_ordenadas = []
    for i in range(len(MONEDAS_ACTIVAS)):
        idx = (INDICE_RONDA_DISTRIBUIDA + i) % len(MONEDAS_ACTIVAS)
        monedas_ordenadas.append(MONEDAS_ACTIVAS[idx])
    candidatos = []
    for sym in monedas_ordenadas:
        if is_moneda_bloqueada(sym): continue
        # FIX 3: reg_sym sale de ESTADO["regimenes"] que ya es el CONFIRMADO, no el parpadeo
        reg_sym = ESTADO.get("regimenes",{}).get(sym,"LINEAL").split()[0]
        if reg_sym == "BAJISTA": reg_sym = "BAJISTA_FUERTE"
        if reg_sym == "LINEAL_MUERTO": orden = ["MOJARRA", "MOJARRITA"]
        elif reg_sym == "LINEAL": orden = ["MOJARRA","PIRANA_BLANCA","RATITA_BLANCA","RATA"]
        elif reg_sym == "ALCISTA": orden = ["MOJARRA","PIRANA_BLANCA","RATITA_BLANCA","RATITA","RATA","LOBO"]
        elif reg_sym == "ALCISTA_FUERTE": orden = ["MOJARRA","PIRANA_BLANCA","RATITA_BLANCA","RATITA","RATA","LOBO","TIBURON"]
        elif reg_sym == "BAJISTA_SUAVE":
            orden = ["MOJARRA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA","MOJARRITA_SUPERVIVENCIA"]
        elif reg_sym in ["BAJISTA_FUERTE","CRASH"]: orden = ["MOJARRA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA","RATA_NEGRA","LOBO_NEGRO","TIBURON_NEGRO","KRAKEN","MOJARRITA_SUPERVIVENCIA"]
        else: orden = ["MOJARRITA_SUPERVIVENCIA"]
        for nombre in orden:
            if not candado(nombre, reg_sym, sym=sym): continue
            if nombre in ["MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA","LOBO","TIBURON"]:
                if es_bloqueo_long_total(sym): continue
            ok_cupo, _mot_cupo = puede_abrir_V614(sym, nombre)
            if not ok_cupo: continue
            ok=False; motivo=""; wr=0
            if nombre=="MOJARRA": ok,motivo,wr = detectar_RATA_sym(sym, "MOJARRA")
            elif nombre=="MOJARRITA": ok,motivo,wr = detectar_RATA_sym(sym, "MOJARRITA")
            elif nombre in ["PIRANA_BLANCA","PIRANA"]: ok,motivo,wr = detectar_RATA_sym(sym, "PIRANA_BLANCA")
            elif nombre in ["RATA","RATITA","RATITA_BLANCA"]: ok,motivo,wr = detectar_RATA_sym(sym, nombre)
            elif nombre=="LOBO": ok,motivo,wr = detectar_LOBO_sym(sym)
            elif nombre=="TIBURON": ok,motivo,wr = detectar_TIBURON_sym(sym)
            elif nombre in ["MOJARRA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA","RATA_NEGRA"]: ok,motivo,wr = detectar_SHORT_sym(sym, nombre)
            elif nombre=="LOBO_NEGRO": ok,motivo,wr = detectar_LOBO_NEGRO_sym(sym)
            elif nombre=="TIBURON_NEGRO": ok,motivo,wr = detectar_TIBURON_NEGRO_sym(sym)
            elif nombre=="KRAKEN": ok,motivo,wr = detectar_KRAKEN_sym(sym)
            elif nombre=="MOJARRITA_SUPERVIVENCIA":
                senal = senal_mojarrita_supervivencia(sym)
                if senal: ok=True; motivo=f"SUPERVIVENCIA RANURA {senal['nivel']} RSI {senal['rsi']:.1f} V61.2 DESDE {RANGOS_DESDE_HASTA.get('KRAKEN')}"; wr=0.95
            if ok and wr > 0.5:
                count_sym = sum([v for k,v in counts_global.items() if k[0]==sym])
                score_dist = wr - (count_sym * 0.5)
                if nombre in ["LOBO","TIBURON","LOBO_NEGRO","TIBURON_NEGRO"]: score_dist += 0.3
                candidatos.append((score_dist, motivo, sym, nombre, wr, 0.5))
    if candidatos:
        candidatos.sort(key=lambda x: x[0], reverse=True)
        mejor = candidatos[0]
        return True, mejor[1], mejor[2], mejor[3], mejor[4]
    return False, f"V61.2 8 POR MONEDA Esperando RSI DESDE-HASTA 5-28 o 52-68 o LOBO 48-62 / TIBURON 60-80 SIN FALSO", MONEDAS_ACTIVAS[0], None, 0

def detectar_BI_CEREBRO(regimen):
    return detectar_BI_CEREBRO_DISTRIBUIDA(regimen)

def check_reset_diario(u):
    try:
        hoy = ahora_art().strftime("%Y-%m-%d")
        if u.get("fecha_hoy")!= hoy:
            u["fecha_hoy"] = hoy; u["neto_hoy"] = 0.0; u["ops_hoy"] = 0; u["ganadas"] = 0; u["perdidas"] = 0
        if "neto_hoy" not in u: u["neto_hoy"] = 0.0
        if "ops_hoy" not in u: u["ops_hoy"] = 0
        if "fecha_hoy" not in u: u["fecha_hoy"] = hoy
    except Exception as e: print(f"check_reset_diario error: {e}")
    return u

def get_user_data(uid):
    uid=int(uid)
    with LOCK:
        if uid not in USUARIOS:
            USUARIOS[uid]={"user_id":uid,"prendido":False,"balance":BALANCE_INICIAL,"capital_inicial":BALANCE_INICIAL,"neto_hoy":0.0,"ops_hoy":0,"ganadas":0,"perdidas":0,"modo":"ESPERANDO","mercado":"Toca PRENDER","ultima_op":{}, "historial":[],"estrategias":{k:{"ops":0,"ganadas":0,"neto":0.0} for k in ESTRATEGIAS_V45},"fecha_hoy":ahora_art().strftime("%Y-%m-%d")}
        u = USUARIOS[uid]
        if u.get("balance",0) < 100: u["balance"] = BALANCE_INICIAL
        if u.get("capital_inicial",0) < 100: u["capital_inicial"] = BALANCE_INICIAL
        if "estrategias" not in u or not isinstance(u.get("estrategias"), dict): u["estrategias"] = {}
        for k in ESTRATEGIAS_V45:
            if k not in u["estrategias"]: u["estrategias"][k] = {"ops":0,"ganadas":0,"neto":0.0}
        check_reset_diario(u)
        return u

def guardar_datos():
    try:
        with LOCK:
            with open(DATA_FILE,"w") as f: json.dump(USUARIOS,f,indent=2)
            with open(os.path.join(DATA_DIR,"monedas_activas.json"),"w") as f: json.dump(MONEDAS_ACTIVAS,f)
            with open(POS_FILE,"w") as f: json.dump(POSICIONES_ABIERTAS,f,indent=2)
            with open(BANDA_FILE,"w") as f: json.dump(BANDAS_ACTIVAS,f,indent=2)
            with open(CONTADOR_FILE,"w") as f: json.dump({"tps": CONTADOR_TP_EXPANSION, "monedas": MONEDAS_ACTIVAS, "tanque": TANQUE_BNB_USDT, "escalable": CANDIDATA_ESCALABLE, "esperando_ok": ESCALABLE_ESPERANDO_OK}, f, indent=2)
    except: pass

def cargar_datos():
    global MONEDAS_ACTIVAS, POSICIONES_ABIERTAS, BANDAS_ACTIVAS, ESTADO_PIRANA, ESTADO_PIRANA_NEGRA, CANDIDATAS_CACHE, BANDAS_TIEMPO_FUERA, CONTADOR_TP_EXPANSION, TANQUE_BNB_USDT, KRAKEN_SL_COUNT, KRAKEN_BLOQUEO_HASTA, REG_ANT, REG_CONFIRMADO, REG_PENDIENTE, CONTADOR_POR_REGIMEN, EVOLUCION_NIVEL, ESCAPE_BLOCK, ESCAPES_TIMELINE, PAUSA_GLOBAL_HASTA, BAJISTA_PROFUNDO_HASTA, BLOQUEO_LONG_TOTAL_HASTA, BAJISTA_PROFUNDO_POR_MONEDA, BLOQUEO_LONG_POR_MONEDA, EVOLUCION_NIVEL_NEGRA, CONTADOR_NEGRA_POR_REGIMEN, CONTADOR_SL_NEGRA_SEGUIDOS, ESCALABLE_ESPERANDO_OK, CANDIDATA_ESCALABLE, USUARIOS
    try:
        # FIX: SOLO BTC Y BNB PARA ARRANCAR
        for _sym_base in ["BTCUSDT","BNBUSDT"]:
            if _sym_base not in MONEDAS_ACTIVAS:
                MONEDAS_ACTIVAS.append(_sym_base)
        for fp in [BANDA_FILE]:
            try:
                if os.path.exists(fp): os.remove(fp)
            except: pass
        try:
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE,"r") as f:
                    datos = json.load(f)
                    USUARIOS = {int(k): v for k,v in datos.items()}
                    print(f"V61.2 USUARIOS CARGADOS {len(USUARIOS)} - {list(USUARIOS.keys())}")
            else:
                USUARIOS = {}
        except Exception as e_us:
            print(f"V61.2 cargar USUARIOS error {e_us}")
            USUARIOS = {}
        try:
            if ADMINS_IDS and ADMINS_IDS[0] not in USUARIOS:
                get_user_data(ADMINS_IDS[0])
                print(f"V61.2 ADMIN CREADO {ADMINS_IDS[0]}")
        except: pass
        try:
            if os.path.exists(POS_FILE):
                with open(POS_FILE,"r") as f: POSICIONES_ABIERTAS = json.load(f)
                print(f"V61.2 POSICIONES CONSERVADAS 8 POR MONEDA")
            else: POSICIONES_ABIERTAS = {}
        except: POSICIONES_ABIERTAS = {}
        BANDAS_ACTIVAS = {}; ESTADO_PIRANA = {}; ESTADO_PIRANA_NEGRA = {}; BANDAS_TIEMPO_FUERA = {}
        CANDIDATAS_CACHE = {"_ultimo_scan": 0, "_aviso_meta": 0, "proxima": None}
        EVOLUCION_NIVEL = {sym: {"LINEAL":1,"LINEAL_MUERTO":1,"ALCISTA":1,"ALCISTA_FUERTE":1,"BAJISTA":1,"BAJISTA_SUAVE":1,"BAJISTA_FUERTE":1,"CRASH":1} for sym in MONEDAS_ACTIVAS}
        CONTADOR_POR_REGIMEN = {}
        EVOLUCION_NIVEL_NEGRA = {sym: {"BAJISTA":1,"BAJISTA_SUAVE":1,"BAJISTA_FUERTE":1,"CRASH":1} for sym in MONEDAS_ACTIVAS}
        CONTADOR_NEGRA_POR_REGIMEN = {}
        CONTADOR_TP_EXPANSION = 0.0
        ESCAPE_BLOCK = {}; ESCAPES_TIMELINE = []; PAUSA_GLOBAL_HASTA = 0; BAJISTA_PROFUNDO_HASTA = 0; BLOQUEO_LONG_TOTAL_HASTA = 0
        ESCALABLE_ESPERANDO_OK = False
        CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
        # FIX 3b: inicializar confirmacion por moneda
        try:
            REG_CONFIRMADO = {sym: "LINEAL_MUERTO" for sym in MONEDAS_ACTIVAS}
            REG_PENDIENTE = {sym: "LINEAL_MUERTO" for sym in MONEDAS_ACTIVAS}
        except:
            REG_CONFIRMADO = {}; REG_PENDIENTE = {}
        if os.path.exists(CONTADOR_FILE):
            try:
                with open(CONTADOR_FILE,"r") as f:
                    data = json.load(f)
                    CONTADOR_TP_EXPANSION = data.get("tps",0.0)
                    ESCALABLE_ESPERANDO_OK = data.get("esperando_ok", False)
                    CANDIDATA_ESCALABLE = data.get("escalable", CANDIDATA_ESCALABLE)
                    _monedas_guardadas = data.get("monedas", [])
                    for _s in _monedas_guardadas:
                        # FIX: no resucitar AVAX/XRP/MBL de una corrida vieja
                        if _s in ["AVAXUSDT","XRPUSDT","MBLUSDT"]: continue
                        if _s not in MONEDAS_ACTIVAS and len(MONEDAS_ACTIVAS) < MAX_MONEDAS:
                            MONEDAS_ACTIVAS.append(_s)
            except: pass
        print("V61.2 IDEA MADRE - ARRANQUE CONSERVA ORDENES + 8 POR MONEDA + RESCATE 0.5%->0.3%->0.2% + CORTE 24H + ESCALABLE 100 USD")
        return
    except Exception as e:
        print(f"V61.2 cargar error {e}")
        POSICIONES_ABIERTAS = {}

def verificar_tanque_bnb():
    global REAL_BALANCE_BNB
    try:
        if not client: return False
        acc=client.get_account()
        bnb=0
        for b in acc['balances']:
            if b['asset']=='BNB': bnb=float(b['free'])+float(b['locked'])
        REAL_BALANCE_BNB=bnb
        return False
    except: return False

def ejecutar_orden_real(symbol, side, usdt_amount):
    try:
        if not client: return True, {"simulado": True, "testnet": True}, get_precio_robusto(symbol)
        info = client.get_symbol_info(symbol)
        lot = [f for f in info['filters'] if f['filterType']=='LOT_SIZE'][0]
        step = float(lot['stepSize']); min_qty = float(lot['minQty'])
        precio = get_precio_robusto(symbol)
        qty = usdt_amount / precio if precio!=0 else usdt_amount/1000
        if step > 0:
            precision = int(round(-math.log10(step),0)) if step < 1 else 0
            qty = math.floor(qty / step) * step
            qty = round(qty, precision)
        if qty < min_qty: qty = min_qty
        order = client.create_order(symbol=symbol, side=side, type='MARKET', quantity=qty)
        return True, order, precio
    except Exception as e:
        if IS_TESTNET: return True, {"simulado": True, "error": str(e)}, get_precio_robusto(symbol)
        print(f"ORDEN REAL FALLA {symbol} {e} -> SIMULANDO")
        return True, {"simulado": True, "error": str(e)}, get_precio_robusto(symbol)

def inicializar_moneda_nueva_AUTO(sym):
    try:
        precio = get_precio_robusto(sym)
        if precio == 0: precio = 100
        d1h = get_velas(sym, "1h", 50)
        atr = atr_calc(d1h, 14) if d1h else precio * 0.02
        atr_pct = (atr/precio*100) if precio else 2.0
        if atr_pct > 2.5: inf = precio * 0.94; sup = precio * 1.06
        else: inf = precio * 0.97; sup = precio * 1.03
        BANDAS_ACTIVAS[sym] = {"entrada_tiburon": inf, "tope": sup, "tipo": "NORMAL", "activa": False, "origen_mov": f"V61.2 AUTO ATR{atr_pct:.2f}%", "creada_en": time.time()}
        REG_ANT[sym] = "LINEAL"
        try:
            REG_CONFIRMADO[sym] = "LINEAL"
            REG_PENDIENTE[sym] = "LINEAL"
        except: pass
        EVOLUCION_NIVEL[sym] = {"LINEAL": 1, "LINEAL_MUERTO": 1, "ALCISTA": 1, "ALCISTA_FUERTE": 1, "BAJISTA": 1, "BAJISTA_SUAVE": 1, "BAJISTA_FUERTE": 1, "CRASH": 1}
        CONTADOR_POR_REGIMEN[sym] = {}
        EVOLUCION_NIVEL_NEGRA[sym] = {"BAJISTA": 1, "BAJISTA_SUAVE": 1, "BAJISTA_FUERTE": 1, "CRASH": 1}
        CONTADOR_NEGRA_POR_REGIMEN[sym] = {}
        print(f"V61.2 AUTO INICIADA {sym} ${precio:.2f}")
        return True
    except Exception as e:
        BANDAS_ACTIVAS[sym] = {"entrada_tiburon": get_precio_robusto(sym)*0.97, "tope": get_precio_robusto(sym)*1.03, "tipo": "NORMAL", "activa": False, "creada_en": time.time()}
        REG_ANT[sym] = "LINEAL"; EVOLUCION_NIVEL[sym] = {"LINEAL": 1}
        return False

def intentar_expandir(user_id_notify=None):
    global CONTADOR_TP_EXPANSION, MONEDAS_ACTIVAS, ESCALABLE_ESPERANDO_OK, CANDIDATA_ESCALABLE
    if CONTADOR_TP_EXPANSION < META_PROFIT_PARA_EXPANDIR: return False
    if len(MONEDAS_ACTIVAS) >= MAX_MONEDAS: return False
    if ESCALABLE_ESPERANDO_OK: return False
    mejor_sym, score, analisis = detectar_mejor_candidata_rentable()
    if not mejor_sym: return False
    ESCALABLE_ESPERANDO_OK = True
    CANDIDATA_ESCALABLE = {"symbol": mejor_sym, "profit": CONTADOR_TP_EXPANSION, "analisis": analisis}
    adx = analisis.get("adx",0)
    rsi = analisis.get("rsi",0)
    sobre_ema = analisis.get("sobre_ema",0)
    vol = analisis.get("vol",0)
    direccion = analisis.get("direccion","LONG")
    msg = f"🐺 LOBO ESCALABLE V61.2 IDEA MADRE\n━━━━━━━━━━━━━━\nHicimos ${CONTADOR_TP_EXPANSION:.2f} de ganancia real\n\nAnalicé las monedas más rentables ahora:\n\n🏆 MAS RENTABLE: {mejor_sym} - {direccion}\nADX: {adx:.1f} | RSI: {rsi:.0f}\nSobre EMA200: {sobre_ema:+.1f}%\nVol: {vol:.1f}x | Score: {score:.0f}\n\n¿Sumamos {mejor_sym} ({direccion}) con esos ${CONTADOR_TP_EXPANSION:.0f}?\nActual: {len(MONEDAS_ACTIVAS)}/40 -> {len(MONEDAS_ACTIVAS)+1}/40\n\nTe espero para que empiece a trabajar con esos $100 - MIENTRAS TANTO SIGO CAZANDO, NO PAUSO\n\nTambién podés escribir SI o NO acá en el chat."
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton(f"✅ SI SUMAMOS {mejor_sym} ({direccion}) con $100", callback_data=f"AUTH_ADD_{mejor_sym}"), types.InlineKeyboardButton(f"❌ NO", callback_data=f"REJECT_{mejor_sym}"))
    try:
        targets = ADMINS_IDS if not user_id_notify else [user_id_notify]
        for uid in targets: bot.send_message(uid, msg, reply_markup=kb)
    except: pass
    CANDIDATAS_CACHE["_aviso_meta"] = time.time(); guardar_datos()
    return True

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    global MONEDAS_ACTIVAS, CONTADOR_TP_EXPANSION, ESCALABLE_ESPERANDO_OK, CANDIDATA_ESCALABLE
    data = call.data
    try:
        if data == "CONFIRMAR_RETIRO_TODO":
            u = get_user_data(call.message.chat.id)
            u["prendido"] = False
            u["balance"] = u.get("capital_inicial", 10000)
            u["neto_hoy"] = 0.0
            CONTADOR_TP_EXPANSION = 0
            guardar_datos()
            bot.answer_callback_query(call.id, "Retiro TODO confirmado")
            bot.send_message(call.message.chat.id, f"💰 RETIRO TODO OK - MANADA APAGADA\nBalance vuelto a capital base: ${u['balance']:.2f}\nPara volver a cazar, apretá PRENDER.", reply_markup=get_menu())
            return
        if data == "CANCELAR_RETIRO_TODO":
            bot.answer_callback_query(call.id, "Seguimos cazando")
            bot.send_message(call.message.chat.id, "Ok, seguimos cazando. No se retiró nada.", reply_markup=get_menu())
            return
        if data.startswith("AUTH_ADD_"):
            nueva = data.replace("AUTH_ADD_", "")
            if nueva not in MONEDAS_ACTIVAS and len(MONEDAS_ACTIVAS) < MAX_MONEDAS:
                MONEDAS_ACTIVAS.append(nueva)
                inicializar_moneda_nueva_AUTO(nueva)
                ESTADO["regimenes"].setdefault(nueva, f"LINEAL Iniciada por ESCALABLE V61.2 con ${CANDIDATA_ESCALABLE.get('profit',100):.0f}")
                profit_usado = CANDIDATA_ESCALABLE.get("profit",100)
                CONTADOR_TP_EXPANSION = 0
                ESCALABLE_ESPERANDO_OK = False
                CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
                CANDIDATAS_CACHE["proxima"] = None; CANDIDATAS_CACHE["_aviso_meta"] = 0
                guardar_datos()
                bot.answer_callback_query(call.id, f"{nueva} AUTORIZADA!")
                bot.send_message(call.message.chat.id, f"🐺 V61.2 ESCALABLE OK\n{nueva} sumada con ${profit_usado:.0f}\nAhora {len(MONEDAS_ACTIVAS)}/40 monedas\nEmpieza a trabajar con esos ${profit_usado:.0f} en {nueva}\nV61.2 8 POR MONEDA IDEA MADRE", reply_markup=None)
            else:
                bot.answer_callback_query(call.id, "Ya agregada o tope")
                ESCALABLE_ESPERANDO_OK = False
        elif data.startswith("REJECT_"):
            rechazada = data.replace("REJECT_", "")
            ESCALABLE_ESPERANDO_OK = False
            CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
            CONTADOR_TP_EXPANSION = 0
            guardar_datos()
            bot.answer_callback_query(call.id, f"{rechazada} Rechazada - seguimos con {len(MONEDAS_ACTIVAS)}/40")
            bot.send_message(call.message.chat.id, f"V61.2 {rechazada} rechazada. Seguimos cazando con {len(MONEDAS_ACTIVAS)}/40. Cuando hagamos otros $100 te aviso de nuevo.", reply_markup=None)
    except Exception as e:
        print(f"Error callback V61.2: {e}")
        bot.answer_callback_query(call.id, "Error")
        ESCALABLE_ESPERANDO_OK = False

def escanear_candidatas_y_proponer():
    ahora = time.time()
    if ahora - CANDIDATAS_CACHE.get("_ultimo_scan",0) < TIEMPO_ESCANEO_CANDIDATAS: return
    CANDIDATAS_CACHE["_ultimo_scan"] = ahora
    if CONTADOR_TP_EXPANSION < META_PROFIT_PARA_EXPANDIR * 0.8: return
    mejor, wr = detectar_mejor_candidata()
    if mejor: CANDIDATAS_CACHE["proxima"] = mejor

def fmt_precio(p):
    try:
        p = float(p)
        if p < 1: return f"${p:.4f}"
        if p < 10: return f"${p:.3f}"
        return f"${p:.2f}"
    except: return "$0.00"

# ================= FIX 3 - MOTOR CON REGIMEN POR MONEDA CONFIRMADO =================
def motor_v45():
    global CONTADOR_TP_EXPANSION, BTC_PRECIOS_15M, CONTADOR_SL_NEGRA_SEGUIDOS, INDICE_RONDA_DISTRIBUIDA
    print(f">>> MOTOR V61.2 IDEA MADRE {len(MONEDAS_ACTIVAS)}/{MAX_MONEDAS} - 8 POR MONEDA + RESCATE 0.5%->0.3%->0.2% + CORTE 24H + ESCALABLE 100 USD + NEGRAS $10 FIX")
    time.sleep(5)
    while True:
        try:
            btc_price = get_precio_robusto("BTCUSDT")
            if btc_price>0:
                BTC_PRECIOS_15M.append((btc_price, time.time()))
                if len(BTC_PRECIOS_15M)>20: BTC_PRECIOS_15M = BTC_PRECIOS_15M[-20:]
            for sym in list(MONEDAS_ACTIVAS):
                reg, det = detectar_regimen_sym(sym)
                reg_simple = reg.split()[0] if reg else "LINEAL_MUERTO"
                reg_viejo = REG_ANT.get(sym, "")
                # FIX 3 - LOBO: REGIMEN POR MONEDA, CONFIRMADO 2 VUELTAS
                # Si es la primera vez que vemos este regimen, queda PENDIENTE y NO caza.
                # Solo cuando se repite 2da vuelta, se confirma y se actualiza ESTADO.
                if REG_CONFIRMADO.get(sym) != reg_simple:
                    if REG_PENDIENTE.get(sym) == reg_simple:
                        REG_CONFIRMADO[sym] = reg_simple
                        if reg_viejo and reg_viejo != reg_simple:
                            cierre_market_cambio(sym, reg, reg_viejo)
                        reset_si_cambio_regimen(sym, reg)
                        ESTADO["regimenes"][sym] = f"{reg} {det}"
                        if sym=="BTCUSDT": ESTADO["btc"]=btc_price; ESTADO["regimen"]=reg
                        if sym=="BNBUSDT": ESTADO["bnb"]=get_precio_robusto(sym)
                    else:
                        REG_PENDIENTE[sym] = reg_simple
                        print(f"[V61.2 REGIMEN PENDIENTE] {sym} quiere pasar a {reg_simple} - esperando 2da vuelta, sigo con {REG_CONFIRMADO.get(sym)}")
                        if sym=="BTCUSDT": ESTADO["btc"]=btc_price
                        if sym=="BNBUSDT": ESTADO["bnb"]=get_precio_robusto(sym)
                        continue
                else:
                    REG_PENDIENTE[sym] = reg_simple
                    ESTADO["regimenes"][sym] = f"{reg} {det}"
                    if sym=="BTCUSDT": ESTADO["btc"]=btc_price; ESTADO["regimen"]=reg
                    if sym=="BNBUSDT": ESTADO["bnb"]=get_precio_robusto(sym)
            gestionar_bandas_moviles()
            verificar_tanque_bnb()
            mandar_pensamiento_telegram()
            escanear_candidatas_y_proponer()
            INDICE_RONDA_DISTRIBUIDA = (INDICE_RONDA_DISTRIBUIDA + 1) % len(MONEDAS_ACTIVAS) if MONEDAS_ACTIVAS else 0
            for user_id in list(USUARIOS.keys()):
                u=USUARIOS[user_id]
                if user_id not in POSICIONES_ABIERTAS: POSICIONES_ABIERTAS[user_id] = []
                for pos in POSICIONES_ABIERTAS[user_id][:]:
                    try:
                        precio_actual = get_precio_robusto(pos["symbol"])
                        if precio_actual == 0: continue
                        es_short = es_short_real(pos.get("estrategia",""))
                        pnl_pct_actual = (precio_actual - pos["entrada"]) / pos["entrada"] * 100 if not es_short else (pos["entrada"] - precio_actual) / pos["entrada"] * 100
                        pos["profit_pct"] = pnl_pct_actual
                        es_mojarra_inmortal = pos.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]
                        es_rescate = pos.get("es_rescate", False)
                        try:
                            dt_entry = datetime.fromisoformat(pos.get("hora",""))
                            if dt_entry.tzinfo is None: dt_entry = dt_entry.replace(tzinfo=TZ)
                            horas_hold = (ahora_art() - dt_entry).total_seconds()/3600
                        except: horas_hold = 0
                        reg_actual_corte = ESTADO.get("regimenes",{}).get(pos["symbol"],"").split()[0]
                        limite_corte = CORTE_HORAS_CRASH_V614 if reg_actual_corte == "CRASH" else CORTE_HORAS_V614
                        es_vieja_350 = pos.get("usdt",0) >= 100
                        es_corte_24h = (horas_hold >= limite_corte and not es_vieja_350)
                        if es_corte_24h:
                            print(f"[V61.2 CORTE {limite_corte}H] {pos['symbol']} {pos.get('estrategia')} {horas_hold:.1f}H -> CIERRE A MERCADO, LIBERA LUGAR")
                        if es_rescate:
                            tp_usar = tp_rescate_escalonado(pos)
                        elif es_mojarra_inmortal:
                            tp_usar = get_tp_variable_mojarra(pos)
                        else:
                            tp_usar = pos.get("tp", TP_FIJO_RATA)
                            if pos.get("estrategia") in ["LOBO","LOBO_NEGRO"]: tp_usar = TP_FIJO_LOBO
                            elif pos.get("estrategia") in ["TIBURON","TIBURON_NEGRO"]: tp_usar = TP_FIJO_TIBURON_MIN
                            elif pos.get("estrategia") == "KRAKEN": tp_usar = TP_FIJO_KRAKEN
                            elif pos.get("estrategia") in ["RATA","RATA_NEGRA","RATITA","RATITA_BLANCA","RATITA_NEGRA","PIRANA_BLANCA","PIRANA_NEGRA"]: tp_usar = TP_FIJO_RATA
                        if pos.get("estrategia") == "MOJARRA_NEGRA" and pos.get("usdt",0) >= 100 and not pos.get("es_rescate"):
                            tp_usar = pos.get("tp", 0.8)
                        tp_price = pos["entrada"] * (1 + tp_usar/100) if not es_short else pos["entrada"] * (1 - tp_usar/100)
                        sl_val = pos.get("sl", None)
                        if sl_val is None:
                            sl_val = ESTRATEGIAS_V45.get(pos.get("estrategia",""), {}).get("sl_neto", -3.0)
                            pos["sl"] = sl_val
                        # FIX: SL -1.5% TODAS LAS NEGRAS, NO SOLO MOJARRA_NEGRA
                        if pos.get("estrategia") in NEGRAS and pos.get("estrategia") != "KRAKEN":
                            sl_val = -1.5
                            pos["sl"] = -1.5
                        sl_price = pos["entrada"] * (1 + sl_val/100) if not es_short else pos["entrada"] * (1 - sl_val/100)
                        cerrar = None
                        if es_corte_24h:
                            cerrar = "CORTE_24H"
                        elif not es_short:
                            if precio_actual >= tp_price: cerrar = "TP"
                            elif not es_mojarra_inmortal and not es_rescate and precio_actual <= sl_price: cerrar = "SL"
                        else:
                            if precio_actual <= tp_price: cerrar = "TP"
                            elif not es_mojarra_inmortal and not es_rescate and precio_actual >= sl_price: cerrar = "SL"
                        if cerrar:
                            ok_orden, res_orden, _precio_orden = ejecutar_orden_real(pos["symbol"], "BUY" if es_short else "SELL", pos["usdt"])
                            es_cierre_simulado = isinstance(res_orden, dict) and res_orden.get("simulado")
                            if es_cierre_simulado:
                                print(f"[PAPER] Cierro {pos['symbol']} {pos.get('estrategia')} {cerrar} - sumo PnL PAPER")
                            pnl_bruto = (precio_actual - pos["entrada"]) / pos["entrada"] * pos["usdt"] if not es_short else (pos["entrada"] - precio_actual) / pos["entrada"] * pos["usdt"]
                            pnl = pnl_bruto - pos["usdt"] * COMISION_TOTAL/100
                            es_tp = cerrar == "TP"
                            if es_tp:
                                u["balance"]+=pnl; u["neto_hoy"]+=pnl; u["ganadas"]+=1
                                if pnl > 0: CONTADOR_TP_EXPANSION += pnl
                                intentar_expandir(user_id)
                            else:
                                u["balance"]+=pnl; u["neto_hoy"]+=pnl; u["perdidas"]+=1
                                if pnl <= -1.0: registrar_escape(pos["symbol"])
                            estr = pos.get("estrategia", "MOJARRA")
                            if estr not in u.get("estrategias", {}): u["estrategias"][estr] = {"ops":0,"ganadas":0,"neto":0.0}
                            u["estrategias"][estr]["ops"]+=1; u["estrategias"][estr]["neto"]+=pnl
                            u["ops_hoy"]+=1
                            tag_rescate = " RESCATE" if es_rescate else ""
                            if cerrar == "CORTE_24H": tag_rescate = " CORTE_24H"
                            tag_paper = " PAPER" if pos.get("simulado") or es_cierre_simulado else ""
                            u["historial"].append(f"{ahora_art().strftime('%H:%M:%S')} {estr}{tag_rescate}{tag_paper} {pos['symbol']} {cerrar} ${pnl:+.2f} TP:{tp_usar:.1f}% V61.2 IDEA MADRE 8 POR MONEDA RANGO {RANGOS_DESDE_HASTA.get(estr)}")
                            try: notificar_cierre(pos["symbol"], estr+tag_rescate+tag_paper, precio_actual, pnl, pnl_pct_actual, es_tp=es_tp)
                            except: pass
                            POSICIONES_ABIERTAS[user_id].remove(pos)
                            guardar_datos()
                    except Exception as e: print(f"Error cierre V61.2 {e}")
                if not u.get("prendido", False): continue
                ok,motivo,symbol_elegido,estrategia_elegida,fuerza = detectar_BI_CEREBRO_DISTRIBUIDA(ESTADO.get("regimen","LINEAL"))
                if ok and estrategia_elegida:
                    ok_cupo2, motivo_cupo2 = puede_abrir_V614(symbol_elegido, estrategia_elegida)
                    if not ok_cupo2:
                        print(f"[V61.2 CUPO] {motivo_cupo2} - no abre, pasa a siguiente")
                        continue
                    if estrategia_elegida in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA","MOJARRA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA","RATA_NEGRA"]:
                        usdt_a_usar = get_usdt_compound_mojarra(u["balance"])
                    elif estrategia_elegida in ["LOBO","TIBURON","LOBO_NEGRO","TIBURON_NEGRO"]: usdt_a_usar = max(15, u["balance"]*0.05)
                    else: usdt_a_usar = max(10, u["balance"]*0.035)
                    if estrategia_elegida in ["LOBO","LOBO_NEGRO"]: tp_final = TP_FIJO_LOBO
                    elif estrategia_elegida in ["TIBURON","TIBURON_NEGRO"]: tp_final = TP_FIJO_TIBURON_MIN
                    elif estrategia_elegida == "KRAKEN": tp_final = TP_FIJO_KRAKEN
                    elif estrategia_elegida in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA","MOJARRA_NEGRA"]: tp_final = TP_BASE_V594
                    else: tp_final = TP_FIJO_RATA
                    print(f"CAZANDO V61.2 {symbol_elegido} {estrategia_elegida} {motivo} ${usdt_a_usar} TP{tp_final}% 8 POR MONEDA RANGO {RANGOS_DESDE_HASTA.get(estrategia_elegida)}")
                    lado = "SELL" if es_short_real(estrategia_elegida) else "BUY"
                    exito, res, precio = ejecutar_orden_real(symbol_elegido, lado, usdt_a_usar)
                    es_simulado = isinstance(res, dict) and res.get("simulado")
                    if es_simulado:
                        print(f"[PAPER] Abro posicion PAPER {symbol_elegido} {estrategia_elegida} a ${precio:.2f}")
                    if exito:
                        ULTIMO_TRADE[f"{symbol_elegido}_{estrategia_elegida}"]=time.time()
                        pos = {"symbol": symbol_elegido, "estrategia": estrategia_elegida, "entrada": precio, "tp": tp_final, "sl": ESTRATEGIAS_V45[estrategia_elegida]["sl_neto"], "usdt": usdt_a_usar, "hora": ahora_art().isoformat(), "max_pnl": 0.0, "max_precio": precio, "es_rescate": False, "tp_original": tp_final, "dt_rescate": time.time(), "timestamp": time.time(), "simulado": bool(es_simulado)}
                        # FIX: SL -1.5% TODAS LAS NEGRAS AL ABRIR
                        if estrategia_elegida in NEGRAS and estrategia_elegida != "KRAKEN":
                            pos["sl"] = -1.5
                        POSICIONES_ABIERTAS[user_id].append(pos)
                        reg_simple = ESTADO.get("regimenes",{}).get(symbol_elegido,"LINEAL").split()[0]
                        registrar_caza_V51(symbol_elegido, estrategia_elegida, reg_simple)
                        u["modo"]=f"{estrategia_elegida} {symbol_elegido} TP{pos['tp']:.1f}%"; u["mercado"]=motivo
                        b = BANDAS_ACTIVAS.get(symbol_elegido,{})
                        banda_txt = f"{b.get('entrada_tiburon',precio*0.97):.0f}->{b.get('tope',precio*1.10):.0f} {b.get('tipo','')}"
                        try:
                            tag_paper_msg = " PAPER" if es_simulado else ""
                            msg = f"🐺 PRESA CAZADA V61.2{tag_paper_msg} 8 POR MONEDA RANGO {RANGOS_DESDE_HASTA.get(estrategia_elegida)}\nPar: {symbol_elegido}\nEstrategia: {estrategia_elegida}\nEntrada: {fmt_precio(precio)}\nMonto: ${usdt_a_usar:.2f}\nTP: {tp_final:.1f}% FIJO | Banda: {banda_txt}\n{motivo[:120]}\n{WEB_URL}"
                            for uid in list(USUARIOS.keys()):
                                if USUARIOS[uid].get("prendido"):
                                    try: bot.send_message(uid, msg)
                                    except: pass
                        except: pass
            guardar_datos()
            time.sleep(10)
        except Exception as e:
            print(f"Error motor V61.2 {e}")
            time.sleep(10)

def intentar_comprar(sym, motivo=""): return True
def get_menu():
    m=types.ReplyKeyboardMarkup(resize_keyboard=True)
    m.add("PRENDER","EVOLUCIONAR"); m.add("BALANCE","HISTORIAL"); m.add("RETIRAR GANANCIAS","RETIRAR TODO"); m.add("ORDENES")
    return m

@bot.message_handler(commands=['start'])
def start(m):
    try:
        u=get_user_data(m.chat.id)
        estado_txt = f"V61.2 IDEA MADRE FINAL {len(MONEDAS_ACTIVAS)}/{MAX_MONEDAS} SIN FALSO RANGOS DESDE-HASTA" if u["prendido"] else "APAGADO"
        regs="\n".join([f"{k}:{v.split()[0]}" for k,v in ESTADO.get("regimenes",{}).items()]) or ESTADO['regimen'].split()[0]
        bot.send_message(m.chat.id,f"V61.2 IDEA MADRE CEREBRO {estado_txt}\n{regs}\nBal ${u['balance']:.2f}\n{WEB_URL}",reply_markup=get_menu())
    except Exception as e: print(f"START ERROR {e}")

@bot.message_handler(func=lambda m: m.text=="BALANCE")
def balance(m):
    try:
        u=get_user_data(m.chat.id)
        profit_map = calcular_profit_hoy_por_moneda(u)
        regs_txt = ""
        for k,v in ESTADO.get("regimenes",{}).items():
            reg_simple = v.split()[0]
            cambio = get_cambio_24h(k)
            pm = profit_map.get(k, {"profit":0.0,"count":0})
            extra = f" | Hoy: ${pm['profit']:+.2f} ({pm['count']}/3)" if pm["count"]>0 else f" | Hoy: $0.00"
            fuego = " 🔥" if pm["profit"]>0 else ""
            regs_txt += f"{k}: {reg_simple} ({cambio:+.1f}%){extra}{fuego}\n"
        posiciones = POSICIONES_ABIERTAS.get(m.chat.id, [])
        if not posiciones and m.chat.id!= ADMINS_IDS[0]: posiciones = []
        en_juego = sum([p.get("usdt",0) for p in posiciones])
        total = u["balance"]
        disponible = total - en_juego
        if disponible < 0: disponible = total
        total_acum = total - u.get("capital_inicial",10000)
        count_vieja = sum(1 for p in posiciones if p.get("usdt",0) >= 100)
        count_nueva = len(posiciones) - count_vieja
        if count_vieja>0 and count_nueva>0: en_juego_txt = f"{len(posiciones)} ordenes ({count_vieja}x$350 viejas + {count_nueva} nuevas $10->$20)"
        elif count_vieja>0: en_juego_txt = f"{len(posiciones)} x $350 (viejas hasta TP)"
        else: en_juego_txt = f"{len(posiciones)} nuevas $10->$20 (V61.2 IDEA MADRE 4+4 TECHO 8 POR MONEDA NEGRAS SL -1.5%)"
        msg = f"🐺 V61.2 IDEA MADRE FINAL {len(posiciones)} ABIERTAS\n━━━━━━━━━━━━━━\n📊 REGIMENES:\n{regs_txt}\n💰 BALANCE:\nTotal: ${total:.2f}\nHoy: ${u.get('neto_hoy',0):+.2f} ({u.get('ganadas',0)} devoradas)\nAcumulado: ${total_acum:+.2f}\nEn Juego: ${en_juego:.0f} ({en_juego_txt})\nDisponible: ${disponible:.2f}\n\n🎯 V61.2: 4+4 TECHO 8 POR MONEDA | TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H | LOBO 1.2% FIJO | COMPOUND MOJARRA $10->$20 A LOS $100 | NEGRAS SL -1.5% | RATA_NEGRA 65-70 | RANGOS DESDE-HASTA | ESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f}\n{WEB_URL}"
        bot.send_message(m.chat.id, msg, reply_markup=get_menu())
    except Exception as e: print(f"BALANCE ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="ORDENES")
def ordenes(m):
    try:
        uid = m.chat.id
        posiciones = POSICIONES_ABIERTAS.get(uid, [])
        if not posiciones:
            bot.send_message(m.chat.id, f"📋 ORDENES ABIERTAS 0 V61.2 IDEA MADRE\n━━━━━━━━━━━━━━\nSin ordenes abiertas\nEn Juego Total: $0\nRANGOS DESDE-HASTA", reply_markup=get_menu())
            return
        msg = f"📋 ORDENES ABIERTAS {len(posiciones)} V61.2 IDEA MADRE RANGOS DESDE-HASTA\n━━━━━━━━━━━━━━\n"
        total_juego = 0
        for i,p in enumerate(posiciones[:40],1):
            try:
                sym = p.get("symbol","?")
                entrada = p.get("entrada",0)
                es_rescate = p.get("es_rescate", False)
                if es_rescate: tp_pct = tp_rescate_escalonado(p)
                elif p.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA","MOJARRA_NEGRA"]:
                    if p.get("estrategia")=="MOJARRA_NEGRA" and p.get("usdt",0) >= 100:
                        tp_pct = p.get("tp",0.8)
                    else:
                        tp_pct = get_tp_variable_mojarra(p)
                else: tp_pct = p.get("tp",0.8)
                tp_precio = entrada * (1+tp_pct/100) if not es_short_real(p.get("estrategia","")) else entrada * (1-tp_pct/100)
                usdt = p.get("usdt",0)
                total_juego += usdt
                try:
                    hora_iso = p.get("hora","")
                    dt = datetime.fromisoformat(hora_iso)
                    if dt.tzinfo is None: dt = dt.replace(tzinfo=TZ)
                    mins = int((ahora_art() - dt).total_seconds()/60)
                    hace = f"{mins}m" if mins<60 else f"{mins//60}h {mins%60}m"
                    if es_rescate: hace += f" RESCATE->{tp_pct:.1f}%"
                    elif p.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRA_NEGRA"] and mins>12*60: hace += f" -> {TP_RESCATE_V594}% RESCATE V61.2 12H DEFINITIVO"
                    if mins>=18*60: hace += f" -> 0.2% PISO"
                    if mins>=24*60: hace += f" -> CORTE 24H"
                except: hace = "?"
                tag = "RESCATE" if es_rescate else (f"V61.2 ${usdt:.0f} COMPOUND RANGO {RANGOS_DESDE_HASTA.get(p.get('estrategia'))}" if usdt < 100 else "VIEJA $350")
                if p.get("simulado"): tag += " PAPER"
                if p.get("estrategia") in ["LOBO","TIBURON"] and not es_rescate: tag += " FIJO"
                msg += f"{i}. {sym} {p.get('estrategia')} {fmt_precio(entrada)} -> {fmt_precio(tp_precio)} | +{tp_pct:.1f}% | ${usdt:.0f} {tag} | {hace}\n"
            except: continue
        msg += f"\nEn Juego Total: ${total_juego:.0f} | 4+4 TECHO 8 POR MONEDA V61.2 IDEA MADRE"
        bot.send_message(m.chat.id, msg, reply_markup=get_menu())
    except Exception as e: print(f"ORDENES ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="HISTORIAL")
def historial(m):
    try:
        u=get_user_data(m.chat.id)
        hist = u.get("historial", [])
        if not hist:
            bot.send_message(m.chat.id, f"📜 HISTORIAL VACIO\nHoy: 0/3 | +$0.00\nTotal: 0 | +$0.00", reply_markup=get_menu())
            return
        ultimas = hist[-10:]
        msg = f"📜 HISTORIAL ULTIMAS {len(ultimas)} V61.2 IDEA MADRE 8 POR MONEDA\n━━━━━━━━━━━━━━\n"
        for h in ultimas[::-1]: msg += f"{h[:90]}\n"
        msg += f"\nHoy: {u.get('ganadas',0)}/{u.get('ops_hoy',0)} | ${u.get('neto_hoy',0):+.2f}\nTotal Acum: ${u['balance']-u.get('capital_inicial',10000):+.2f}"
        bot.send_message(m.chat.id, msg, reply_markup=get_menu())
    except Exception as e: print(f"HISTORIAL ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="PRENDER")
def prender(m):
    u=get_user_data(m.chat.id); u["prendido"]=True; guardar_datos()
    bot.send_message(m.chat.id,f"MANADA PRENDIDA V61.2 IDEA MADRE FINAL 4+4 TECHO 8 POR MONEDA\nSIN FALSO 0.40% - TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H LOBO 1.2% FIJO TIBURON 5-10% FIJO\n01 MOJARRA 52/58/65 DESDE 52 HASTA 68 + MOJARRITA 5-28 DESDE 3 HASTA 28 $10->$20 COMPOUND A LOS $100 4+4 = TECHO 8 POR MONEDA\nNEGRAS $10->$20 COMPOUND - MOJARRA_NEGRA 0.5%->12H 0.3%->18H 0.2% - PIRANA/RATITA/RATA_NEGRA 65-70 0.8% FIJO - SL TODAS LAS NEGRAS -1.5%\nBAJISTA_SUAVE -> BAJISTA_FUERTE -> CRASH\nESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f} -> ANALIZA RENTABLES -> OK TELEGRAM (SIN PAUSA, SIGUE CAZANDO)",reply_markup=get_menu())

@bot.message_handler(func=lambda m: m.text=="EVOLUCIONAR")
def evolucionar(m):
    try:
        regs="\n".join([f"{k}: {v}" for k,v in ESTADO.get("regimenes",{}).items()])
        if ESCALABLE_ESPERANDO_OK and CANDIDATA_ESCALABLE.get("symbol"):
            sym = CANDIDATA_ESCALABLE.get("symbol")
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton(f"✅ SI SUMAMOS {sym}", callback_data=f"AUTH_ADD_{sym}"),
                   types.InlineKeyboardButton(f"❌ NO", callback_data=f"REJECT_{sym}"))
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR - HAY ESCALABLE ESPERANDO\n{sym} esperando tu OK.\n\n¿Lo sumamos?\nPodés apretar el botón o escribir SI / NO acá en el chat.\n\nMientras tanto SIGO CAZANDO, no pauso.\n\n{regs}", reply_markup=kb)
            return
        if CONTADOR_TP_EXPANSION >= META_PROFIT_PARA_EXPANDIR:
            intentar_expandir(m.chat.id)
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR - Llegaste a ${CONTADOR_TP_EXPANSION:.2f}, te mandé la propuesta de escalable arriba.\n{regs}", reply_markup=get_menu())
        else:
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR V61.2\nFaltan ${META_PROFIT_PARA_EXPANDIR - CONTADOR_TP_EXPANSION:.2f} para el próximo escalable.\nProfit actual: ${CONTADOR_TP_EXPANSION:.2f}/${META_PROFIT_PARA_EXPANDIR:.0f}\nMonedas: {len(MONEDAS_ACTIVAS)}/40\n\nPara destrabar si quedó trabado, escribí: CANCELAR ESCALABLE\n\n{regs}", reply_markup=get_menu())
    except Exception as e:
        print(f"EVOLUCIONAR ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="RETIRAR GANANCIAS")
def retirar_ganancias(m):
    global CONTADOR_TP_EXPANSION
    try:
        u = get_user_data(m.chat.id)
        ganancia = u["balance"] - u.get("capital_inicial", 10000)
        en_juego = sum([p.get("usdt",0) for p in POSICIONES_ABIERTAS.get(m.chat.id, [])])
        if ganancia <= 0:
            bot.send_message(m.chat.id, f"💰 RETIRAR GANANCIAS\nNo hay ganancia para retirar.\nBalance: ${u['balance']:.2f}\nCapital: ${u.get('capital_inicial',10000):.2f}\nGanancia: ${ganancia:+.2f}\nEn juego: ${en_juego:.0f}", reply_markup=get_menu())
            return
        u["balance"] = u.get("capital_inicial", 10000)
        u["neto_hoy"] = 0.0
        CONTADOR_TP_EXPANSION = 0
        guardar_datos()
        bot.send_message(m.chat.id, f"💰 RETIRO GANANCIAS OK V61.2\nRetirado: ${ganancia:+.2f}\nBalance ahora: ${u['balance']:.2f}\nCapital base: ${u.get('capital_inicial',10000):.2f}\nEn juego sigue: ${en_juego:.0f} (no se toca, se cierra con TP/SL)\nSeguimos cazando con {len(MONEDAS_ACTIVAS)}/40", reply_markup=get_menu())
    except Exception as e:
        print(f"RETIRAR GANANCIAS ERROR: {e}")
        bot.send_message(m.chat.id, "Error al retirar ganancias, intentá de nuevo.", reply_markup=get_menu())

@bot.message_handler(func=lambda m: m.text=="RETIRAR TODO")
def retirar_todo(m):
    try:
        u = get_user_data(m.chat.id)
        posiciones = POSICIONES_ABIERTAS.get(m.chat.id, [])
        en_juego = sum([p.get("usdt",0) for p in posiciones])
        total = u["balance"]
        ganancia = total - u.get("capital_inicial", 10000)
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("✅ SI, RETIRAR TODO Y APAGAR", callback_data="CONFIRMAR_RETIRO_TODO"),
               types.InlineKeyboardButton("❌ NO, SEGUIR", callback_data="CANCELAR_RETIRO_TODO"))
        bot.send_message(m.chat.id, f"⚠️ RETIRAR TODO - CONFIRMÁS?\nBalance: ${total:.2f}\nGanancia: ${ganancia:+.2f}\nEn juego: ${en_juego:.0f} en {len(posiciones)} ordenes\n\nSi confirmás: apago la manada, no caza más y dejo el balance en capital base.\nLas posiciones abiertas NO se cierran solas, se cierran con TP/SL.", reply_markup=kb)
    except Exception as e:
        print(f"RETIRAR TODO ERROR: {e}")
        bot.send_message(m.chat.id, "Error, intentá de nuevo.", reply_markup=get_menu())

@bot.message_handler(func=lambda m: (m.text or "").strip().upper() in ["CANCELAR ESCALABLE", "NO ESCALABLE", "CANCELAR", "NO"])
def cancelar_escalable_texto(m):
    global ESCALABLE_ESPERANDO_OK, CANDIDATA_ESCALABLE, CONTADOR_TP_EXPANSION
    try:
        if not ESCALABLE_ESPERANDO_OK:
            bot.send_message(m.chat.id, f"No hay escalable esperando. Seguimos normal {len(MONEDAS_ACTIVAS)}/40.", reply_markup=get_menu())
            return
        sym = CANDIDATA_ESCALABLE.get("symbol", "?")
        ESCALABLE_ESPERANDO_OK = False
        CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
        CONTADOR_TP_EXPANSION = 0
        guardar_datos()
        bot.send_message(m.chat.id, f"✅ ESCALABLE CANCELADO\n{sym} rechazado.\nCandado liberado, vuelvo a cazar.\nSeguimos con {len(MONEDAS_ACTIVAS)}/40.", reply_markup=get_menu())
    except Exception as e:
        print(f"CANCELAR ESCALABLE ERROR: {e}")

@bot.message_handler(func=lambda m: (m.text or "").strip().upper() in ["SI", "SI ESCALABLE", "OK", "OK SI"])
def aceptar_escalable_texto(m):
    global ESCALABLE_ESPERANDO_OK, MONEDAS_ACTIVAS, CONTADOR_TP_EXPANSION, CANDIDATA_ESCALABLE
    try:
        if not ESCALABLE_ESPERANDO_OK or not CANDIDATA_ESCALABLE.get("symbol"):
            bot.send_message(m.chat.id, f"No hay escalable esperando. Seguimos normal {len(MONEDAS_ACTIVAS)}/40.", reply_markup=get_menu())
            return
        nueva = CANDIDATA_ESCALABLE.get("symbol")
        profit_usado = CANDIDATA_ESCALABLE.get("profit", 100)
        if nueva not in MONEDAS_ACTIVAS and len(MONEDAS_ACTIVAS) < MAX_MONEDAS:
            MONEDAS_ACTIVAS.append(nueva)
            inicializar_moneda_nueva_AUTO(nueva)
            ESTADO["regimenes"].setdefault(nueva, f"LINEAL Iniciada por ESCALABLE V61.2 con ${profit_usado:.0f}")
            CONTADOR_TP_EXPANSION = 0
            ESCALABLE_ESPERANDO_OK = False
            CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
            guardar_datos()
            bot.send_message(m.chat.id, f"🐺 V61.2 ESCALABLE OK\n{nueva} sumada con ${profit_usado:.0f}\nAhora {len(MONEDAS_ACTIVAS)}/40 monedas\nEmpieza a trabajar.", reply_markup=get_menu())
        else:
            ESCALABLE_ESPERANDO_OK = False
            bot.send_message(m.chat.id, "Ya agregada o tope 40/40.", reply_markup=get_menu())
    except Exception as e:
        print(f"ACEPTAR ESCALABLE ERROR: {e}")

def info_sym(sym):
    try:
        precio = get_precio_robusto(sym)
        if precio==0: precio = 65000.0
        cambio24 = get_cambio_24h(sym)
        d1h = get_velas(sym, "1h", 50)
        d5 = get_velas(sym, "5m", 50)
        adx_real = adx_calc(d1h["highs"], d1h["lows"], d1h["closes"], 14) if d1h else 15.0
        rsi_real = rsi_calc(d5["closes"], 7) if d5 else 50.0
        atr_val = atr_calc(d1h, 14) if d1h else 0
        atr_pct = (atr_val/precio*100) if precio!=0 else 0
        vol_txt = 1.0
        if d1h and len(d1h["vols"])>=20:
            prom = sum(d1h["vols"][-20:])/20
            vol_txt = d1h["vols"][-1]/prom if prom else 1.0
        reg_full = ESTADO.get("regimenes",{}).get(sym,"LINEAL")
        reg = reg_full.split()[0] if reg_full else "LINEAL"
        banda = BANDAS_ACTIVAS.get(sym,{})
        madre = banda.get("tipo","NORMAL")
        ema_txt = "9>20" if vol_txt>0 else "9<20"
        if reg == "LINEAL_MUERTO":
            if rsi_real <= 28: mejor_estrat = f"01 LINEAL_MUERTO - MOJARRITA {int(rsi_real)} 5-28 DESDE 3 HASTA 28 TP0.5%->12H 0.3%->18H 0.2% V61.2 x1 $10->$20 4+4 TECHO 8 POR MONEDA"
            else: mejor_estrat = f"01 LINEAL_MUERTO - MOJARRA {int(rsi_real)} 52/58/65 DESDE 52 HASTA 68 TP0.5%->12H 0.3%->18H 0.2% V61.2 x1 $10->$20 4+4 TECHO 8 POR MONEDA"
        else: mejor_estrat = estrategia_prevista(reg_full)
        return {"regimen": str(reg), "reg_detalle": str(reg_full), "cambio24": float(cambio24),"adx": float(adx_real), "rsi": float(rsi_real), "ema": str(ema_txt),"atr": float(atr_pct), "vol": float(vol_txt), "precio": float(precio),"madre": str(madre), "mejor_estrategia": str(mejor_estrat),"banda_inf": float(banda.get("entrada_tiburon",precio*0.97)),"banda_sup": float(banda.get("tope",precio*1.03)),"v51_nivel": 1, "v51_contador": {}, "v56_nivel_negra": 1, "v56_contador_negra": {}}
    except Exception as e:
        return {"regimen":"LINEAL_MUERTO","cambio24":0.0,"adx":12.0,"rsi":15.0,"ema":"9>20","atr":0.23,"vol":0.05,"precio":65000.0,"madre":"NORMAL","mejor_estrategia":"01 LINEAL_MUERTO 0.5%->12H 0.3%->18H 0.2% V61.2 $10->$20 4+4 TECHO 8 POR MONEDA","banda_inf":1.0,"banda_sup":2.0,"v51_nivel":1,"v51_contador":{},"v56_nivel_negra":1,"v56_contador_negra":{}}

@app.route('/api/mercado')
def api_mercado():
    try: return jsonify({sym: info_sym(sym) for sym in MONEDAS_ACTIVAS})
    except: return jsonify({}), 200

@app.route('/api/detalles_mercado')
def api_detalles_mercado():
    try:
        res = {}
        for sym in MONEDAS_ACTIVAS:
            inf = info_sym(sym)
            res[sym] = {"regimen": str(inf.get("regimen","LINEAL")), "cambio24": float(inf.get("cambio24",0.0)),"adx": float(inf.get("adx",15.0)), "madre": str(inf.get("madre","NORMAL")),"rsi": float(inf.get("rsi",50.0)), "ema": str(inf.get("ema","9>20")),"atr": float(inf.get("atr",0.0)), "vol": float(inf.get("vol",1.0)),"mejor_estrategia": str(inf.get("mejor_estrategia","V61.2")),"v51_nivel": int(inf.get("v51_nivel",1)), "v51_contador": inf.get("v51_contador",{}),"v56_nivel_negra": int(inf.get("v56_nivel_negra",1)), "v56_contador_negra": inf.get("v56_contador_negra",{}),"precio": float(inf.get("precio",0.0)), "banda_inf": float(inf.get("banda_inf",1.0)), "banda_sup": float(inf.get("banda_sup",2.0))}
        return jsonify(res)
    except: return jsonify({}), 200

@app.route('/api/graficos')
def api_graficos():
    try:
        res = {}
        for sym in MONEDAS_ACTIVAS:
            d = get_velas(sym, "5m", 100)
            if d: res[sym] = {"closes": d["closes"][-50:], "rsi": rsi_calc(d["closes"],7)}
        return jsonify(res)
    except: return jsonify({}), 200

@app.route('/')
def home():
    html = '''<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>V61.2 IDEA MADRE 8 POR MONEDA SIN FALSO</title><script src="https://s3.tradingview.com/tv.js"></script><style>body{margin:0;background:#0f1115;color:#d1d4dc;font-family:Arial}.top{padding:12px;background:#1e222d;position:sticky;top:0;z-index:20;border-bottom:2px solid #00ff88;font-size:12px;white-space:nowrap;overflow:auto}.grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;padding:6px}.card{background:#1e222d;border-radius:8px;overflow:hidden;border:1px solid #2a2e39}.det{font-family:monospace;font-size:11px;padding:8px;background:#0e1a0e;color:#a5fca5;line-height:1.4}.det b{color:#ffcc00}.det.est{color:#00ff88;font-weight:bold}</style></head><body><div class="top" id="info">V61.2 IDEA MADRE 8 POR MONEDA SIN FALSO - Cargando...</div><div class="grid" id="grid"></div><script>async function init(){let a=await (await fetch('/api/data')).json();let MONEDAS=a.monedas||["BTCUSDT","BNBUSDT"];document.getElementById('grid').innerHTML="";MONEDAS.forEach(sym=>{let id='tv_'+sym;let c=document.createElement('div');c.className='card';c.innerHTML=`<div id="${id}" style="height:320px"></div><div class="det" id="det-${sym}">${sym}...</div>`;document.getElementById('grid').appendChild(c);new TradingView.widget({autosize:true,symbol:"BINANCE:"+sym,interval:"5",container_id:id,theme:"dark",style:"1",locale:"es"});});load();}async function load(){try{let a=await (await fetch('/api/data')).json();document.getElementById('info').innerHTML=`V61.2 IDEA MADRE ${a.monedas.length}/40 | $${a.balance?.toFixed(2)||''} | ${a.bandas_txt||''} | ${Object.entries(a.regimenes||{}).map(e=>e[0].replace('USDT','')+':'+e[1].split('|')[0]).join(' | ')} | PROFIT $${a.tps_actual?.toFixed(2)}/$${a.meta_proxima} V61.2 SIN FALSO`;}catch(e){}try{let d=await (await fetch('/api/detalles_mercado')).json();for(let k in d){let el=document.getElementById('det-'+k);if(el&&d[k]){let x=d[k];let cambio=(x.cambio24>=0?'+':'')+Number(x.cambio24).toFixed(2)+'%';el.innerHTML=`<b>REGIMEN:</b> ${x.regimen} (${cambio}) ADX ${Number(x.adx).toFixed(1)} ATR ${Number(x.atr).toFixed(2)}% Vol ${Number(x.vol).toFixed(2)}x Madre:${x.madre} RSI ${Number(x.rsi).toFixed(1)} ${x.ema}<br><span class="est">ESTRATEGIA: ${x.mejor_estrategia} | $${Number(x.precio).toFixed(2)} V61.2 SIN FALSO</span>`;}}}catch(e){}}init();setInterval(load,5000);</script></body></html>'''
    return render_template_string(html, monedas=MONEDAS_ACTIVAS)

@app.route('/api/data')
def api_data():
    try:
        target=ADMINS_IDS[0]
        if target not in USUARIOS: get_user_data(target)
        u=USUARIOS[target]
        bandas_txt = f"V61.2 IDEA MADRE FINAL 4+4 TECHO 8 POR MONEDA SIN FALSO + RESCATE 0.5%->0.3%->0.2% + CORTE 24H + ESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f} DEFINITIVO"
        ganancia_total = u["balance"]-u["capital_inicial"]
        return jsonify({"balance":u["balance"],"capital_inicial":u["capital_inicial"],"neto_hoy":u["neto_hoy"],"modo":u["modo"],"mercado":u["mercado"],"regimen_btc":ESTADO.get("regimen","LINEAL"),"regimenes":ESTADO.get("regimenes",{}),"estrategias":u["estrategias"],"monedas":MONEDAS_ACTIVAS,"ganancia_total":ganancia_total,"bandas":BANDAS_ACTIVAS,"bandas_txt":bandas_txt,"posiciones":POSICIONES_ABIERTAS.get(target,[]),"precios":{},"meta_proxima":META_PROFIT_PARA_EXPANDIR,"tps_actual":CONTADOR_TP_EXPANSION,"v51_contadores":CONTADOR_POR_REGIMEN,"v51_niveles":EVOLUCION_NIVEL,"v56_contadores_negra":CONTADOR_NEGRA_POR_REGIMEN,"v56_niveles_negra":EVOLUCION_NIVEL_NEGRA, "escalable_esperando": ESCALABLE_ESPERANDO_OK, "candidata": CANDIDATA_ESCALABLE})
    except Exception as e:
        return jsonify({"balance":10000,"capital_inicial":10000,"neto_hoy":0,"modo":"OK","mercado":"OK","regimen_btc":"LINEAL","regimenes":ESTADO.get("regimenes",{}),"estrategias":{},"monedas":MONEDAS_ACTIVAS,"ganancia_total":0,"bandas":BANDAS_ACTIVAS,"bandas_txt":"OK","posiciones":[],"precios":{},"meta_proxima":100,"tps_actual":CONTADOR_TP_EXPANSION}),200

if True:
    cargar_datos()
    for sym in MONEDAS_ACTIVAS:
        ESTADO["regimenes"].setdefault(sym, "LINEAL_MUERTO Inicializado V61.2 IDEA MADRE 8 POR MONEDA SIN FALSO")
        REG_ANT.setdefault(sym, "LINEAL_MUERTO")
        REG_CONFIRMADO.setdefault(sym, "LINEAL_MUERTO")
        REG_PENDIENTE.setdefault(sym, "LINEAL_MUERTO")
    t = threading.Thread(target=motor_v45, daemon=False); t.start()
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=int(os.getenv('PORT', 10000)), debug=False, use_reloader=False), daemon=False).start()
    print("V61.2 IDEA MADRE - LISTO PARA REAL - SIN FALSO + TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H + RANGOS DESDE-HASTA + ESCALABLE 100 USD + NEGRAS $10->$20 SL -1.5%")
    import logging
    logging.getLogger('telebot').setLevel(logging.ERROR)
    while True:
        try:
            try:
                bot.delete_webhook(drop_pending_updates=True)
                print("V61.2 FIX Webhook borrado - polling unico FINAL 8 POR MONEDA V61.2 IDEA MADRE")
                time.sleep(3)
            except Exception as e_wh: print(f"Webhook {e_wh}")
            bot.infinity_polling(timeout=60, long_polling_timeout=60, allowed_updates=["message", "callback_query"], skip_pending=True)
        except Exception as e:
            err_txt = str(e).lower()
            if "429" in err_txt or "too many" in err_txt:
                print(f"[ANTI-429] Telegram saturado, duermo 15s: {e}")
                time.sleep(15)
            else:
                print(f"Bot polling error V61.2 {e} - reintento en 10s")
                time.sleep(10)
