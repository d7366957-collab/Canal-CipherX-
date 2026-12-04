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

# ⏱️ Intervalo de 26 minutos
INTERVALO_SEGUNDOS = 14 * 60
MIN_USDT = 5.0
MAX_USDT = 30.0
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


def buscar_operacion_nueva(w3: Web3, publicados: set[str]):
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

            monto = ev["args"]["value"] / (10 ** 18)
            
            if MIN_USDT <= monto <= MAX_USDT:
                block = w3.eth.get_block(ev["blockNumber"])
                fecha_str = formatear_fecha(block["timestamp"])
                monto_texto = f"{monto:.2f}" 

                # 🇬🇧 MENSAJE EN INGLÉS (Sin rayas, con espacios)
                mensaje = (
                    "🚀 <b>CipherX — Payment Sent</b> 💰\n\n"
                    f"👤 <b>User:</b> {{nombre_actual}}\n\n"
                    f"💸 <b>Amount:</b> {monto_texto} USDT/BEP20\n\n"
                    f"📅 <b>Date:</b> {fecha_str}\n\n"
                    "⚡️ <b>Status:</b> Approved ✅\n\n"
                    f"🔗 <a href='https://bscscan.com/tx/{tx_hash}'>View on BscScan</a>"
                )
                return tx_hash, mensaje

    except Exception as e:
        print(f"[WARNING] Error querying the blockchain: {e}")
        return None, None

    return None, None


async def ciclo_principal() -> None:
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("Missing BOT_TOKEN or CHANNEL_ID in .env file")

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    w3.middleware_onion.inject(geth_poa_middleware, layer=0)
    
    if not w3.is_connected():
        raise ConnectionError(f"Could not connect to RPC: {RPC_URL}")

    bot = Bot(token=BOT_TOKEN)
    publicados = cargar_publicados()
    
    # 🔄 Variable para controlar el orden estricto
    indice_nombre = 0

    print("🤖 CipherX Bot started. Publishing interval: every 26 minutes.")

    while True:
        try:
            tx_hash, mensaje_template = buscar_operacion_nueva(w3, publicados)
            
            if tx_hash:
                # Seleccionamos el nombre en orden
                nombre_actual = NOMBRES_TELEGRAM[indice_nombre]
                
                # Reemplazamos el nombre en el mensaje
                mensaje_final = mensaje_template.replace("{nombre_actual}", nombre_actual)
                
                # Avanzamos el índice (del 0 al 49 y vuelve a empezar)
                indice_nombre = (indice_nombre + 1) % len(NOMBRES_TELEGRAM)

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
                print(f"[OK] Published TX {tx_hash} with User: {nombre_actual}")
            else:
                print("[INFO] No new TX found in the 5 to 30 USDT range.")
        except Exception as e:
            print(f"[ERROR] Main loop failure: {e}")

        print("💤 Waiting 26 minutes for the next cycle...")
        await asyncio.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    asyncio.run(ciclo_principal())
