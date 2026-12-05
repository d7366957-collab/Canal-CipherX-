import asyncio
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from web3 import Web3
from web3.middleware import geth_poa_middleware

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
RPC_URL = os.getenv("RPC_URL", "https://bsc-dataseed.binance.org/").strip()

# ⏱️ Intervalos
INTERVALO_PAGOS = 14 * 60      # 14 minutos
INTERVALO_DEPOSITOS = 18 * 60  # 18 minutos

# Rangos
MIN_USDT = 5.0
MAX_USDT = 30.0
MONTOS_DEPOSITOS = [10.0, 30.0, 50.0, 100.0] # Números fijos para depósitos
BLOQUES_A_REVISAR = 20 

# 🖼️ URL DE LA IMAGEN
URL_IMAGEN = "https://raw.githubusercontent.com/d7366957-collab/Canal-CipherX-/3dbb21a26a8371e5db7537d8077c6b5bf2e66b0d/4db6520f-9ada-4c1d-9650-e15b4c1f90da.jpg"

# 🔗 ENLACE PARA EL BOTÓN
URL_BOTON = "https://t.me/CipherX_Trade_bot"

USDT_BEP20 = Web3.to_checksum_address("0x55d398326f99059fF775485246999027B3197955")

TRANSFER_ABI = [
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "from", "type": "address"},
            {"indexed": True, "name": "to", "type": "address"},
            {"indexed": False, "name": "value", "type": "uint256"},
        ],
        "name": "Transfer",
        "type": "event",
    }
]

# 👤 50 NOMBRES VARIADOS Y REALISTAS
NOMBRES_TELEGRAM = [
    "Kevin", "DanielCrypto", "ElMati", "SergioG", "BrianTrades",
    "Lucho99", "CryptoPanda", "DavidMartinez", "ElPela", "AndresFX",
    "Javi", "TommyGun", "CarlosAr", "Santi_D", "MikeRo",
    "ElPibe", "FerCrypto", "JuanPablo10", "NicoTrader", "Dani88",
    "IvanEth", "Pablo", "CristianX", "RuloG", "MaxiTrade",
    "EmiBTC", "Gonza", "DiegoM", "LeandroP", "TomiDev",
    "ManuV", "JereCrypto", "Fran22", "NicoB", "SebaM",
    "Rodri", "MatiasP", "AgusD", "LucasFT", "JoacoT",
    "MarcoEth", "LeoTrader", "FedeV", "Tato", "NahuelG",
    "RamiroX", "Bruno", "AlanM", "DamianZ", "AlexPro"
]

ARCHIVO_PUBLICADOS = Path("publicados.json")


def cargar_publicados() -> set[str]:
    if not ARCHIVO_PUBLICADOS.exists():
        return set()
    try:
        data = json.loads(ARCHIVO_PUBLICADOS.read_text(encoding="utf-8"))
        return set(data) if isinstance(data, list) else set()
    except Exception:
        return set()


def guardar_publicados(hashes: set[str]) -> None:
    lista = list(hashes)[-5000:]
    ARCHIVO_PUBLICADOS.write_text(json.dumps(lista, indent=2), encoding="utf-8")


def formatear_fecha(timestamp: int) -> str:
    dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    meses_ingles = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    mes = meses_ingles[dt.month - 1]
    return f"{mes} {dt.day:02d}, {dt.year} at {dt.strftime('%H:%M')} UTC"


# --- LÓGICA DE BÚSQUEDA ---
def buscar_operacion(w3: Web3, publicados: set[str], tipo: str):
    contract = w3.eth.contract(address=USDT_BEP20, abi=TRANSFER_ABI)
    latest_block = w3.eth.block_number
    from_block = max(0, latest_block - BLOQUES_A_REVISAR)

    try:
        logs = contract.events.Transfer.get_logs(fromBlock=from_block, toBlock=latest_block)
        logs = list(logs)
        random.shuffle(logs)

        for ev in logs:
            tx_hash = ev["transactionHash"].hex()
            if not tx_hash.startswith("0x"):
                tx_hash = "0x" + tx_hash

            if tx_hash in publicados:
                continue

            # 1. Obtenemos el monto exacto de la blockchain
            monto_raw = ev["args"]["value"] / (10 ** 18)
            
            # 2. Lo redondeamos a 2 decimales para que coincida con el mensaje
            monto_redondeado = round(float(monto_raw), 2)
            monto_texto = f"{monto_redondeado:.2f}" 
            
            # Validación según el tipo
            es_valido = False
            if tipo == "pago":
                # Para los pagos, usamos el monto redondeado
                if MIN_USDT <= monto_redondeado <= MAX_USDT:
                    es_valido = True
            elif tipo == "deposito":
                # 🔥 AQUÍ ESTÁ LA CORRECCIÓN ESTRICTA 🔥
                # Verificamos si el monto redondeado está EXACTAMENTE en la lista (10.0, 30.0, 50.0, 100.0)
                if monto_redondeado in MONTOS_DEPOSITOS:
                    es_valido = True

            if es_valido:
                block = w3.eth.get_block(ev["blockNumber"])
                fecha_str = formatear_fecha(block["timestamp"])
                
                # 🏦 FORMATO DEL MENSAJE PARA DEPÓSITOS
                if tipo == "deposito":
                    titulo = "🏦 <b>CipherX — New Deposit</b> 📥"
                    etiqueta = "Deposit Amount"
                # 🚀 FORMATO DEL MENSAJE PARA PAGOS
                else:
                    titulo = "🚀 <b>CipherX — Payment Sent</b> 💰"
                    etiqueta = "Amount"

                mensaje = (
                    f"{titulo}\n\n"
                    f"👤 <b>User:</b> {{nombre_actual}}\n\n"
                    f"💸 <b>{etiqueta}:</b> {monto_texto} USDT/BEP20\n\n"
                    f"📅 <b>Date:</b> {fecha_str}\n\n"
                    "⚡️ <b>Status:</b> Approved ✅\n\n"
                    f"🔗 <a href='https://bscscan.com/tx/{tx_hash}'>View on BscScan</a>"
                )
                return tx_hash, mensaje

    except Exception as e:
        print(f"[WARNING] Error en busqueda ({tipo}): {e}")
        return None, None

    return None, None


# --- ENVÍO A TELEGRAM ---
async def enviar_mensaje(bot: Bot, tx_hash: str, mensaje_template: str, indice_nombre: int, publicados: set[str]):
    nombre_actual = NOMBRES_TELEGRAM[indice_nombre]
    mensaje_final = mensaje_template.replace("{nombre_actual}", nombre_actual)
    
    teclado = InlineKeyboardMarkup([
        [InlineKeyboardButton(text="🚀 Open CipherX", url=URL_BOTON)]
    ])

    await bot.send_photo(
        chat_id=CHANNEL_ID,
        photo=URL_IMAGEN,
        caption=mensaje_final, 
        reply_markup=teclado,
        parse_mode="HTML" 
    )
    publicados.add(tx_hash)
    guardar_publicados(publicados)
    print(f"[OK] Publicado TX {tx_hash} | Usuario: {nombre_actual}")
    
    return (indice_nombre + 1) % len(NOMBRES_TELEGRAM)


# --- CICLO 1: PAGOS NORMALES (Cada 14 min) ---
async def ciclo_pagos(bot: Bot, w3: Web3, publicados: set[str]):
    indice_nombre = 0
    print(f"🤖 Ciclo de Pagos iniciado. Intervalo: 14 minutos.")
    
    while True:
        try:
            tx_hash, mensaje = buscar_operacion(w3, publicados, "pago")
            if tx_hash:
                indice_nombre = await enviar_mensaje(bot, tx_hash, mensaje, indice_nombre, publicados)
            else:
                print("[INFO] No se encontro TX de pago (5-30 USDT).")
        except Exception as e:
            print(f"[ERROR] Fallo en ciclo de pagos: {e}")
            
        print("💤 Esperando 14 minutos para el siguiente pago...")
        await asyncio.sleep(INTERVALO_PAGOS)


# --- CICLO 2: DEPÓSITOS FIJOS (Cada 18 min) ---
async def ciclo_depositos(bot: Bot, w3: Web3, publicados: set[str]):
    # Empezamos en el indice 25 para que use la otra mitad de los nombres y no choquen
    indice_nombre = 25 
    print(f"🤖 Ciclo de Depositos iniciado. Intervalo: 18 minutos.")
    
    while True:
        try:
            tx_hash, mensaje = buscar_operacion(w3, publicados, "deposito")
            if tx_hash:
                indice_nombre = await enviar_mensaje(bot, tx_hash, mensaje, indice_nombre, publicados)
            else:
                print("[INFO] No se encontro TX de deposito (10, 30, 50, 100 USDT).")
        except Exception as e:
            print(f"[ERROR] Fallo en ciclo de depositos: {e}")
            
        print("💤 Esperando 18 minutos para el siguiente deposito...")
        await asyncio.sleep(INTERVALO_DEPOSITOS)


# --- FUNCIÓN PRINCIPAL ---
async def main():
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("Faltan BOT_TOKEN o CHANNEL_ID en el archivo .env")

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    w3.middleware_onion.inject(geth_poa_middleware, layer=0)
    
    if not w3.is_connected():
        raise ConnectionError(f"No se pudo conectar al RPC: {RPC_URL}")

    bot = Bot(token=BOT_TOKEN)
    publicados = cargar_publicados()

    print("========================================")
    print("   BOT CIPHERX INICIADO CON EXITO")
    print("========================================")

    # Ejecutamos ambos ciclos al mismo tiempo e infinitamente
    await asyncio.gather(
        ciclo_pagos(bot, w3, publicados),
        ciclo_depositos(bot, w3, publicados)
    )

if __name__ == "__main__":
    asyncio.run(main())
