# ==================== V61.3 IDEA MADRE PARTE 1 - SIN CANDADOS + FOTO DEL MERCADO + CADA BESTIA DETECTA SOLA ====================
# V61.3: NO HAY CANDADO GENERAL NI POR REGIMEN. CADA BESTIA CAZA CUANDO SU CONDICION SE CUMPLE.
# FOTO DEL MERCADO: una sola foto por moneda (precio, EMA200 1h, ADX real, ATR, RSI 5m/1h/diario, cambio24, volumen) con cache.
# ADX REAL suavizado Wilder (antes era DX de la ultima vela). RSI Wilder (antes promedio simple).
# EMA200 siempre con 210 velas 1h (antes las negras comparaban contra media de 100).
# SIN PLAN B: si no hay velas se usa la ultima foto buena, no se inventa el regimen por el cambio 24h.
# ESCALERA ADX FIJADA CON LOBO: MOJARRA/MOJARRITA <18 (MOJARRA hasta 20 en LINEAL) / MOJARRA_NEGRA >=18 /
#   PIRANA_NEGRA y RATITA_NEGRA >=20 / RATA_NEGRA y LOBO_NEGRO >=25 / LOBO >=20 / TIBURONES >=25 /
#   SUPERVIVENCIA >=18 / KRAKEN >=20.
# FIXES QUE SIGUEN: SOLO BTC Y BNB / CUPO 4+4 TECHO 8 POR MONEDA / RATA_NEGRA 65-70 / SL NEGRAS -1.5% /
#   COMPOUND MOJARRA $10 A $20 A LOS $100 / PROXY SOLO POR VARIABLE DE ENTORNO / SUPERVIVENCIA RSI 7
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
MAX_MOJARRAS_POR_MONEDA_V612 = 8
TOPES_POR_BESTIA_V612 = {
    "MOJARRA": 4, "MOJARRITA": 4, "MOJARRA_NEGRA": 4, "PIRANA_BLANCA": 4, "PIRANA": 4,
    "PIRANA_NEGRA": 4, "PIRAÑA_NEGRA": 4, "RATITA": 4, "RATITA_BLANCA": 4, "RATITA_NEGRA": 4,
    "RATA": 4, "RATA_NEGRA": 4, "LOBO": 3, "LOBO_NEGRO": 3, "TIBURON": 2, "TIBURON_NEGRO": 2,
    "KRAKEN": 1, "MOJARRITA_SUPERVIVENCIA": 4,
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
    "MOJARRA": {"activo": False}, "MOJARRITA": {"activo": False},
    "MOJARRA_NEGRA":{"activo": False}, "KRAKEN": {"activo": False},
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

# V61.3 SIN CANDADOS: ninguna de estas funciones frena a nadie
def is_moneda_bloqueada(sym): return False
def registrar_escape(sym): return True
def hay_pausa_global(): return False
def es_bajista_profundo_activo(sym=None): return False
def es_bloqueo_long_total(sym=None): return False

def btc_crash_15m(umbral=-2.5):
    try:
        if len(BTC_PRECIOS_15M) < 2: return False
        ahora = time.time()
        recientes = [(p,t) for p,t in BTC_PRECIOS_15M if ahora - t < 900]
        if len(recientes) < 2: return False
        p_viejo = recientes[0][0]; p_nuevo = recientes[-1][0]
        if p_viejo == 0: return False
        return (p_nuevo - p_viejo)/p_viejo*100 <= umbral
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
    "MOJARRA": {"tf": "1m", "desc": "MOJARRA 0.5% LONG LINEAL_MUERTO 52/58/65 V61.3 DESDE 52 HASTA 68","rango_tp": (0.5, 0.5), "sl_neto": -2.5, "max_dia": 300,"cooldown": 15, "cooldown_rec": 15,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.5},
    "MOJARRITA": {"tf": "5m", "desc": "MOJARRITA 0.5% LINEAL_MUERTO V61.3 DESDE 3 HASTA 28","rango_tp": (0.5, 0.5), "sl_neto": -1.5, "max_dia": 200,"cooldown": 15, "cooldown_rec": 15,"mercado_ideal": "LINEAL_MUERTO", "tp_fijo_banda": 0.5},
    "PIRANA_BLANCA": {"tf": "3m", "desc": "PIRANA BLANCA 0.8% FIJO LONG V61.3 DESDE 36 HASTA 45","rango_tp": (0.8, 0.8), "sl_neto": -2.8, "max_dia": 150,"cooldown": 90, "cooldown_rec": 90,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATITA": {"tf": "5m", "desc": "RATITA 0.8% FIJO LONG V61.3 DESDE 30 HASTA 35","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 40,"cooldown": 120, "cooldown_rec": 120,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATITA_BLANCA": {"tf": "5m", "desc": "RATITA BLANCA 0.8% FIJO LONG V61.3 DESDE 30 HASTA 35","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 40,"cooldown": 120, "cooldown_rec": 120,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "RATA": {"tf": "5m", "desc": "Madre RATA 0.8% FIJO LONG V61.3 DESDE 22 HASTA 30","rango_tp": (0.8, 0.8), "sl_neto": -3.0, "max_dia": 30,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "LINEAL", "tp_fijo_banda": 0.8},
    "LOBO": {"tf": "1h", "desc": "Madre LOBO 1.2% FIJO LONG V61.3 DESDE 48 HASTA 62","rango_tp": (1.2, 1.2), "sl_neto": -5.0, "max_dia": 100,"cooldown": 300, "cooldown_rec": 300,"mercado_ideal": "ALCISTA", "tp_fijo_banda": 1.2},
    "TIBURON": {"tf": "1d", "desc": "Madre TIBURON 5-10% FIJO LONG V61.3 DESDE 60 HASTA 80","rango_tp": (5.0, 10.0), "sl_neto": -8.0, "max_dia": 2,"cooldown": 14400, "cooldown_rec": 14400,"mercado_ideal": "ALCISTA_FUERTE"},
    "TIBURON_NEGRO": {"tf": "1d", "desc": "TIBURON NEGRO 5-10% FIJO SHORT V61.3 DESDE 75 HASTA 90","rango_tp": (5.0, 10.0), "sl_neto": -1.5, "max_dia": 2,"cooldown": 14400, "cooldown_rec": 14400,"mercado_ideal": "CRASH"},
    "KRAKEN": {"tf": "1h", "desc": "Madre KRAKEN 3% FIJO LONG REBOTE V61.3 DESDE 20 HASTA 32","rango_tp": (3.0, 3.0), "sl_neto": -8.0, "max_dia": 2,"cooldown": 3600, "cooldown_rec": 3600,"mercado_ideal": "CRASH"},
    "MOJARRA_NEGRA": {"tf": "5m", "desc": "MOJARRA NEGRA 0.5% SHORT V61.3 DESDE 52 HASTA 68","rango_tp": (0.3, 0.5), "sl_neto": -1.5, "max_dia": 200,"cooldown": 60, "cooldown_rec": 60,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.3},
    "PIRANA_NEGRA": {"tf": "5m", "desc": "PIRANA NEGRA 0.8% FIJO SHORT V61.3 DESDE 53 HASTA 68","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 600, "cooldown_rec": 600,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.8},
    "RATA_NEGRA": {"tf": "5m", "desc": "RATA NEGRA 0.8% FIJO SHORT V61.3 DESDE 65 HASTA 70","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "BAJISTA_FUERTE", "tp_fijo_banda": 0.8},
    "RATITA_NEGRA": {"tf": "5m", "desc": "RATITA NEGRA 0.8% FIJO SHORT V61.3 DESDE 63 HASTA 67","rango_tp": (0.8, 0.8), "sl_neto": -1.5, "max_dia": 100,"cooldown": 180, "cooldown_rec": 180,"mercado_ideal": "BAJISTA_SUAVE", "tp_fijo_banda": 0.8},
    "LOBO_NEGRO": {"tf": "1h", "desc": "LOBO NEGRO 1.2% FIJO SHORT V61.3 DESDE 70 HASTA 85","rango_tp": (1.2, 1.2), "sl_neto": -1.5, "max_dia": 100,"cooldown": 300, "cooldown_rec": 300,"mercado_ideal": "BAJISTA_FUERTE", "tp_fijo_banda": 1.2},
}
ESTRATEGIAS_V45["PIRANA"] = ESTRATEGIAS_V45["PIRANA_BLANCA"]
ESTRATEGIAS_V45["PIRAÑA_NEGRA"] = ESTRATEGIAS_V45["PIRANA_NEGRA"]
BLANCAS = {"MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA","LOBO","TIBURON"}
NEGRAS = {"MOJARRA_NEGRA","PIRANA_NEGRA","PIRAÑA_NEGRA","RATITA_NEGRA","RATA_NEGRA","LOBO_NEGRO","KRAKEN","TIBURON_NEGRO"}
MADRES_LIBRES_V52 = {"LOBO","TIBURON","KRAKEN","LOBO_NEGRO","TIBURON_NEGRO"}
RANGOS_DESDE_HASTA = {
    "MOJARRA": (52, 68), "MOJARRITA": (3, 28), "RATA": (22, 30), "PIRANA_BLANCA": (36, 45),
    "RATITA_BLANCA": (30, 35), "RATITA": (30, 35), "LOBO": (48, 62), "TIBURON": (60, 80),
    "MOJARRA_NEGRA": (52, 68), "PIRANA_NEGRA": (53, 68), "RATITA_NEGRA": (63, 67),
    "RATA_NEGRA": (65, 70), "LOBO_NEGRO": (70, 85), "TIBURON_NEGRO": (75, 90), "KRAKEN": (20, 32),
}
# V61.3 ESCALERA ADX POR BESTIA - cada bestia pide su fuerza, nadie mas decide por ella
ADX_MIN_BESTIA = {
    "MOJARRA_NEGRA": 18, "PIRANA_NEGRA": 20, "RATITA_NEGRA": 20, "RATA_NEGRA": 25,
    "LOBO_NEGRO": 25, "LOBO": 20, "TIBURON": 25, "TIBURON_NEGRO": 25, "KRAKEN": 20,
    "RATITA_BLANCA": 15, "RATITA": 15, "RATA": 18, "MOJARRITA_SUPERVIVENCIA": 18,
}
ADX_MAX_BESTIA = {"MOJARRA": 20, "MOJARRITA": 18, "PIRANA_BLANCA": 25}

# V61.3 SIN CANDADO: queda la funcion para que la Parte 2 no se rompa, pero siempre deja pasar
def candado(est, regimen, sym=None):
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
            try: dt_entry = datetime.fromisoformat(dt_entry).timestamp()
            except: dt_entry = time.time()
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
def activar_kraken_stradivarius_V56_4(motivo="2 SL", sym=None): print(f"V61.3 {sym or 'GLOBAL'} {motivo} - Sin bloqueo global")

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
"LINEAL_MUERTO": "01 LINEAL_MUERTO - MOJARRA 52-68 + MOJARRITA 3-28 TP 0.5%->12H 0.3%->18H 0.2% V61.3 SIN CANDADO",
"LINEAL": "02 LINEAL - MOJARRA 52-68 + PIRANA_BLANCA 36-45 + RATITA_BLANCA 30-35 + RATA 22-30 V61.3 SIN CANDADO",
"ALCISTA": "03 ALCISTA - LOBO 48-62 + RETROCESO PIRANA/RATITA/RATA V61.3 SIN CANDADO",
"ALCISTA_FUERTE": "04 ALCISTA_FUERTE - LOBO 48-62 + TIBURON 60-80 V61.3 SIN CANDADO",
"BAJISTA_SUAVE": "05 BAJISTA_SUAVE - MOJARRA_NEGRA ADX18 + PIRANA_NEGRA ADX20 + RATITA_NEGRA ADX20 V61.3 SIN CANDADO",
"BAJISTA_FUERTE": "06 BAJISTA_FUERTE - NEGRAS + RATA_NEGRA ADX25 + LOBO_NEGRO ADX25 V61.3 SIN CANDADO",
"BAJISTA": "06 BAJISTA_FUERTE - NEGRAS + RATA_NEGRA ADX25 + LOBO_NEGRO ADX25 V61.3 SIN CANDADO",
"CRASH": "07 CRASH - TIBURON_NEGRO 75-90 + KRAKEN 20-32 V61.3 SIN CANDADO",
"SUPERVIVENCIA": "08 SUPERVIVENCIA - NIVELES 20/17/14/11/8/5/3 ADX18 V61.3 SIN CANDADO"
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
            f = foto_mercado(symbol)
            if not f: continue
            rsi_v = f["rsi_5m"]; adx_v = f["adx"]; atr_v = f["atr_pct"]/100
            if rsi_v > 85: continue
            if 3 <= rsi_v <= 20 and f["precio"] < f["ema200"] and f["adx"] >= 18 and f["cambio24"] < 0:
                scores.append((symbol, 999, {"adx":adx_v,"rsi":rsi_v,"atr":atr_v,"vol":f["vol_mult"], "tipo":"SUPERVIVENCIA_RANURA"}))
                continue
            score = calcular_score_v58(adx_v, rsi_v, atr_v, f["vol_mult"])
            scores.append((symbol, score, {"adx":adx_v,"rsi":rsi_v,"atr":atr_v,"vol":f["vol_mult"]}))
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
        f = foto_mercado(symbol)
        if not f: return False
        return f["precio"] < f["ema200"] and f["adx"] >= 18 and f["cambio24"] < 0 and f["rsi_5m"] <= 20
    except: return False
def senal_mojarrita_supervivencia(symbol):
    # V61.3 SIN CANDADO DE REGIMEN: la supervivencia detecta sola su mercado
    try:
        f = foto_mercado(symbol)
        if not f: return None
        if not (f["precio"] < f["ema200"] and f["adx"] >= ADX_MIN_BESTIA["MOJARRITA_SUPERVIVENCIA"] and f["cambio24"] < 0):
            return None
        rsi_v = f["rsi_5m"]
        if 18 <= rsi_v <= 20: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":20,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 15 <= rsi_v <= 17: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":17,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRITA"}
        if 12 <= rsi_v <= 14: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":14,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 9 <= rsi_v <= 11: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":11,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRITA"}
        if 6 <= rsi_v <= 8: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":8,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        if 3 <= rsi_v <= 5: return {"estrategia":"MOJARRITA_SUPERVIVENCIA","nivel":5,"tp":[0.003,0.005,0.008],"rsi":rsi_v,"tipo":"MOJARRA"}
        return None
    except: return None

print("[OK] BLOQUE V61.3 IDEA MADRE - SIN CANDADOS + FOTO DEL MERCADO + 8 POR MONEDA")

def estrategia_prevista(regimen_txt):
    reg = regimen_txt.split()[0] if regimen_txt else "LINEAL_MUERTO"
    return MAPA_ESTRATEGIA.get(reg, MAPA_ESTRATEGIA["LINEAL_MUERTO"])
BLANCAS_SET = {"MOJARRA","MOJARRITA","PIRANA_BLANCA","PIRANA","RATITA","RATITA_BLANCA","RATA","LOBO","TIBURON"}
def mercado_esta_rojo(sym=None):
    # Solo informativo para carteles, no frena a nadie
    if sym:
        reg = ESTADO.get("regimenes",{}).get(sym,"")
        rs = reg.split()[0] if reg else ""
        if rs in ("BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"): return True, f"REGIMEN {sym} {reg}"
        return False, ""
    for s, reg in ESTADO.get("regimenes", {}).items():
        rs = reg.split()[0] if reg else ""
        if rs in ("BAJISTA","BAJISTA_SUAVE","BAJISTA_FUERTE","CRASH"): return True, f"{s} {reg}"
    return False, ""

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

# V61.3 CACHE DE VELAS: la misma vela no se pide 30 veces por vuelta
VELAS_CACHE = {}
VELAS_CACHE_TTL = 8
def get_velas(symbol="BTCUSDT", interval="5m", limit=200):
    clave = (symbol, interval, limit)
    ahora = time.time()
    en_cache = VELAS_CACHE.get(clave)
    if en_cache and ahora - en_cache[0] < VELAS_CACHE_TTL:
        return en_cache[1]
    resultado = _get_velas_sin_cache(symbol, interval, limit)
    if resultado:
        VELAS_CACHE[clave] = (ahora, resultado)
        return resultado
    if en_cache:
        return en_cache[1]
    return None

def _get_velas_sin_cache(symbol="BTCUSDT", interval="5m", limit=200):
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
    # V61.3 RSI WILDER, el mismo criterio que Binance
    try:
        if not closes or len(closes) < period+2: return 55.0
        deltas = [closes[i]-closes[i-1] for i in range(1,len(closes))]
        avg_gain = sum(d if d>0 else 0 for d in deltas[:period])/period
        avg_loss = sum(-d if d<0 else 0 for d in deltas[:period])/period
        for d in deltas[period:]:
            avg_gain = (avg_gain*(period-1) + (d if d>0 else 0))/period
            avg_loss = (avg_loss*(period-1) + (-d if d<0 else 0))/period
        if avg_gain == 0 and avg_loss == 0: return 55.0
        if avg_loss == 0: return 92.0
        if avg_gain == 0: return 5.0
        rs = avg_gain/avg_loss
        return max(5.0, min(92.0, 100-(100/(1+rs))))
    except: return 55.0

def adx_calc(highs, lows, closes, period=14):
    # V61.3 ADX REAL: DX suavizado Wilder, no el DX de la ultima vela
    try:
        if len(closes) < period*3: return 15.0
        tr_list, plus_dm_list, minus_dm_list = [], [], []
        for i in range(1, len(closes)):
            hl = highs[i] - lows[i]
            hc = abs(highs[i] - closes[i-1])
            lc = abs(lows[i] - closes[i-1])
            tr_list.append(max(hl, hc, lc))
            up = highs[i] - highs[i-1]
            down = lows[i-1] - lows[i]
            plus_dm_list.append(up if up > down and up > 0 else 0)
            minus_dm_list.append(down if down > up and down > 0 else 0)
        atr_s = sum(tr_list[:period])
        plus_s = sum(plus_dm_list[:period])
        minus_s = sum(minus_dm_list[:period])
        dx_list = []
        for i in range(period, len(tr_list)):
            atr_s = atr_s - atr_s/period + tr_list[i]
            plus_s = plus_s - plus_s/period + plus_dm_list[i]
            minus_s = minus_s - minus_s/period + minus_dm_list[i]
            if atr_s == 0: continue
            plus_di = 100 * plus_s / atr_s
            minus_di = 100 * minus_s / atr_s
            if (plus_di + minus_di) == 0: continue
            dx_list.append(100 * abs(plus_di - minus_di) / (plus_di + minus_di))
        if len(dx_list) < period: return round(dx_list[-1], 2) if dx_list else 15.0
        adx = sum(dx_list[:period])/period
        for dx in dx_list[period:]:
            adx = (adx*(period-1) + dx)/period
        return round(adx, 2)
    except: return 15.0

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
        f = foto_mercado(symbol)
        if not f: return TIEMPO_FUERA_NORMAL if tipo_actual=="NORMAL" else TIEMPO_FUERA_BAJISTA
        adx = f["adx"]; rsi_5 = f["rsi_5m"]; atr_pct = f["atr_pct"]; vol_mult = f["vol_mult"]
        if tipo_actual == "NORMAL":
            if rsi_5 < 18 and adx > 32 and vol_mult > 1.8: return 0.3*3600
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
    if reg == "ALCISTA_FUERTE": return {"rsi_kraken": 30.5, "rsi_pirana": 35, "rsi_pirana_negra": 30, "vsa_kraken_base": 1.3, "adx_tiburon": 25}
    elif reg == "ALCISTA": return {"rsi_kraken": 29.5, "rsi_pirana": 33, "rsi_pirana_negra": 29, "vsa_kraken_base": 1.4, "adx_tiburon": 25}
    elif reg == "BAJISTA_FUERTE": return {"rsi_kraken": 27.5, "rsi_pirana": 30, "rsi_pirana_negra": 35, "vsa_kraken_base": 1.6, "adx_tiburon": 25}
    elif reg == "BAJISTA_SUAVE": return {"rsi_kraken": 27.5, "rsi_pirana": 30, "rsi_pirana_negra": 32, "vsa_kraken_base": 1.6, "adx_tiburon": 25}
    elif reg == "CRASH": return {"rsi_kraken": 30.0, "rsi_pirana": 28, "rsi_pirana_negra": 40, "vsa_kraken_base": 1.3, "adx_tiburon": 25}
    elif reg == "LINEAL": return {"rsi_kraken": 29.0, "rsi_pirana": 38, "rsi_pirana_negra": 28, "vsa_kraken_base": 1.3, "adx_tiburon": 25}
    else: return {"rsi_kraken": 27.5, "rsi_pirana": 30, "rsi_pirana_negra": 28, "vsa_kraken_base": 1.6, "adx_tiburon": 25}

# ================= V61.3 FOTO DEL MERCADO =================
FOTO_CACHE = {}
FOTO_TTL = 8
def foto_mercado(symbol):
    ahora = time.time()
    en_cache = FOTO_CACHE.get(symbol)
    if en_cache and ahora - en_cache[0] < FOTO_TTL:
        return en_cache[1]
    try:
        d1h = get_velas(symbol, "1h", 210)
        d5 = get_velas(symbol, "5m", 100)
        d1d = get_velas(symbol, "1d", 210)
        if not d1h or not d5:
            return en_cache[1] if en_cache else None
        closes_1h = d1h["closes"]
        precio = closes_1h[-1]
        ema200 = ema_calc(closes_1h, 200)
        ema50 = ema_calc(closes_1h, 50)
        adx = adx_calc(d1h["highs"], d1h["lows"], closes_1h, 14)
        atr = atr_calc(d1h, 14)
        atr_pct = (atr/precio*100) if precio else 0
        vols = d1h["vols"]
        vol_prom = sum(vols[-21:-1])/20 if len(vols) >= 22 else (sum(vols)/len(vols) if vols else 1)
        vol_mult = vols[-1]/vol_prom if vol_prom else 1.0
        rent_14d = 0.0
        ema50_d = 0.0
        rsi_d = 55.0
        if d1d and len(d1d["closes"]) >= 15:
            rent_14d = (d1d["closes"][-1]-d1d["closes"][-15])/d1d["closes"][-15] if d1d["closes"][-15] else 0
            ema50_d = sum(d1d["closes"][-50:])/min(50, len(d1d["closes"]))
            rsi_d = rsi_calc(d1d["closes"], 14)
        foto = {
            "symbol": symbol, "precio": precio, "ema200": ema200, "ema50": ema50,
            "ema50_d": ema50_d, "adx": adx, "atr_pct": atr_pct,
            "rsi_5m": rsi_calc(d5["closes"], 7), "rsi_1h": rsi_calc(closes_1h, 14),
            "rsi_d": rsi_d, "cambio24": get_cambio_24h(symbol), "rent_14d": rent_14d,
            "vol_mult": vol_mult, "sobre_ema200": precio > ema200,
            "cambio_1h": (precio-closes_1h[-2])/closes_1h[-2]*100 if len(closes_1h) >= 2 and closes_1h[-2] else 0,
        }
        FOTO_CACHE[symbol] = (ahora, foto)
        return foto
    except:
        return en_cache[1] if en_cache else None

# ================= V61.3 REGIMEN SOLO ETIQUETA PARA EL DASHBOARD, NO FRENA A NADIE =================
def detectar_regimen_sym(symbol):
    try:
        f = foto_mercado(symbol)
        if not f:
            ultimo = REG_CONFIRMADO.get(symbol, "LINEAL_MUERTO")
            return ultimo, f"{ultimo} V61.3 SIN VELAS - ultima foto buena | ESTRATEGIA: {MAPA_ESTRATEGIA.get(ultimo, '')}"
        precio = f["precio"]; ema200 = f["ema200"]; adx = f["adx"]
        cambio24 = f["cambio24"]; rent_14d = f["rent_14d"]; rsi_1h = f["rsi_1h"]
        if f["rsi_5m"] <= 20 and precio < ema200 and adx >= 18 and cambio24 < 0:
            reg = "SUPERVIVENCIA"
        elif adx < 12 and f["atr_pct"] < 0.6:
            reg = "LINEAL_MUERTO"
        elif rent_14d < -0.12 and precio < ema200 and adx >= 18:
            reg = "CRASH"
        elif precio < ema200 and adx >= 25:
            reg = "BAJISTA_FUERTE"
        elif precio < ema200 and cambio24 <= -1.0 and rsi_1h < 50:
            reg = "BAJISTA_SUAVE"
        elif precio < ema200 and adx >= 12:
            reg = "BAJISTA_SUAVE"
        elif precio > ema200 and precio > f["ema50"] and adx >= 25 and rent_14d > 0.04:
            reg = "ALCISTA_FUERTE"
        elif precio > ema200 and adx >= 20:
            reg = "ALCISTA"
        elif adx < 12:
            reg = "LINEAL_MUERTO"
        else:
            reg = "LINEAL"
        return reg, f"{reg} V61.3 ADX{adx:.0f} RSI{int(f['rsi_5m'])} {cambio24:+.1f}% EMA200{'ARRIBA' if precio > ema200 else 'ABAJO'} | ESTRATEGIA: {MAPA_ESTRATEGIA[reg]}"
    except Exception as e:
        ultimo = REG_CONFIRMADO.get(symbol, "LINEAL_MUERTO")
        return ultimo, f"{ultimo} V61.3 Error {e} - ultima foto buena"

def get_vol_requerido_auto(estrategia, reg_simple, adx, atr_pct=0):
    if IS_TESTNET: return 0.0
    if estrategia == "MOJARRA": return 0.10
    if estrategia in ["PIRANA_BLANCA", "PIRANA", "MOJARRA", "MOJARRITA", "RATITA"]: return 0.25
    return 1.2

# ================= V61.3 CADA BESTIA BLANCA DETECTA SOLA =================
def detectar_RATA_sym(symbol, estrategia_nombre="RATA"):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    rsi = f["rsi_5m"]; adx = f["adx"]; precio = f["precio"]; ema200 = f["ema200"]
    r_min, r_max = RANGOS_DESDE_HASTA.get(estrategia_nombre, (0, 100))
    if not (r_min <= rsi <= r_max):
        return False, f"[{symbol}] {estrategia_nombre} RSI{int(rsi)} fuera de rango {r_min}-{r_max} esperando", 0.30
    if estrategia_nombre == "MOJARRA":
        if adx >= ADX_MAX_BESTIA["MOJARRA"]:
            return False, f"[{symbol}] MOJARRA ADX{adx:.0f}>=20 hay tendencia, no es mercado muerto", 0.30
        if precio < ema200 and adx >= 18:
            return False, f"[{symbol}] MOJARRA bajo EMA200 ADX{adx:.0f} eso es de la MOJARRA_NEGRA", 0.30
    elif estrategia_nombre == "MOJARRITA":
        if adx >= ADX_MAX_BESTIA["MOJARRITA"]:
            return False, f"[{symbol}] MOJARRITA ADX{adx:.0f}>=18 eso es SUPERVIVENCIA si cae", 0.30
    elif estrategia_nombre in ["PIRANA_BLANCA", "PIRANA"]:
        if precio < ema200:
            return False, f"[{symbol}] PIRANA_BLANCA bajo EMA200, no es retroceso sano", 0.30
        if adx > ADX_MAX_BESTIA["PIRANA_BLANCA"]:
            return False, f"[{symbol}] PIRANA_BLANCA ADX{adx:.0f}>25 tendencia demasiado fuerte", 0.30
    elif estrategia_nombre in ["RATITA", "RATITA_BLANCA"]:
        if precio < ema200:
            return False, f"[{symbol}] {estrategia_nombre} bajo EMA200, no es retroceso sano", 0.30
        if adx < ADX_MIN_BESTIA["RATITA_BLANCA"]:
            return False, f"[{symbol}] {estrategia_nombre} ADX{adx:.0f}<15 sin fuerza de tendencia", 0.30
    elif estrategia_nombre == "RATA":
        if precio < ema200:
            return False, f"[{symbol}] RATA bajo EMA200, eso es caida no retroceso", 0.30
        if adx < ADX_MIN_BESTIA["RATA"]:
            return False, f"[{symbol}] RATA ADX{adx:.0f}<18 sin fuerza de tendencia", 0.30
    return True, f"[{symbol}] {estrategia_nombre} CAZA RSI{int(rsi)} EN RANGO {r_min}-{r_max} ADX{adx:.0f} EMA200{'ARRIBA' if precio > ema200 else 'ABAJO'} V61.3 SIN CANDADO", 0.90

# ================= V61.3 CADA BESTIA NEGRA DETECTA SOLA =================
def detectar_SHORT_sym(symbol, estrategia_nombre="MOJARRA_NEGRA"):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    est_key = "PIRANA_NEGRA" if estrategia_nombre == "PIRAÑA_NEGRA" else estrategia_nombre
    rsi = f["rsi_5m"]; adx = f["adx"]; precio = f["precio"]; ema200 = f["ema200"]
    r_min, r_max = RANGOS_DESDE_HASTA.get(est_key, (20, 68))
    if not (r_min <= rsi <= r_max):
        return False, f"[{symbol}] {estrategia_nombre} RSI{int(rsi)} fuera de rango {r_min}-{r_max} esperando", 0.30
    if precio >= ema200:
        return False, f"[{symbol}] {estrategia_nombre} sobre EMA200, no shortea contra la tendencia", 0.30
    adx_min = ADX_MIN_BESTIA.get(est_key, 18)
    if adx < adx_min:
        return False, f"[{symbol}] {estrategia_nombre} ADX{adx:.0f}<{adx_min} sin fuerza para su TP", 0.30
    return True, f"[{symbol}] {estrategia_nombre} CAZA SHORT RSI{int(rsi)} EN RANGO {r_min}-{r_max} <EMA200 ADX{adx:.0f}>={adx_min} V61.3 SIN CANDADO", 0.85

def detectar_LOBO_sym(symbol):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    r_min, r_max = RANGOS_DESDE_HASTA["LOBO"]
    if f["precio"] > f["ema200"] and r_min <= f["rsi_1h"] <= r_max and f["adx"] >= ADX_MIN_BESTIA["LOBO"]:
        return True, f"[{symbol}] LOBO CAZA ADX{f['adx']:.0f} RSI1H{int(f['rsi_1h'])} EN RANGO {r_min}-{r_max} >EMA200 TP1.2% V61.3 SIN CANDADO", 0.75
    return False, f"[{symbol}] LOBO ADX{f['adx']:.0f}/20 RSI1H{int(f['rsi_1h'])} fuera {r_min}-{r_max} EMA200{'ARRIBA' if f['precio'] > f['ema200'] else 'ABAJO'}", 0.35

def detectar_LOBO_NEGRO_sym(symbol):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    r_min, r_max = RANGOS_DESDE_HASTA["LOBO_NEGRO"]
    if f["precio"] < f["ema200"] and r_min <= f["rsi_1h"] <= r_max and f["adx"] >= ADX_MIN_BESTIA["LOBO_NEGRO"]:
        return True, f"[{symbol}] LOBO_NEGRO CAZA SHORT ADX{f['adx']:.0f} RSI1H{int(f['rsi_1h'])} EN RANGO {r_min}-{r_max} <EMA200 TP1.2% V61.3 SIN CANDADO", 0.75
    return False, f"[{symbol}] LOBO_NEGRO ADX{f['adx']:.0f}/25 RSI1H{int(f['rsi_1h'])} fuera {r_min}-{r_max} EMA200{'ARRIBA' if f['precio'] > f['ema200'] else 'ABAJO'}", 0.35

def detectar_TIBURON_sym(symbol):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    r_min, r_max = RANGOS_DESDE_HASTA["TIBURON"]
    if f["ema50_d"] and f["precio"] > f["ema50_d"] and r_min <= f["rsi_d"] <= r_max and f["adx"] >= ADX_MIN_BESTIA["TIBURON"]:
        return True, f"[{symbol}] TIBURON CAZA ADX{f['adx']:.0f} RSID{int(f['rsi_d'])} EN RANGO {r_min}-{r_max} >EMA50D FIJO 5-10% V61.3 SIN CANDADO", 0.85
    return False, f"[{symbol}] TIBURON ADX{f['adx']:.0f}/25 RSID{int(f['rsi_d'])} fuera {r_min}-{r_max}", 0.25

def detectar_TIBURON_NEGRO_sym(symbol):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    r_min, r_max = RANGOS_DESDE_HASTA["TIBURON_NEGRO"]
    if f["ema50_d"] and f["precio"] < f["ema50_d"] and r_min <= f["rsi_d"] <= r_max and f["adx"] >= ADX_MIN_BESTIA["TIBURON_NEGRO"]:
        return True, f"[{symbol}] TIBURON_NEGRO CAZA SHORT ADX{f['adx']:.0f} RSID{int(f['rsi_d'])} EN RANGO {r_min}-{r_max} <EMA50D FIJO 5-10% V61.3 SIN CANDADO", 0.85
    return False, f"[{symbol}] TIBURON_NEGRO ADX{f['adx']:.0f}/25 RSID{int(f['rsi_d'])} fuera {r_min}-{r_max}", 0.25

def detectar_KRAKEN_sym(symbol):
    f = foto_mercado(symbol)
    if not f: return False, f"{symbol} Sin foto", 0
    r_min, r_max = RANGOS_DESDE_HASTA["KRAKEN"]
    if r_min <= f["rsi_1h"] <= r_max and f["vol_mult"] > 1.15 and f["precio"] < f["ema200"] and f["adx"] >= ADX_MIN_BESTIA["KRAKEN"]:
        return True, f"[{symbol}] KRAKEN CAZA PANICO RSI1H{int(f['rsi_1h'])} EN RANGO {r_min}-{r_max} VOL{f['vol_mult']:.1f}x>1.15 <EMA200 ADX{f['adx']:.0f} FIJO 3% V61.3 SIN CANDADO", 0.99
    return False, f"[{symbol}] KRAKEN ESPERA PANICO RSI1H{int(f['rsi_1h'])}/{r_min}-{r_max} VOL{f['vol_mult']:.1f}x/1.15 ADX{f['adx']:.0f}/20", 0.05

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
        msg = f"🐺 PRESA CAZADA V61.3 SIN CANDADO 8 POR MONEDA\nPar: {sym}\nEstrategia: {tipo} RANGO {RANGOS_DESDE_HASTA.get(tipo)}\nEntrada: ${precio:.2f}\nMonto: ${usdt:.2f}\nTP: {tp:.1f}% | SL: {sl:.1}%\nBanda: {banda_txt}\n{motivo[:120]}\n{WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, msg)
                except: pass
    except Exception as e: print(f"Error notificar_caza: {e}")
def notificar_cierre(sym, tipo, precio_cierre, profit_usd, profit_pct, es_tp=True):
    try:
        if es_tp: msg = f"🔥 PRESA DEVORADA V61.3 SIN CANDADO\nPar: {sym}\nEstrategia: {tipo}\nCierre: ${precio_cierre:.2f}\nProfit: ${profit_usd:.2f} ({profit_pct:.2f}%)\n{WEB_URL}"
        else: msg = f"💨 ESCAPÓ LA PRESA V61.3\nPar: {sym}\nEstrategia: {tipo}\nCierre: ${precio_cierre:.2f}\nPérdida: ${profit_usd:.2f} ({profit_pct:.2f}%)\n{WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, msg)
                except: pass
    except Exception as e: print(f"Error notificar_cierre: {e}") 

# --- PARTE 2 V61.5 IDEA MADRE - SIN CANDADOS + DISTANCIA POR BESTIA + MONTO FIJO COMPOUND ---
# V61.5: MONTO FIJO PARA TODAS. CHICAS $10->$20 COMPOUND. MADRES $20->$40 COMPOUND.
#   NADA DE PORCENTAJE DEL BALANCE: antes PIRANA/RATITA/RATA ponian 3.5% ($344) y LOBO 5% ($491).
# SIN LISTA POR REGIMEN NI CANDADO GENERAL. EL MOTOR PREGUNTA A LAS 15 BESTIAS EN CADA MONEDA.
# DISTANCIA PROPIA: MOJARRA/MOJARRITA/MOJARRA_NEGRA/SUPERVIVENCIA 0.15% - PIRANA/RATITA/RATA 0.25% - LOBO 0.35%.
# RESET DIARIO EN EL MOTOR: el contador Hoy cambia solo a medianoche.
# RESCATE ESCALONADO SOLO MOJARRAS. COMBO MADRES: SL PROPORCIONAL + CORTE 48H + RESCATE PROPORCIONAL.
# PRIORIDAD DE MADRE A CHICA. REGIMEN SOLO CARTEL. CUPO 4+4 TECHO 8 ES EL UNICO TOPE.
# FIXES QUE SIGUEN: SOLO BTC Y BNB / SL -1.5% TODAS LAS NEGRAS / ESCALABLE $100 CON OK
INDICE_RONDA_DISTRIBUIDA = 0
ESCALABLE_ESPERANDO_OK = False
CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
TODAS_LAS_BESTIAS = ["KRAKEN","TIBURON","TIBURON_NEGRO","LOBO","LOBO_NEGRO","RATA","RATA_NEGRA",
                     "PIRANA_BLANCA","PIRANA_NEGRA","RATITA_BLANCA","RATITA_NEGRA",
                     "MOJARRA","MOJARRA_NEGRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]
DISTANCIA_BESTIA_PCT = {
    "MOJARRA": 0.15, "MOJARRITA": 0.15, "MOJARRA_NEGRA": 0.15,
    "PIRANA_BLANCA": 0.25, "PIRANA_NEGRA": 0.25,
    "RATITA_BLANCA": 0.25, "RATITA_NEGRA": 0.25,
    "RATA": 0.25, "RATA_NEGRA": 0.25,
    "LOBO": 0.35, "LOBO_NEGRO": 0.35,
    "MOJARRITA_SUPERVIVENCIA": 0.15,
}
MADRES_MONTO = {"LOBO","LOBO_NEGRO","TIBURON","TIBURON_NEGRO","KRAKEN","RATA","RATA_NEGRA"}
# COMBO MADRES: SL proporcional al TP
SL_BESTIA_PCT = {
    "LOBO": -1.2, "RATA": -0.8,
    "PIRANA_BLANCA": -0.8, "PIRANA": -0.8,
    "RATITA_BLANCA": -0.8, "RATITA": -0.8,
}
CORTE_HORAS_MADRE = 48
RESCATE_PROPORCIONAL = {"LOBO","RATA","PIRANA_BLANCA","PIRANA","RATITA_BLANCA","RATITA"}

def get_usdt_bestia(balance_actual, estrategia):
    base = get_usdt_compound_mojarra(balance_actual)
    if estrategia in MADRES_MONTO:
        return base * 2
    return base

def distancia_ok(sym, nombre, precio):
    dist = DISTANCIA_BESTIA_PCT.get(nombre, 0)
    if not dist or not precio:
        return True
    try:
        for uid in POSICIONES_ABIERTAS:
            for p in POSICIONES_ABIERTAS[uid]:
                if p.get("symbol") != sym:
                    continue
                est_p = p.get("estrategia")
                if est_p == "PIRAÑA_NEGRA":
                    est_p = "PIRANA_NEGRA"
                if est_p != nombre:
                    continue
                entrada = p.get("entrada", 0)
                if entrada and abs(precio - entrada) / entrada * 100 < dist:
                    return False
    except:
        pass
    return True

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
                out.append((s, float(t.get("priceChangePercent",0))))
            out.sort(key=lambda x: x[1], reverse=True)
            top_suben = [x[0] for x in out[:20]]
            top_caen = [x[0] for x in out[-20:]]
            top = top_suben + [s for s in top_caen if s not in top_suben]
            print(f"V61.5 TOP40: {top} - 20 SUBEN + 20 CAEN")
            return top
        except:
            continue
    print(f"V61.5 TOP40 error -> fallback CANDIDATAS")
    return CANDIDATAS

def analizar_rentabilidad_moneda(sym):
    try:
        f = foto_mercado(sym)
        if not f: return None
        precio = f["precio"]; ema200 = f["ema200"]; adx = f["adx"]; rsi = f["rsi_5m"]
        vol_mult = f["vol_mult"]
        sobre_ema = (precio - ema200)/ema200*100 if ema200 else 0
        score_long = adx * 1.5 + vol_mult * 10
        if 48 <= rsi <= 62: score_long += 20
        elif 60 <= rsi <= 80: score_long += 25
        if precio > ema200: score_long += 15
        if sobre_ema > 2: score_long += 10
        score_short = adx * 1.5 + vol_mult * 10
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
        bandas_txt = "V61.5 SIN CANDADOS - CHICAS $10->$20 MADRES $20->$40 - TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H - SL NEGRA -1.5%"
        motivo = ESTADO.get("ultimo_motivo", ESTADO.get("regimen_detalle","Acechando..."))
        tanque_txt = f"PROFIT ${CONTADOR_TP_EXPANSION:.2f}/${META_PROFIT_PARA_EXPANDIR:.0f} Monedas {len(MONEDAS_ACTIVAS)}/40 V61.5 4+4 TECHO 8"
        texto = f"🐺 ACECHANDO V61.5 SIN CANDADOS\n{regs_txt}\n{bandas_txt}\n{motivo[:150]}\n{tanque_txt}\nDashboard: {WEB_URL}"
        for uid in list(USUARIOS.keys()):
            if USUARIOS[uid].get("prendido"):
                try: bot.send_message(uid, texto)
                except Exception as e_tg: print(f"[PENSAMIENTO] ERROR TG a {uid}: {e_tg}")
    except Exception as e: print(f"Error pensamiento V61.5: {e}")

def es_short_real(estrategia):
    return estrategia in NEGRAS and estrategia != "KRAKEN"

def detectar_BI_CEREBRO_DISTRIBUIDA(regimen=None):
    monedas_ordenadas = []
    for i in range(len(MONEDAS_ACTIVAS)):
        idx = (INDICE_RONDA_DISTRIBUIDA + i) % len(MONEDAS_ACTIVAS)
        monedas_ordenadas.append(MONEDAS_ACTIVAS[idx])
    candidatos = []
    for pos_moneda, sym in enumerate(monedas_ordenadas):
        f = foto_mercado(sym)
        precio = f["precio"] if f else 0
        for prioridad, nombre in enumerate(TODAS_LAS_BESTIAS):
            ok_cupo, _mot_cupo = puede_abrir_V614(sym, nombre)
            if not ok_cupo: continue
            if not distancia_ok(sym, nombre, precio): continue
            ok=False; motivo=""; wr=0
            if nombre in ["MOJARRA","MOJARRITA","PIRANA_BLANCA","RATITA_BLANCA","RATA"]:
                ok,motivo,wr = detectar_RATA_sym(sym, nombre)
            elif nombre=="LOBO": ok,motivo,wr = detectar_LOBO_sym(sym)
            elif nombre=="TIBURON": ok,motivo,wr = detectar_TIBURON_sym(sym)
            elif nombre in ["MOJARRA_NEGRA","PIRANA_NEGRA","RATITA_NEGRA","RATA_NEGRA"]:
                ok,motivo,wr = detectar_SHORT_sym(sym, nombre)
            elif nombre=="LOBO_NEGRO": ok,motivo,wr = detectar_LOBO_NEGRO_sym(sym)
            elif nombre=="TIBURON_NEGRO": ok,motivo,wr = detectar_TIBURON_NEGRO_sym(sym)
            elif nombre=="KRAKEN": ok,motivo,wr = detectar_KRAKEN_sym(sym)
            elif nombre=="MOJARRITA_SUPERVIVENCIA":
                senal = senal_mojarrita_supervivencia(sym)
                if senal: ok=True; motivo=f"SUPERVIVENCIA NIVEL {senal['nivel']} RSI {senal['rsi']:.1f} V61.5 SIN CANDADO"; wr=0.95
            if ok and wr > 0.5:
                score = wr + (len(TODAS_LAS_BESTIAS) - prioridad) * 0.01 - pos_moneda * 0.001
                candidatos.append((score, motivo, sym, nombre, wr))
    if candidatos:
        candidatos.sort(key=lambda x: x[0], reverse=True)
        mejor = candidatos[0]
        return True, mejor[1], mejor[2], mejor[3], mejor[4]
    return False, "V61.5 SIN CANDADOS Esperando que alguna bestia de senal", MONEDAS_ACTIVAS[0], None, 0

def detectar_BI_CEREBRO(regimen=None):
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
                    print(f"V61.5 USUARIOS CARGADOS {len(USUARIOS)} - {list(USUARIOS.keys())}")
            else:
                USUARIOS = {}
        except Exception as e_us:
            print(f"V61.5 cargar USUARIOS error {e_us}")
            USUARIOS = {}
        try:
            if ADMINS_IDS and ADMINS_IDS[0] not in USUARIOS:
                get_user_data(ADMINS_IDS[0])
                print(f"V61.5 ADMIN CREADO {ADMINS_IDS[0]}")
        except: pass
        try:
            if os.path.exists(POS_FILE):
                with open(POS_FILE,"r") as f:
                    _pos = json.load(f)
                POSICIONES_ABIERTAS = {int(k): v for k, v in _pos.items() if isinstance(v, list)}
                print(f"V61.5 POSICIONES CONSERVADAS {sum(len(v) for v in POSICIONES_ABIERTAS.values())} - 4+4 TECHO 8")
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
        REG_CONFIRMADO = {sym: "LINEAL_MUERTO" for sym in MONEDAS_ACTIVAS}
        REG_PENDIENTE = {sym: "LINEAL_MUERTO" for sym in MONEDAS_ACTIVAS}
        if os.path.exists(CONTADOR_FILE):
            try:
                with open(CONTADOR_FILE,"r") as f:
                    data = json.load(f)
                    CONTADOR_TP_EXPANSION = data.get("tps",0.0)
                    ESCALABLE_ESPERANDO_OK = data.get("esperando_ok", False)
                    CANDIDATA_ESCALABLE = data.get("escalable", CANDIDATA_ESCALABLE)
                    _monedas_guardadas = data.get("monedas", [])
                    for _s in _monedas_guardadas:
                        if _s in ["AVAXUSDT","XRPUSDT","MBLUSDT"]: continue
                        if _s not in MONEDAS_ACTIVAS and len(MONEDAS_ACTIVAS) < MAX_MONEDAS:
                            MONEDAS_ACTIVAS.append(_s)
            except: pass
        print("V61.5 SIN CANDADOS + MONTO FIJO - ARRANQUE CONSERVA ORDENES + 4+4 TECHO 8")
        return
    except Exception as e:
        print(f"V61.5 cargar error {e}")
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
        f = foto_mercado(sym)
        atr_pct = f["atr_pct"] if f else 2.0
        if atr_pct > 2.5: inf = precio * 0.94; sup = precio * 1.06
        else: inf = precio * 0.97; sup = precio * 1.03
        BANDAS_ACTIVAS[sym] = {"entrada_tiburon": inf, "tope": sup, "tipo": "NORMAL", "activa": False, "origen_mov": f"V61.5 AUTO ATR{atr_pct:.2f}%", "creada_en": time.time()}
        REG_ANT[sym] = "LINEAL"
        REG_CONFIRMADO[sym] = "LINEAL"
        REG_PENDIENTE[sym] = "LINEAL"
        EVOLUCION_NIVEL[sym] = {"LINEAL": 1, "LINEAL_MUERTO": 1, "ALCISTA": 1, "ALCISTA_FUERTE": 1, "BAJISTA": 1, "BAJISTA_SUAVE": 1, "BAJISTA_FUERTE": 1, "CRASH": 1}
        CONTADOR_POR_REGIMEN[sym] = {}
        EVOLUCION_NIVEL_NEGRA[sym] = {"BAJISTA": 1, "BAJISTA_SUAVE": 1, "BAJISTA_FUERTE": 1, "CRASH": 1}
        CONTADOR_NEGRA_POR_REGIMEN[sym] = {}
        print(f"V61.5 AUTO INICIADA {sym} ${precio:.2f}")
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
    adx = analisis.get("adx",0); rsi = analisis.get("rsi",0)
    sobre_ema = analisis.get("sobre_ema",0); vol = analisis.get("vol",0)
    direccion = analisis.get("direccion","LONG")
    msg = f"🐺 LOBO ESCALABLE V61.5\n━━━━━━━━━━━━━━\nHicimos ${CONTADOR_TP_EXPANSION:.2f} de ganancia real\n\n🏆 MAS RENTABLE: {mejor_sym} - {direccion}\nADX: {adx:.1f} | RSI: {rsi:.0f}\nSobre EMA200: {sobre_ema:+.1f}%\nVol: {vol:.1f}x | Score: {score:.0f}\n\n¿Sumamos {mejor_sym} ({direccion}) con esos ${CONTADOR_TP_EXPANSION:.0f}?\nActual: {len(MONEDAS_ACTIVAS)}/40 -> {len(MONEDAS_ACTIVAS)+1}/40\n\nMIENTRAS TANTO SIGO CAZANDO, NO PAUSO\nTambién podés escribir SI o NO acá en el chat."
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
                ESTADO["regimenes"].setdefault(nueva, f"LINEAL Iniciada por ESCALABLE V61.5 con ${CANDIDATA_ESCALABLE.get('profit',100):.0f}")
                profit_usado = CANDIDATA_ESCALABLE.get("profit",100)
                CONTADOR_TP_EXPANSION = 0
                ESCALABLE_ESPERANDO_OK = False
                CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
                CANDIDATAS_CACHE["proxima"] = None; CANDIDATAS_CACHE["_aviso_meta"] = 0
                guardar_datos()
                bot.answer_callback_query(call.id, f"{nueva} AUTORIZADA!")
                bot.send_message(call.message.chat.id, f"🐺 V61.5 ESCALABLE OK\n{nueva} sumada con ${profit_usado:.0f}\nAhora {len(MONEDAS_ACTIVAS)}/40 monedas", reply_markup=None)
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
            bot.send_message(call.message.chat.id, f"V61.5 {rechazada} rechazada. Seguimos cazando con {len(MONEDAS_ACTIVAS)}/40. Cuando hagamos otros $100 te aviso de nuevo.", reply_markup=None)
    except Exception as e:
        print(f"Error callback V61.5: {e}")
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

def tp_rescate_proporcional(estrategia, tp_base, horas_hold, usdt):
    # COMBO MADRES: 12h mitad, 18h cuarto. Viejas exentas.
    if estrategia not in RESCATE_PROPORCIONAL: return tp_base
    if usdt >= 100: return tp_base
    if horas_hold >= 18: return tp_base * 0.25
    if horas_hold >= 12: return tp_base * 0.5
    return tp_base

# ================= V61.5 MOTOR SIN CANDADOS =================
def motor_v45():
    global CONTADOR_TP_EXPANSION, BTC_PRECIOS_15M, CONTADOR_SL_NEGRA_SEGUIDOS, INDICE_RONDA_DISTRIBUIDA
    print(f">>> MOTOR V61.5 SIN CANDADOS + MONTO FIJO {len(MONEDAS_ACTIVAS)}/{MAX_MONEDAS} - 4+4 TECHO 8")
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
                if reg_viejo and reg_viejo != reg_simple:
                    cierre_market_cambio(sym, reg, reg_viejo)
                    reset_si_cambio_regimen(sym, reg)
                REG_CONFIRMADO[sym] = reg_simple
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
                check_reset_diario(u)
                if user_id not in POSICIONES_ABIERTAS: POSICIONES_ABIERTAS[user_id] = []
                for pos in POSICIONES_ABIERTAS[user_id][:]:
                    try:
                        precio_actual = get_precio_robusto(pos["symbol"])
                        if precio_actual == 0: continue
                        es_short = es_short_real(pos.get("estrategia",""))
                        pnl_pct_actual = (precio_actual - pos["entrada"]) / pos["entrada"] * 100 if not es_short else (pos["entrada"] - precio_actual) / pos["entrada"] * 100
                        pos["profit_pct"] = pnl_pct_actual
                        if pnl_pct_actual < pos.get("min_pnl_pct", 0.0):
                            pos["min_pnl_pct"] = pnl_pct_actual
                        es_mojarra_inmortal = pos.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]
                        es_rescate = pos.get("es_rescate", False)
                        try:
                            dt_entry = datetime.fromisoformat(pos.get("hora",""))
                            if dt_entry.tzinfo is None: dt_entry = dt_entry.replace(tzinfo=TZ)
                            horas_hold = (ahora_art() - dt_entry).total_seconds()/3600
                        except: horas_hold = 0
                        reg_actual_corte = ESTADO.get("regimenes",{}).get(pos["symbol"],"").split()[0]
                        if reg_actual_corte == "CRASH":
                            limite_corte = CORTE_HORAS_CRASH_V614
                        elif pos.get("estrategia") in MADRES_MONTO:
                            limite_corte = CORTE_HORAS_MADRE
                        else:
                            limite_corte = CORTE_HORAS_V614
                        es_vieja_350 = pos.get("usdt",0) >= 100
                        es_corte_24h = (horas_hold >= limite_corte and not es_vieja_350)
                        if es_corte_24h:
                            print(f"[V61.5 CORTE {limite_corte}H] {pos['symbol']} {pos.get('estrategia')} {horas_hold:.1f}H -> CIERRE A MERCADO")
                        if es_rescate and es_mojarra_inmortal:
                            tp_usar = tp_rescate_escalonado(pos)
                        elif es_mojarra_inmortal:
                            tp_usar = get_tp_variable_mojarra(pos)
                        else:
                            tp_usar = pos.get("tp", TP_FIJO_RATA)
                            if pos.get("estrategia") in ["LOBO","LOBO_NEGRO"]: tp_usar = TP_FIJO_LOBO
                            elif pos.get("estrategia") in ["TIBURON","TIBURON_NEGRO"]: tp_usar = TP_FIJO_TIBURON_MIN
                            elif pos.get("estrategia") == "KRAKEN": tp_usar = TP_FIJO_KRAKEN
                            elif pos.get("estrategia") in ["RATA","RATA_NEGRA","RATITA","RATITA_BLANCA","RATITA_NEGRA","PIRANA_BLANCA","PIRANA_NEGRA"]: tp_usar = TP_FIJO_RATA
                            tp_usar = tp_rescate_proporcional(pos.get("estrategia"), tp_usar, horas_hold, pos.get("usdt",0))
                        if pos.get("estrategia") == "MOJARRA_NEGRA" and pos.get("usdt",0) >= 100 and not pos.get("es_rescate"):
                            tp_usar = pos.get("tp", 0.8)
                        tp_price = pos["entrada"] * (1 + tp_usar/100) if not es_short else pos["entrada"] * (1 - tp_usar/100)
                        sl_val = pos.get("sl", None)
                        if sl_val is None:
                            sl_val = ESTRATEGIAS_V45.get(pos.get("estrategia",""), {}).get("sl_neto", -3.0)
                            pos["sl"] = sl_val
                        if pos.get("estrategia") in NEGRAS and pos.get("estrategia") != "KRAKEN":
                            sl_val = -1.5
                            pos["sl"] = -1.5
                        if pos.get("estrategia") in SL_BESTIA_PCT and pos.get("usdt",0) < 100:
                            sl_val = SL_BESTIA_PCT[pos.get("estrategia")]
                            pos["sl"] = sl_val
                        sl_price = pos["entrada"] * (1 + sl_val/100) if not es_short else pos["entrada"] * (1 - sl_val/100)
                        cerrar = None
                        if es_corte_24h:
                            cerrar = "CORTE_24H"
                        elif not es_short:
                            if precio_actual >= tp_price: cerrar = "TP"
                            elif not es_mojarra_inmortal and precio_actual <= sl_price: cerrar = "SL"
                        else:
                            if precio_actual <= tp_price: cerrar = "TP"
                            elif not es_mojarra_inmortal and precio_actual >= sl_price: cerrar = "SL"
                        if cerrar:
                            ok_orden, res_orden, _precio_orden = ejecutar_orden_real(pos["symbol"], "BUY" if es_short else "SELL", pos["usdt"])
                            es_cierre_simulado = isinstance(res_orden, dict) and res_orden.get("simulado")
                            if es_cierre_simulado:
                                print(f"[PAPER] Cierro {pos['symbol']} {pos.get('estrategia')} {cerrar}")
                            pnl_bruto = (precio_actual - pos["entrada"]) / pos["entrada"] * pos["usdt"] if not es_short else (pos["entrada"] - precio_actual) / pos["entrada"] * pos["usdt"]
                            pnl = pnl_bruto - pos["usdt"] * COMISION_TOTAL/100
                            es_tp = cerrar == "TP"
                            if es_tp:
                                u["balance"]+=pnl; u["neto_hoy"]+=pnl; u["ganadas"]+=1
                                if pnl > 0: CONTADOR_TP_EXPANSION += pnl
                                intentar_expandir(user_id)
                            else:
                                u["balance"]+=pnl; u["neto_hoy"]+=pnl; u["perdidas"]+=1
                            estr = pos.get("estrategia", "MOJARRA")
                            if estr not in u.get("estrategias", {}): u["estrategias"][estr] = {"ops":0,"ganadas":0,"neto":0.0}
                            u["estrategias"][estr]["ops"]+=1; u["estrategias"][estr]["neto"]+=pnl
                            u["ops_hoy"]+=1
                            tag_rescate = " RESCATE" if es_rescate and es_mojarra_inmortal else ""
                            if cerrar == "CORTE_24H": tag_rescate = " CORTE_24H"
                            tag_paper = " PAPER" if pos.get("simulado") or es_cierre_simulado else ""
                            u["historial"].append(f"{ahora_art().strftime('%H:%M:%S')} {estr}{tag_rescate}{tag_paper} {pos['symbol']} {cerrar} ${pnl:+.2f} TP:{tp_usar:.1f}% MIN:{pos.get('min_pnl_pct',0.0):.2f}% V61.5 SIN CANDADO RANGO {RANGOS_DESDE_HASTA.get(estr)}")
                            try: notificar_cierre(pos["symbol"], estr+tag_rescate+tag_paper, precio_actual, pnl, pnl_pct_actual, es_tp=es_tp)
                            except: pass
                            POSICIONES_ABIERTAS[user_id].remove(pos)
                            guardar_datos()
                    except Exception as e: print(f"Error cierre V61.5 {e}")
                if not u.get("prendido", False): continue
                ok,motivo,symbol_elegido,estrategia_elegida,fuerza = detectar_BI_CEREBRO_DISTRIBUIDA()
                if ok and estrategia_elegida:
                    ok_cupo2, motivo_cupo2 = puede_abrir_V614(symbol_elegido, estrategia_elegida)
                    if not ok_cupo2:
                        print(f"[V61.5 CUPO] {motivo_cupo2}")
                        continue
                    usdt_a_usar = get_usdt_bestia(u["balance"], estrategia_elegida)
                    if estrategia_elegida in ["LOBO","LOBO_NEGRO"]: tp_final = TP_FIJO_LOBO
                    elif estrategia_elegida in ["TIBURON","TIBURON_NEGRO"]: tp_final = TP_FIJO_TIBURON_MIN
                    elif estrategia_elegida == "KRAKEN": tp_final = TP_FIJO_KRAKEN
                    elif estrategia_elegida in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA","MOJARRA_NEGRA"]: tp_final = TP_BASE_V594
                    else: tp_final = TP_FIJO_RATA
                    print(f"CAZANDO V61.5 {symbol_elegido} {estrategia_elegida} {motivo} ${usdt_a_usar} TP{tp_final}%")
                    lado = "SELL" if es_short_real(estrategia_elegida) else "BUY"
                    exito, res, precio = ejecutar_orden_real(symbol_elegido, lado, usdt_a_usar)
                    es_simulado = isinstance(res, dict) and res.get("simulado")
                    if es_simulado:
                        print(f"[PAPER] Abro {symbol_elegido} {estrategia_elegida} a ${precio:.2f}")
                    if exito:
                        ULTIMO_TRADE[f"{symbol_elegido}_{estrategia_elegida}"]=time.time()
                        pos = {"symbol": symbol_elegido, "estrategia": estrategia_elegida, "entrada": precio, "tp": tp_final, "sl": ESTRATEGIAS_V45[estrategia_elegida]["sl_neto"], "usdt": usdt_a_usar, "hora": ahora_art().isoformat(), "max_pnl": 0.0, "min_pnl_pct": 0.0, "max_precio": precio, "es_rescate": False, "tp_original": tp_final, "dt_rescate": time.time(), "timestamp": time.time(), "simulado": bool(es_simulado)}
                        if estrategia_elegida in NEGRAS and estrategia_elegida != "KRAKEN":
                            pos["sl"] = -1.5
                        if estrategia_elegida in SL_BESTIA_PCT:
                            pos["sl"] = SL_BESTIA_PCT[estrategia_elegida]
                        POSICIONES_ABIERTAS[user_id].append(pos)
                        reg_simple = ESTADO.get("regimenes",{}).get(symbol_elegido,"LINEAL").split()[0]
                        registrar_caza_V51(symbol_elegido, estrategia_elegida, reg_simple)
                        u["modo"]=f"{estrategia_elegida} {symbol_elegido} TP{pos['tp']:.1f}%"; u["mercado"]=motivo
                        b = BANDAS_ACTIVAS.get(symbol_elegido,{})
                        banda_txt = f"{b.get('entrada_tiburon',precio*0.97):.0f}->{b.get('tope',precio*1.10):.0f} {b.get('tipo','')}"
                        try:
                            tag_paper_msg = " PAPER" if es_simulado else ""
                            msg = f"🐺 PRESA CAZADA V61.5{tag_paper_msg} SIN CANDADO RANGO {RANGOS_DESDE_HASTA.get(estrategia_elegida)}\nPar: {symbol_elegido}\nEstrategia: {estrategia_elegida}\nEntrada: {fmt_precio(precio)}\nMonto: ${usdt_a_usar:.2f}\nTP: {tp_final:.1f}% FIJO | Banda: {banda_txt}\n{motivo[:120]}\n{WEB_URL}"
                            for uid in list(USUARIOS.keys()):
                                if USUARIOS[uid].get("prendido"):
                                    try: bot.send_message(uid, msg)
                                    except: pass
                        except: pass
            guardar_datos()
            time.sleep(10)
        except Exception as e:
            print(f"Error motor V61.5 {e}")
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
        estado_txt = f"V61.5 SIN CANDADOS {len(MONEDAS_ACTIVAS)}/{MAX_MONEDAS}" if u["prendido"] else "APAGADO"
        regs="\n".join([f"{k}:{v.split()[0]}" for k,v in ESTADO.get("regimenes",{}).items()]) or ESTADO['regimen'].split()[0]
        bot.send_message(m.chat.id,f"V61.5 IDEA MADRE {estado_txt}\n{regs}\nBal ${u['balance']:.2f}\n{WEB_URL}",reply_markup=get_menu())
    except Exception as e: print(f"START ERROR {e}")

@bot.message_handler(func=lambda m: m.text=="BALANCE")
def balance(m):
    try:
        u=get_user_data(m.chat.id)
        regs_txt = ""
        for k,v in ESTADO.get("regimenes",{}).items():
            reg_simple = v.split()[0]
            f = foto_mercado(k)
            cambio = f["cambio24"] if f else 0
            adx = f["adx"] if f else 0
            rsi = f["rsi_5m"] if f else 0
            regs_txt += f"{k}: {reg_simple} ({cambio:+.1f}%) ADX {adx:.0f} RSI {rsi:.0f}\n"
        posiciones = POSICIONES_ABIERTAS.get(m.chat.id, [])
        en_juego = sum([p.get("usdt",0) for p in posiciones])
        total = u["balance"]
        disponible = total - en_juego
        if disponible < 0: disponible = total
        total_acum = total - u.get("capital_inicial",10000)
        msg = f"🐺 V61.5 SIN CANDADOS {len(posiciones)} ABIERTAS\n━━━━━━━━━━━━━━\n📊 MERCADO:\n{regs_txt}\n💰 BALANCE:\nTotal: ${total:.2f}\nHoy: ${u.get('neto_hoy',0):+.2f} ({u.get('ganadas',0)} devoradas)\nAcumulado: ${total_acum:+.2f}\nEn Juego: ${en_juego:.0f} ({len(posiciones)} ordenes)\nDisponible: ${disponible:.2f}\n\n🎯 V61.5: SIN CANDADOS | CHICAS $10->$20 MADRES $20->$40 | 4+4 TECHO 8 | TP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H | SL NEGRAS -1.5% | ESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f}\n{WEB_URL}"
        bot.send_message(m.chat.id, msg, reply_markup=get_menu())
    except Exception as e: print(f"BALANCE ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="ORDENES")
def ordenes(m):
    try:
        uid = m.chat.id
        posiciones = POSICIONES_ABIERTAS.get(uid, [])
        if not posiciones:
            bot.send_message(m.chat.id, f"📋 ORDENES ABIERTAS 0 V61.5 SIN CANDADOS\n━━━━━━━━━━━━━━\nSin ordenes abiertas\nEn Juego Total: $0", reply_markup=get_menu())
            return
        msg = f"📋 ORDENES ABIERTAS {len(posiciones)} V61.5 SIN CANDADOS\n━━━━━━━━━━━━━━\n"
        total_juego = 0
        for i,p in enumerate(posiciones[:40],1):
            try:
                sym = p.get("symbol","?")
                entrada = p.get("entrada",0)
                try:
                    dt = datetime.fromisoformat(p.get("hora",""))
                    if dt.tzinfo is None: dt = dt.replace(tzinfo=TZ)
                    mins = int((ahora_art() - dt).total_seconds()/60)
                    horas_hold = mins/60
                except:
                    mins = 0; horas_hold = 0
                es_rescate = p.get("es_rescate", False) and p.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]
                if es_rescate: tp_pct = tp_rescate_escalonado(p)
                elif p.get("estrategia") in ["MOJARRA","MOJARRITA","MOJARRITA_SUPERVIVENCIA"]:
                    tp_pct = get_tp_variable_mojarra(p)
                else:
                    tp_pct = p.get("tp",0.8)
                    tp_pct = tp_rescate_proporcional(p.get("estrategia"), tp_pct, horas_hold, p.get("usdt",0))
                tp_precio = entrada * (1+tp_pct/100) if not es_short_real(p.get("estrategia","")) else entrada * (1-tp_pct/100)
                usdt = p.get("usdt",0)
                total_juego += usdt
                try:
                    hace = f"{mins}m" if mins<60 else f"{mins//60}h {mins%60}m"
                    if es_rescate: hace += f" RESCATE->{tp_pct:.1f}%"
                    limite_txt = CORTE_HORAS_MADRE if p.get("estrategia") in MADRES_MONTO else 24
                    if mins>=limite_txt*60: hace += f" -> CORTE {limite_txt}H"
                except: hace = "?"
                tag = "RESCATE" if es_rescate else (f"V61.5 ${usdt:.0f} RANGO {RANGOS_DESDE_HASTA.get(p.get('estrategia'))}" if usdt < 100 else "VIEJA $350")
                if p.get("simulado"): tag += " PAPER"
                msg += f"{i}. {sym} {p.get('estrategia')} {fmt_precio(entrada)} -> {fmt_precio(tp_precio)} | +{tp_pct:.1f}% | ${usdt:.0f} {tag} | {hace}\n"
            except: continue
        msg += f"\nEn Juego Total: ${total_juego:.0f} | 4+4 TECHO 8 POR MONEDA V61.5 SIN CANDADOS"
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
        msg = f"📜 HISTORIAL ULTIMAS {len(ultimas)} V61.5 SIN CANDADOS\n━━━━━━━━━━━━━━\n"
        for h in ultimas[::-1]: msg += f"{h[:90]}\n"
        msg += f"\nHoy: {u.get('ganadas',0)}/{u.get('ops_hoy',0)} | ${u.get('neto_hoy',0):+.2f}\nTotal Acum: ${u['balance']-u.get('capital_inicial',10000):+.2f}"
        bot.send_message(m.chat.id, msg, reply_markup=get_menu())
    except Exception as e: print(f"HISTORIAL ERROR: {e}")

@bot.message_handler(func=lambda m: m.text=="PRENDER")
def prender(m):
    u=get_user_data(m.chat.id); u["prendido"]=True; guardar_datos()
    bot.send_message(m.chat.id,f"MANADA PRENDIDA V61.5 SIN CANDADOS 4+4 TECHO 8 POR MONEDA\nCHICAS $10->$20 COMPOUND - MADRES $20->$40 - NADA DE PORCENTAJE DEL BALANCE\nTP 0.5%->12H 0.3%->18H 0.2% + CORTE 24H | LOBO 1.2% | TIBURON 5-10% | SL NEGRAS -1.5%\nESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f} CON TU OK, SIN PAUSAR",reply_markup=get_menu())

@bot.message_handler(func=lambda m: m.text=="EVOLUCIONAR")
def evolucionar(m):
    try:
        regs="\n".join([f"{k}: {v}" for k,v in ESTADO.get("regimenes",{}).items()])
        if ESCALABLE_ESPERANDO_OK and CANDIDATA_ESCALABLE.get("symbol"):
            sym = CANDIDATA_ESCALABLE.get("symbol")
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton(f"✅ SI SUMAMOS {sym}", callback_data=f"AUTH_ADD_{sym}"),
                   types.InlineKeyboardButton(f"❌ NO", callback_data=f"REJECT_{sym}"))
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR - HAY ESCALABLE ESPERANDO\n{sym} esperando tu OK.\nMientras tanto SIGO CAZANDO.\n\n{regs}", reply_markup=kb)
            return
        if CONTADOR_TP_EXPANSION >= META_PROFIT_PARA_EXPANDIR:
            intentar_expandir(m.chat.id)
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR - Llegaste a ${CONTADOR_TP_EXPANSION:.2f}, te mandé la propuesta arriba.\n{regs}", reply_markup=get_menu())
        else:
            bot.send_message(m.chat.id, f"🐺 EVOLUCIONAR V61.5\nFaltan ${META_PROFIT_PARA_EXPANDIR - CONTADOR_TP_EXPANSION:.2f} para el próximo escalable.\nProfit actual: ${CONTADOR_TP_EXPANSION:.2f}/${META_PROFIT_PARA_EXPANDIR:.0f}\nMonedas: {len(MONEDAS_ACTIVAS)}/40\n\nPara destrabar: CANCELAR ESCALABLE\n\n{regs}", reply_markup=get_menu())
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
            bot.send_message(m.chat.id, f"💰 RETIRAR GANANCIAS\nNo hay ganancia para retirar.\nBalance: ${u['balance']:.2f}\nGanancia: ${ganancia:+.2f}\nEn juego: ${en_juego:.0f}", reply_markup=get_menu())
            return
        u["balance"] = u.get("capital_inicial", 10000)
        u["neto_hoy"] = 0.0
        CONTADOR_TP_EXPANSION = 0
        guardar_datos()
        bot.send_message(m.chat.id, f"💰 RETIRO GANANCIAS OK V61.5\nRetirado: ${ganancia:+.2f}\nBalance ahora: ${u['balance']:.2f}\nEn juego sigue: ${en_juego:.0f}\nSeguimos cazando con {len(MONEDAS_ACTIVAS)}/40", reply_markup=get_menu())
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
        bot.send_message(m.chat.id, f"⚠️ RETIRAR TODO - CONFIRMÁS?\nBalance: ${total:.2f}\nGanancia: ${ganancia:+.2f}\nEn juego: ${en_juego:.0f} en {len(posiciones)} ordenes\n\nSi confirmás: apago la manada y dejo el balance en capital base.\nLas posiciones abiertas se cierran con TP/SL.", reply_markup=kb)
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
        bot.send_message(m.chat.id, f"✅ ESCALABLE CANCELADO\n{sym} rechazado.\nSeguimos con {len(MONEDAS_ACTIVAS)}/40.", reply_markup=get_menu())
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
            ESTADO["regimenes"].setdefault(nueva, f"LINEAL Iniciada por ESCALABLE V61.5 con ${profit_usado:.0f}")
            CONTADOR_TP_EXPANSION = 0
            ESCALABLE_ESPERANDO_OK = False
            CANDIDATA_ESCALABLE = {"symbol": None, "profit": 0.0, "analisis": {}}
            guardar_datos()
            bot.send_message(m.chat.id, f"🐺 V61.5 ESCALABLE OK\n{nueva} sumada con ${profit_usado:.0f}\nAhora {len(MONEDAS_ACTIVAS)}/40 monedas", reply_markup=get_menu())
        else:
            ESCALABLE_ESPERANDO_OK = False
            bot.send_message(m.chat.id, "Ya agregada o tope 40/40.", reply_markup=get_menu())
    except Exception as e:
        print(f"ACEPTAR ESCALABLE ERROR: {e}")

def info_sym(sym):
    try:
        f = foto_mercado(sym)
        reg_full = ESTADO.get("regimenes",{}).get(sym,"LINEAL")
        reg = reg_full.split()[0] if reg_full else "LINEAL"
        if not f:
            return {"regimen": reg, "reg_detalle": reg_full, "cambio24": 0.0, "adx": 0.0, "rsi": 50.0,
                    "ema": "EMA200?", "atr": 0.0, "vol": 1.0, "precio": get_precio_robusto(sym),
                    "madre": "NORMAL", "mejor_estrategia": estrategia_prevista(reg_full),
                    "banda_inf": 1.0, "banda_sup": 2.0, "v51_nivel": 1, "v51_contador": {},
                    "v56_nivel_negra": 1, "v56_contador_negra": {}}
        banda = BANDAS_ACTIVAS.get(sym,{})
        return {"regimen": str(reg), "reg_detalle": str(reg_full), "cambio24": float(f["cambio24"]),
                "adx": float(f["adx"]), "rsi": float(f["rsi_5m"]),
                "ema": "SOBRE EMA200" if f["precio"] > f["ema200"] else "BAJO EMA200",
                "atr": float(f["atr_pct"]), "vol": float(f["vol_mult"]), "precio": float(f["precio"]),
                "madre": str(banda.get("tipo","NORMAL")),
                "mejor_estrategia": str(estrategia_prevista(reg_full)),
                "banda_inf": float(banda.get("entrada_tiburon", f["precio"]*0.97)),
                "banda_sup": float(banda.get("tope", f["precio"]*1.03)),
                "v51_nivel": 1, "v51_contador": {}, "v56_nivel_negra": 1, "v56_contador_negra": {}}
    except Exception as e:
        return {"regimen":"LINEAL","cambio24":0.0,"adx":0.0,"rsi":50.0,"ema":"EMA200?","atr":0.0,"vol":1.0,
                "precio":get_precio_robusto(sym),"madre":"NORMAL","mejor_estrategia":"V61.5 SIN CANDADOS",
                "banda_inf":1.0,"banda_sup":2.0,"v51_nivel":1,"v51_contador":{},
                "v56_nivel_negra":1,"v56_contador_negra":{}}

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
            res[sym] = {"regimen": str(inf.get("regimen","LINEAL")), "cambio24": float(inf.get("cambio24",0.0)),
                        "adx": float(inf.get("adx",0.0)), "madre": str(inf.get("madre","NORMAL")),
                        "rsi": float(inf.get("rsi",50.0)), "ema": str(inf.get("ema","")),
                        "atr": float(inf.get("atr",0.0)), "vol": float(inf.get("vol",1.0)),
                        "mejor_estrategia": str(inf.get("mejor_estrategia","V61.5")),
                        "v51_nivel": 1, "v51_contador": {}, "v56_nivel_negra": 1, "v56_contador_negra": {},
                        "precio": float(inf.get("precio",0.0)),
                        "banda_inf": float(inf.get("banda_inf",1.0)), "banda_sup": float(inf.get("banda_sup",2.0))}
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
    html = '''<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>V61.5 SIN CANDADOS</title><script src="https://s3.tradingview.com/tv.js"></script><style>body{margin:0;background:#0f1115;color:#d1d4dc;font-family:Arial}.top{padding:12px;background:#1e222d;position:sticky;top:0;z-index:20;border-bottom:2px solid #00ff88;font-size:12px;white-space:nowrap;overflow:auto}.grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;padding:6px}.card{background:#1e222d;border-radius:8px;overflow:hidden;border:1px solid #2a2e39}.det{font-family:monospace;font-size:11px;padding:8px;background:#0e1a0e;color:#a5fca5;line-height:1.4}.det b{color:#ffcc00}.det.est{color:#00ff88;font-weight:bold}</style></head><body><div class="top" id="info">V61.5 SIN CANDADOS - Cargando...</div><div class="grid" id="grid"></div><script>async function init(){let a=await (await fetch('/api/data')).json();let MONEDAS=a.monedas||["BTCUSDT","BNBUSDT"];document.getElementById('grid').innerHTML="";MONEDAS.forEach(sym=>{let id='tv_'+sym;let c=document.createElement('div');c.className='card';c.innerHTML=`<div id="${id}" style="height:320px"></div><div class="det" id="det-${sym}">${sym}...</div>`;document.getElementById('grid').appendChild(c);new TradingView.widget({autosize:true,symbol:"BINANCE:"+sym,interval:"5",container_id:id,theme:"dark",style:"1",locale:"es"});});load();}async function load(){try{let a=await (await fetch('/api/data')).json();document.getElementById('info').innerHTML=`V61.5 SIN CANDADOS ${a.monedas.length}/40 | $${a.balance?.toFixed(2)||''} | ${Object.entries(a.regimenes||{}).map(e=>e[0].replace('USDT','')+':'+e[1].split('|')[0]).join(' | ')} | PROFIT $${a.tps_actual?.toFixed(2)}/$${a.meta_proxima}`;}catch(e){}try{let d=await (await fetch('/api/detalles_mercado')).json();for(let k in d){let el=document.getElementById('det-'+k);if(el&&d[k]){let x=d[k];let cambio=(x.cambio24>=0?'+':'')+Number(x.cambio24).toFixed(2)+'%';el.innerHTML=`<b>REGIMEN:</b> ${x.regimen} (${cambio}) ADX ${Number(x.adx).toFixed(1)} ATR ${Number(x.atr).toFixed(2)}% Vol ${Number(x.vol).toFixed(2)}x RSI ${Number(x.rsi).toFixed(1)} ${x.ema}<br><span class="est">ESTRATEGIA: ${x.mejor_estrategia} | $${Number(x.precio).toFixed(2)} V61.5 SIN CANDADOS</span>`;}}}catch(e){}}init();setInterval(load,5000);</script></body></html>'''
    return render_template_string(html, monedas=MONEDAS_ACTIVAS)

@app.route('/api/data')
def api_data():
    try:
        target=ADMINS_IDS[0]
        if target not in USUARIOS: get_user_data(target)
        u=USUARIOS[target]
        bandas_txt = f"V61.5 SIN CANDADOS 4+4 TECHO 8 + MONTO FIJO + ESCALABLE ${META_PROFIT_PARA_EXPANDIR:.0f}"
        ganancia_total = u["balance"]-u["capital_inicial"]
        return jsonify({"balance":u["balance"],"capital_inicial":u["capital_inicial"],"neto_hoy":u["neto_hoy"],"modo":u["modo"],"mercado":u["mercado"],"regimen_btc":ESTADO.get("regimen","LINEAL"),"regimenes":ESTADO.get("regimenes",{}),"estrategias":u["estrategias"],"monedas":MONEDAS_ACTIVAS,"ganancia_total":ganancia_total,"bandas":BANDAS_ACTIVAS,"bandas_txt":bandas_txt,"posiciones":POSICIONES_ABIERTAS.get(target,[]),"precios":{},"meta_proxima":META_PROFIT_PARA_EXPANDIR,"tps_actual":CONTADOR_TP_EXPANSION,"v51_contadores":CONTADOR_POR_REGIMEN,"v51_niveles":EVOLUCION_NIVEL,"v56_contadores_negra":CONTADOR_NEGRA_POR_REGIMEN,"v56_niveles_negra":EVOLUCION_NIVEL_NEGRA, "escalable_esperando": ESCALABLE_ESPERANDO_OK, "candidata": CANDIDATA_ESCALABLE})
    except Exception as e:
        return jsonify({"balance":10000,"capital_inicial":10000,"neto_hoy":0,"modo":"OK","mercado":"OK","regimen_btc":"LINEAL","regimenes":ESTADO.get("regimenes",{}),"estrategias":{},"monedas":MONEDAS_ACTIVAS,"ganancia_total":0,"bandas":BANDAS_ACTIVAS,"bandas_txt":"OK","posiciones":[],"precios":{},"meta_proxima":100,"tps_actual":CONTADOR_TP_EXPANSION}),200

if True:
    cargar_datos()
    for sym in MONEDAS_ACTIVAS:
        ESTADO["regimenes"].setdefault(sym, "LINEAL_MUERTO Inicializado V61.5 SIN CANDADOS")
        REG_ANT.setdefault(sym, "LINEAL_MUERTO")
        REG_CONFIRMADO.setdefault(sym, "LINEAL_MUERTO")
        REG_PENDIENTE.setdefault(sym, "LINEAL_MUERTO")
    t = threading.Thread(target=motor_v45, daemon=False); t.start()
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=int(os.getenv('PORT', 10000)), debug=False, use_reloader=False), daemon=False).start()
    print("V61.5 SIN CANDADOS + MONTO FIJO CHICAS $10->$20 MADRES $20->$40 - 4+4 TECHO 8")
    import logging
    logging.getLogger('telebot').setLevel(logging.ERROR)
    while True:
        try:
            try:
                bot.delete_webhook(drop_pending_updates=True)
                print("V61.5 Webhook borrado - polling unico SIN CANDADOS")
                time.sleep(3)
            except Exception as e_wh: print(f"Webhook {e_wh}")
            bot.infinity_polling(timeout=60, long_polling_timeout=60, allowed_updates=["message", "callback_query"], skip_pending=True)
        except Exception as e:
            err_txt = str(e).lower()
            if "429" in err_txt or "too many" in err_txt:
                print(f"[ANTI-429] Telegram saturado, duermo 15s: {e}")
                time.sleep(15)
            else:
                print(f"Bot polling error V61.5 {e} - reintento en 10s")
                time.sleep(10)
