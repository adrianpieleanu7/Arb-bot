#!/usr/bin/env python3
"""
Check Hyperliquid API Wallet Setup
"""

import os
from dotenv import load_dotenv
from eth_account import Account
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants

load_dotenv()

print("\n" + "="*70)
print("🔍 HYPERLIQUID API WALLET CHECKER")
print("="*70)

# Get from env
HL_PRIVATE_KEY = os.getenv('HL_PRIVATE_KEY')
HL_WALLET_ADDRESS = os.getenv('HL_WALLET_ADDRESS')
USE_TESTNET = os.getenv('USE_TESTNET', 'True').lower() == 'true'

base_url = constants.TESTNET_API_URL if USE_TESTNET else constants.MAINNET_API_URL
network = "TESTNET" if USE_TESTNET else "MAINNET"

print(f"\n🌐 Network: {network}")

# API Wallet (derived from private key)
if HL_PRIVATE_KEY:
    if HL_PRIVATE_KEY.startswith('0x'):
        HL_PRIVATE_KEY = HL_PRIVATE_KEY[2:]

    api_wallet = Account.from_key(HL_PRIVATE_KEY)
    api_address = api_wallet.address

    print(f"\n🤖 API Wallet (Agent):")
    print(f"   Address: {api_address}")
    print(f"   Purpose: Places orders on behalf of main wallet")
else:
    print("\n❌ No HL_PRIVATE_KEY found!")
    exit(1)

# Main Wallet (for info requests)
print(f"\n👤 Main Wallet:")
print(f"   Address: {HL_WALLET_ADDRESS}")
print(f"   Purpose: Has funds, positions show here")

# Check main wallet balance and positions
print(f"\n🔍 Checking main wallet ({HL_WALLET_ADDRESS})...")
try:
    info = Info(base_url, skip_ws=True)
    user_state = info.user_state(HL_WALLET_ADDRESS)

    balance = 0
    if 'marginSummary' in user_state:
        balance = float(user_state['marginSummary']['accountValue'])

    print(f"   Balance: ${balance:,.2f}")

    if balance == 0:
        print(f"   ⚠️  NO BALANCE!")
        if USE_TESTNET:
            print(f"   Get funds: https://app.hyperliquid-testnet.xyz/")
        else:
            print(f"   Deposit USDC to your mainnet wallet")

    if 'assetPositions' in user_state:
        positions = user_state['assetPositions']
        print(f"   Open positions: {len(positions)}")

        for pos in positions:
            symbol = pos['position']['coin']
            size = float(pos['position']['szi'])
            if size != 0:
                entry_px = float(pos['position']['entryPx'])
                print(f"      • {symbol}: {size} @ ${entry_px:.6f}")

        if len(positions) == 0:
            print(f"   (No open positions)")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Verify exchange setup
print(f"\n🔍 Exchange Setup:")
try:
    exchange = Exchange(wallet=api_wallet, base_url=base_url)
    print(f"   API wallet for orders: {exchange.wallet.address}")
    print(f"   ✓ Orders will be placed via API wallet")
    print(f"   ✓ On behalf of main wallet: {HL_WALLET_ADDRESS}")
except Exception as e:
    print(f"   ❌ Error: {e}")

print(f"\n✅ Configuration:")
if HL_WALLET_ADDRESS and balance > 0:
    print(f"   ✓ Main wallet has funds: ${balance:,.2f}")
    print(f"   ✓ API wallet configured for trading")
    print(f"   ✓ Ready to trade!")
else:
    print(f"   ✗ Setup incomplete")
    if balance == 0:
        print(f"   → Fund your main wallet: {HL_WALLET_ADDRESS}")

print("\n" + "="*70)
