#!/usr/bin/env python3
"""
Check actual Binance funding intervals for major coins
"""

import requests

print("🔍 Checking Binance Funding Intervals for Major Coins\n")

try:
    url = "https://fapi.binance.com/fapi/v1/fundingInfo"
    response = requests.get(url)
    data = response.json()

    major_coins = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT', 'ADAUSDT']

    print("Major Coins:")
    print("="*60)
    for coin in major_coins:
        for contract in data:
            if contract.get('symbol') == coin:
                interval = contract.get('fundingIntervalHours', 'N/A')
                print(f"  {coin:12s} → {interval} hour interval")
                break

    print("\n" + "="*60)

    # Count how many have each interval
    intervals = {}
    for contract in data:
        interval = contract.get('fundingIntervalHours', 0)
        intervals[interval] = intervals.get(interval, 0) + 1

    print("\nInterval Distribution:")
    print("="*60)
    for interval, count in sorted(intervals.items()):
        print(f"  {interval}hr interval: {count} coins")

    print("\n💡 We should ONLY target 4hr and 8hr coins")
    print("   (1hr coins have same schedule as Hyperliquid = no advantage)")

except Exception as e:
    print(f"❌ Error: {e}")
