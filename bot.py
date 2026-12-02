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

# ⚠️ IMPORTANTE: Para producción, cambia esta URL por una de Ankr o QuickNode (con tu API Key).
# Las URLs públicas gratuitas suelen dar error -32005 (límite excedido) si hay mucho tráfico.
RPC_URL = os.getenv("RPC_URL", "https://bsc-dataseed.binance.org/").strip()

INTERVALO_SEGUNDOS = 25 * 60  # 25 minutos
MIN_USDT = 5.0
MAX_USDT = 30.0

# Reducido a 20 bloques para evitar que el RPC público te bloquee por exceso de peticiones
# (BSC genera un bloque cada 3 segundos, 20 bloques = 1 minuto de actividad)
BLOQUES_A_REVISAR = 20 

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

# Lista de 50 nombres estilo perfil de Telegram (SIN el símbolo @)
NOMBRES_TELEGRAM = [
    "Alejandro Parra", "Sofia Mendoza", "Mateo Ruiz", "Valentina Castro", "CryptoKing99",
    "El Inversor", "BSC Whale", "Satoshi Jr", "Moon Boy", "Airdrop Hunter",
    "Trader Pro", "Binance User", "Crypto Lover", "El Rey del BTC", "Alpha Trader",
    "DeFi Master", "Token Whale", "Smart Money", "Pump It Up", "Blockchain Guru",
    "Web3 Explorer", "Diamond Hands", "HODLer", "BullRun 2026", "Crypto Ninja",
    "USDT King", "Bep20 User", "Fast Trader", "Secure Wallet", "MetaMask Pro",
    "Arbitrum Fan", "Solana Boy", "Eth Maxi", "P2P Master", "Chad Crypto",
    "Sniper Bot", "Yield Farmer", "Staking King", "NFT Collector", "Gas Fee Hater",
    "Ledger User", "Trezor Safe", "BinancePay", "TrustWallet 01", "CryptoDegen",
    "Altcoin Seeker", "Bitcoin Believer", "Shiba Army", "Doge Fan", "Pepe Investor"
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
    # Formato: "en Dec 02, 2026 at 00:28."
    return dt.strftime("en %b %d, %Y at %H:%M.")


def buscar_operacion_nueva(w3: Web3, publicados: set[str]):
    contract = w3.eth.contract(address=USDT_BEP20, abi=TRANSFER_ABI)
    latest_block = w3.eth.block_number
    from_block = max(0, latest_block - BLOQUES_A_REVISAR)

    try:
        # Buscamos los eventos de transferencia en el rango de bloques
        logs = contract.events.Transfer.get_logs(fromBlock=from_block, toBlock=latest_block)
        
        # Mezclamos los logs para que la transacción seleccionada sea aleatoria 
        # y no siempre la primera que aparezca en el bloque
        random.shuffle(logs)

        for ev in logs:
            tx_hash = ev["transactionHash"].hex()
            if not tx_hash.startswith("0x"):
                tx_hash = "0x" + tx_hash

            # Si ya lo publicamos antes, saltar
            if tx_hash in publicados:
                continue

            # Convertir el monto de Wei a USDT (18 decimales)
            monto = ev["args"]["value"] / (10 ** 18)
            
            # Filtrar solo montos entre 5 y 30 USDT
            if MIN_USDT <= monto <= MAX_USDT:
                # Obtener el bloque para sacar la fecha exacta
                block = w3.eth.get_block(ev["blockNumber"])
                fecha_str = formatear_fecha(block["timestamp"])
                
                # Seleccionar nombre aleatorio (sin @)
                nombre = random.choice(NOMBRES_TELEGRAM)
                
                # Formatear monto a 2 decimales (ej. 15.40)
                monto_texto = f"{monto:.2f}" 

                # Armar el mensaje con el formato exacto
                mensaje = (
                    "🚀CipherX— Pago enviado 💰\n\n"
                    f"👤Usuario: {nombre}\n"
                    f"💸Monto: {monto_texto}usdt/bep20\n"
                    f"📅Fecha:  {fecha_str}\n"
                    "⚡️Estado: Aprobado ✅\n\n"
                    f"https://bscscan.com/tx/{tx_hash}"
                )
                return tx_hash, mensaje

    except Exception as e:
        # Si el RPC falla (por ejemplo, error -32005 de límite), lo atrapamos aquí
        # para que el bot no se caiga y espere al siguiente ciclo.
        print(f"[WARN] Error al consultar la blockchain (posible rate limit): {e}")
        return None, None

    return None, None


async def ciclo_principal() -> None:
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("Falta configurar BOT_TOKEN o CHANNEL_ID en el archivo .env")

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise ConnectionError(f"No se pudo conectar al RPC: {RPC_URL}")

    bot = Bot(token=BOT_TOKEN)
    publicados = cargar_publicados()

    print("🤖 Bot CipherX iniciado. Intervalo de publicación: cada 25 minutos.")

    while True:
        try:
            tx_hash, mensaje = buscar_operacion_nueva(w3, publicados)
            if tx_hash and mensaje:
                await bot.send_message(
                    chat_id=CHANNEL_ID,
                    text=mensaje,
                    disable_web_page_preview=False, # Muestra la tarjeta de vista previa de BscScan
                )
                publicados.add(tx_hash)
                guardar_publicados(publicados)
                print(f"[OK] Publicada TX {tx_hash}")
            else:
                print("[INFO] No se encontró ninguna TX nueva en el rango de 5 a 30 USDT.")
        except Exception as e:
            print(f"[ERROR] Fallo en el ciclo principal: {e}")

        print(f"💤 Esperando {INTERVALO_SEGUNDOS/60} minutos para el siguiente ciclo...")
        await asyncio.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    asyncio.run(ciclo_principal())
