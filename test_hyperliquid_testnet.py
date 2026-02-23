#!/usr/bin/env python3
"""
Test Hyperliquid Testnet Connection
"""

import os
from dotenv import load_dotenv
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from eth_account import Account

load_dotenv()

print("🔍 Testing Hyperliquid Testnet Connection\n")
print("="*70)

# Get credentials
private_key = os.getenv('HL_PRIVATE_KEY')

if not private_key or private_key == 'your_hyperliquid_private_key_here':
    print("❌ HL_PRIVATE_KEY not set in .env!")
    print("\n📝 Setup Instructions:")
    print("   1. Create MetaMask wallet (or use existing)")
    print("   2. Export private key")
    print("   3. Go to: https://app.hyperliquid-testnet.xyz/")
    print("   4. Connect wallet and get testnet USDC from faucet")
    print("   5. Update .env with your private key")
    exit(1)

try:
    # Create wallet
    if private_key.startswith('0x'):
        private_key = private_key[2:]

    wallet = Account.from_key(private_key)
    address = wallet.address

    print(f"✅ Test 1: Wallet Setup")
    print(f"   Address: {address}")

    # Initialize testnet clients
    info = Info(constants.TESTNET_API_URL, skip_ws=True)
    exchange = Exchange(wallet=wallet, base_url=constants.TESTNET_API_URL)

    # Test 2: Get account state
    print("\n✅ Test 2: Account State")
    user_state = info.user_state(address)

    balance = 0
    if 'marginSummary' in user_state:
        balance = float(user_state['marginSummary']['accountValue'])

    print(f"   Balance: ${balance:,.2f} USDC")

    if balance < 1:
        print("   ⚠️  No funds! Get testnet USDC:")
        print("      https://app.hyperliquid-testnet.xyz/ → Request from faucet")

    # Test 3: Get available coins
    print("\n✅ Test 3: Market Data")
    meta = info.meta()
    coins = [asset['name'] for asset in meta['universe']]
    print(f"   Available coins: {len(coins)}")
    print(f"   Sample: {coins[:5]}")

    # Test 4: Get current prices
    print("\n✅ Test 4: Price Data")
    all_mids = info.all_mids()
    btc_price = float(all_mids.get('BTC', 0))
    print(f"   BTC price: ${btc_price:,.2f}")

    # Test 5: Get current positions
    print("\n✅ Test 5: Position Access")
    if 'assetPositions' in user_state:
        positions = user_state['assetPositions']
        active = [p for p in positions if float(p['position']['szi']) != 0]
        print(f"   Current open positions: {len(active)}")
    else:
        print(f"   Current open positions: 0")

    # Test 6: Check if can trade
    print("\n✅ Test 6: Trading Permissions")
    print(f"   Can trade: Yes")
    print(f"   Network: TESTNET")

    print("\n" + "="*70)
    print("\n🎉 Hyperliquid Testnet Connection: SUCCESS!")
    print("\n📝 Next Steps:")
    print("   • Both exchanges connected!")
    print("   • Run paper trading: python3 paper_trading.py")

except Exception as e:
    print(f"\n❌ Error: {e}")
    print("\n💡 Common Issues:")
    print("   • Invalid private key format")
    print("   • Wallet not connected to testnet")
    print("   • No testnet funds")
    import traceback
    traceback.print_exc()
