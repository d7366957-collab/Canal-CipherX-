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
INTERVALO_SEGUNDOS = 26 
MIN_USDT = 5.0
MAX_USDT = 30.0
BLOQUES_A_REVISAR = 20 

# 🖼️ URL DE LA IMAGEN (Tu imagen de GitHub en formato Raw)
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

# 👤 NOMBRES ESTILO USUARIO (Sin @)
NOMBRES_TELEGRAM = [
    "CryptoKing99", "El_Inversor", "BSC_Whale", "Satoshi_Jr", "MoonBoy_22",
    "AirdropHunter", "TraderPro_X", "BinanceUser01", "Crypto_Lover", "ElReyBTC",
    "AlphaTrader", "DeFi_Master", "TokenWhale", "Smart_Money", "PumpItUp",
    "BlockchainGuru", "Web3_Explorer", "DiamondHands", "HODLer_2026", "CryptoNinja",
    "USDT_King", "Bep20_User", "FastTrader", "SecureWallet", "MetaMask_Pro",
    "ArbitrumFan", "Solana_Boy", "EthMaxi", "P2P_Master", "ChadCrypto",
    "SniperBot", "YieldFarmer", "StakingKing", "NFT_Collector", "GasFeeHater",
    "Ledger_User", "TrezorSafe", "BinancePay", "TrustWallet01", "CryptoDegen",
    "AltcoinSeeker", "BitcoinBeliever", "Shiba_Army", "Doge_Fan", "PepeInvestor",
    "FlokiHolder", "XRP_Army", "CardanoFan", "Polkadot_User", "AlejandroP"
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
                nombre = random.choice(NOMBRES_TELEGRAM)
                monto_texto = f"{monto:.2f}" 

                # 🇬🇧 MENSAJE CON DIVISIONES Y ESPACIOS
                mensaje = (
                    "🚀 <b>CipherX — Payment Sent</b> 💰\n"
                    "<code>────────────────────</code>\n\n"
                    f"👤 <b>User:</b> {nombre}\n"
                    "<code>────────────────────</code>\n\n"
                    f"💸 <b>Amount:</b> {monto_texto} USDT/BEP20\n"
                    "<code>────────────────────</code>\n\n"
                    f"📅 <b>Date:</b> {fecha_str}\n"
                    "<code>────────────────────</code>\n\n"
                    "⚡️ <b>Status:</b> Approved ✅\n"
                    "<code>────────────────────</code>\n\n"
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

    print("🤖 CipherX Bot started. Publishing interval: every 26 minutes.")

    while True:
        try:
            tx_hash, mensaje = buscar_operacion_nueva(w3, publicados)
            if tx_hash and mensaje:
                
                teclado = InlineKeyboardMarkup([
                    [InlineKeyboardButton(text="🚀 Open CipherX", url=URL_BOTON)]
                ])

                await bot.send_photo(
                    chat_id=CHANNEL_ID,
                    photo=URL_IMAGEN,
                    caption=mensaje, 
                    reply_markup=teclado,
                    parse_mode="HTML" 
                )
                publicados.add(tx_hash)
                guardar_publicados(publicados)
                print(f"[OK] Published TX {tx_hash} with image and button.")
            else:
                print("[INFO] No new TX found in the 5 to 30 USDT range.")
        except Exception as e:
            print(f"[ERROR] Main loop failure: {e}")

        print("💤 Waiting 26 minutes for the next cycle...")
        await asyncio.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    asyncio.run(ciclo_principal())
