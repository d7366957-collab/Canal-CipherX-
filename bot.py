import asyncio
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot
from web3 import Web3

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
RPC_URL = os.getenv("RPC_URL", "https://bsc-dataseed.binance.org/").strip()

INTERVALO_SEGUNDOS = 25 * 60  # 25 minutos
MIN_USDT = 5.0
MAX_USDT = 30.0
BLOQUES_A_REVISAR = 120       # ~6 minutos de actividad en BSC cada 25 min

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

NOMBRES_50 = [
    "Alejandro Parra", "Sofía Mendoza", "Mateo Ruiz", "Valentina Castro",
    "Lucas Herrera", "Camila Vargas", "Diego Morales", "Isabella Silva",
    "Sebastián Ortiz", "Valeria Rojas", "Daniel Navarro", "Martina Jiménez",
    "Andrés Domínguez", "Lucía Ramos", "Tomás Gil", "Paula Serrano",
    "Javier Blanco", "Elena Molina", "Samuel Delgado", "Carla Suárez",
    "Nicolás Ortega", "Sara Garrido", "David Iglesias", "Abril Santos",
    "Hugo Cortés", "Alba Castillo", "Adrián Rubio", "Nerea Marín",
    "Martín León", "Claudia Lozano", "Álvaro Márquez", "Emma Méndez",
    "Gabriel Cruz", "Jimena Flores", "Bruno Reyes", "Vera Cabrera",
    "Mario Peña", "Aitana Vega", "Óscar Campos", "Noa Fuentes",
    "Iker Carrasco", "Lola Pascual", "Raúl Caballero", "Celia Nieto",
    "Víctor Hidalgo", "Triana Aguilera", "Marcos Prieto", " Daniela Montes",
    "Emilio Soler", "Gala Benítez",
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
    # Mantiene los últimos 5,000 hashes para que el archivo no crezca sin límite
    lista = list(hashes)[-5000:]
    ARCHIVO_PUBLICADOS.write_text(json.dumps(lista, indent=2), encoding="utf-8")


def formatear_fecha(timestamp: int) -> str:
    dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return dt.strftime("en %b %d, %Y at %H:%M UTC.")


def buscar_operacion_nueva(w3: Web3, publicados: set[str]):
    contract = w3.eth.contract(address=USDT_BEP20, abi=TRANSFER_ABI)
    latest_block = w3.eth.block_number
    from_block = max(0, latest_block - BLOQUES_A_REVISAR)

    logs = contract.events.Transfer.get_logs(fromBlock=from_block, toBlock=latest_block)

    # Recorremos de más reciente a más antigua para priorizar operaciones frescas
    for ev in reversed(logs):
        tx_hash = ev["transactionHash"].hex()
        if not tx_hash.startswith("0x"):
            tx_hash = "0x" + tx_hash

        if tx_hash in publicados:
            continue

        monto = ev["args"]["value"] / (10 ** 18)
        if MIN_USDT <= monto <= MAX_USDT:
            block = w3.eth.get_block(ev["blockNumber"])
            fecha_str = formatear_fecha(block["timestamp"])
            nombre = random.choice(NOMBRES_50)

            # Formateo limpio del monto (ej. 15.4 o 12.5)
            monto_texto = f"{monto:.4f}".rstrip("0").rstrip(".")

            mensaje = (
                "Pago aleatorio de la blockchain\n\n"
                f"👤Usuario: {nombre}\n"
                f"💸Monto: {monto_texto}usdt/bep20\n"
                f"📅Fecha:  {fecha_str}\n"
                "⚡️Estado: Aprobado ✅\n\n"
                f"https://bscscan.com/tx/{tx_hash}"
            )
            return tx_hash, mensaje

    return None, None


async def ciclo_principal() -> None:
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("Falta configurar BOT_TOKEN o CHANNEL_ID en el archivo .env")

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise ConnectionError(f"No se pudo conectar al RPC: {RPC_URL}")

    bot = Bot(token=BOT_TOKEN)
    publicados = cargar_publicados()

    print("Bot iniciado. Intervalo de publicación: cada 25 minutos.")

    while True:
        try:
            tx_hash, mensaje = buscar_operacion_nueva(w3, publicados)
            if tx_hash and mensaje:
                await bot.send_message(
                    chat_id=CHANNEL_ID,
                    text=mensaje,
                    disable_web_page_preview=True,
                )
                publicados.add(tx_hash)
                guardar_publicados(publicados)
                print(f"[OK] Publicada TX {tx_hash}")
            else:
                print("[INFO] No se encontró ninguna TX nueva en el rango de 5 a 30 USDT.")
        except Exception as e:
            print(f"[ERROR] Fallo en el ciclo: {e}")

        await asyncio.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    asyncio.run(ciclo_principal())
