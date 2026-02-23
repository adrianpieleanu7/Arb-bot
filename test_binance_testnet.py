#!/usr/bin/env python3
"""
Test Binance Futures Testnet Connection
"""

import os
import requests
from dotenv import load_dotenv
from binance.client import Client
from binance.exceptions import BinanceAPIException

load_dotenv()

print("🔍 Testing Binance Futures Testnet Connection\n")
print("="*70)

# Get credentials
api_key = os.getenv('BN_API_KEY')
api_secret = os.getenv('BN_API_SECRET')

if not api_key or api_key == 'your_binance_api_key_here':
    print("❌ BN_API_KEY not set in .env!")
    print("\n📝 Setup Instructions:")
    print("   1. Go to: https://testnet.binancefuture.com/")
    print("   2. Create account")
    print("   3. Get API keys from Profile → API Management")
    print("   4. Update .env with testnet keys")
    exit(1)

try:
    # Create client with TESTNET base URL
    client = Client(api_key, api_secret, testnet=True)

    # Test 1: Get account info
    print("✅ Test 1: Connection & Authentication")
    account = client.futures_account()
    print(f"   Account connected: {account['canTrade']}")

    # Test 2: Get balance
    print("\n✅ Test 2: Account Balance")
    balance = float(account['totalWalletBalance'])
    print(f"   Total Balance: ${balance:,.2f} USDT")

    if balance < 10:
        print("   ⚠️  Low balance! Get testnet funds:")
        print("      https://testnet.binancefuture.com/ → 'Get Test Funds'")

    # Test 3: Get available symbols
    print("\n✅ Test 3: Market Data Access")
    exchange_info = client.futures_exchange_info()
    symbols = [s['symbol'] for s in exchange_info['symbols'] if s['status'] == 'TRADING']
    print(f"   Available symbols: {len(symbols)}")
    print(f"   Sample: {symbols[:5]}")

    # Test 4: Get current funding rates (use direct API call)
    print("\n✅ Test 4: Funding Rate Data")
    url = "https://testnet.binancefuture.com/fapi/v1/premiumIndex?symbol=BTCUSDT"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        funding_rate = float(data['lastFundingRate']) * 100
        print(f"   BTC funding rate: {funding_rate:+.4f}%")
    else:
        print(f"   ⚠️ Could not fetch funding rate")

    # Test 5: Check positions
    print("\n✅ Test 5: Position Access")
    positions = client.futures_position_information()
    active_positions = [p for p in positions if float(p['positionAmt']) != 0]
    print(f"   Current open positions: {len(active_positions)}")

    # Test 6: Check leverage
    print("\n✅ Test 6: Leverage Settings")
    try:
        # Try to set leverage for BTC (this tests we have trading permission)
        leverage_result = client.futures_change_leverage(symbol='BTCUSDT', leverage=1)
        print(f"   Leverage control: Available")
    except Exception as e:
        print(f"   Leverage control: {str(e)[:50]}")

    print("\n" + "="*70)
    print("\n🎉 Binance Testnet Connection: SUCCESS!")
    print("\n📝 Next Steps:")
    print("   • You can now test trading on testnet")
    print("   • Run: python3 test_hyperliquid_testnet.py")

except BinanceAPIException as e:
    print(f"\n❌ Binance API Error: {e}")
    print("\n💡 Common Issues:")
    print("   • Using mainnet keys instead of testnet keys")
    print("   • API key doesn't have futures permissions")
    print("   • Testnet account not created")

except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
