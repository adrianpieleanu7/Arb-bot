#!/usr/bin/env python3
"""
Complete debug scanner - with REAL Hyperliquid funding rates
"""

import asyncio
import requests
import time
from binance.client import Client
from hyperliquid.info import Info
from hyperliquid.utils import constants
import os
from dotenv import load_dotenv

async def get_hyperliquid_funding_rates(hl_info, symbols):
    """
    Fetch REAL funding rates from Hyperliquid for given symbols
    Returns dict: {symbol: funding_rate_hourly}
    """
    print("📊 Fetching REAL Hyperliquid funding rates...")

    funding_rates = {}
    current_time = int(time.time() * 1000)
    one_hour_ago = current_time - (3600 * 1000)  # 1 hour ago

    # Fetch funding for each symbol
    for symbol in symbols:
        try:
            # Get last hour of funding history
            history = hl_info.funding_history(symbol, startTime=one_hour_ago)

            if history and len(history) > 0:
                # Get the most recent funding rate
                latest = history[-1]
                funding_rate = float(latest.get('fundingRate', 0))
                funding_rates[symbol] = funding_rate
            else:
                # No data available
                funding_rates[symbol] = 0.0

        except Exception as e:
            # Skip if error (coin might not exist)
            funding_rates[symbol] = 0.0
            continue

    print(f"   ✅ Fetched funding rates for {len([f for f in funding_rates.values() if f != 0])} coins\n")
    return funding_rates

async def debug_scan():
    load_dotenv()

    print("🔍 Complete Debug Scanner - WITH REAL HYPERLIQUID FUNDING\n")
    print("="*70)

    # Get Binance funding intervals
    print("📊 Step 1: Getting Binance funding intervals...")
    url = "https://fapi.binance.com/fapi/v1/fundingInfo"
    response = requests.get(url)
    data = response.json()

    intervals = {}
    for contract in data:
        symbol = contract.get('symbol')
        if symbol:
            interval = int(contract.get('fundingIntervalHours', 8))
            if interval in [4, 8]:
                intervals[symbol] = interval

    print(f"   ✅ Found {len(intervals)} coins with 4hr/8hr funding\n")

    # Get Hyperliquid symbols
    print("📊 Step 2: Getting Hyperliquid available coins...")
    try:
        hl_info = Info(constants.MAINNET_API_URL, skip_ws=True)
        hl_meta = hl_info.meta()
        hl_symbols = [asset['name'] for asset in hl_meta['universe']]
        print(f"   ✅ Found {len(hl_symbols)} coins on Hyperliquid\n")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    # Get Binance CURRENT funding rates
    print("📊 Step 3: Getting CURRENT Binance funding rates...")
    try:
        url_premium = "https://fapi.binance.com/fapi/v1/premiumIndex"
        response = requests.get(url_premium)
        bn_rates_data = response.json()

        bn_rates = {}
        for item in bn_rates_data:
            symbol = item.get('symbol')
            if symbol:
                funding = float(item.get('lastFundingRate', 0))
                bn_rates[symbol] = funding

        print(f"   ✅ Got current rates for {len(bn_rates)} pairs\n")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    # Find matched symbols first
    print("📊 Step 4: Finding matched coins...")
    matched_symbols = []
    for symbol_raw in bn_rates.keys():
        if not symbol_raw.endswith('USDT'):
            continue

        symbol = symbol_raw[:-4]

        if symbol_raw not in intervals:
            continue

        if symbol not in hl_symbols:
            continue

        matched_symbols.append(symbol)

    print(f"   ✅ Found {len(matched_symbols)} matched coins\n")

    # Get REAL Hyperliquid funding rates for matched symbols
    print("📊 Step 5: Fetching REAL Hyperliquid funding rates...")
    hl_funding_rates = await get_hyperliquid_funding_rates(hl_info, matched_symbols)

    # Calculate opportunities
    print("📊 Step 6: Calculating arbitrage opportunities...\n")
    print("="*70)

    opportunities = []
    for symbol in matched_symbols:
        symbol_raw = f"{symbol}USDT"

        interval = intervals[symbol_raw]
        bn_funding = bn_rates[symbol_raw]
        hl_funding = hl_funding_rates.get(symbol, 0.0)

        # Calculate profit
        # Hyperliquid pays every hour, so collect interval hours
        hl_collected = abs(hl_funding) * interval
        bn_collected = abs(bn_funding)
        fees = 0.0015  # Estimated trading fees

        estimated_profit = hl_collected + bn_collected - fees
        estimated_profit_pct = estimated_profit * 100

        opportunities.append({
            'symbol': symbol,
            'interval': interval,
            'bn_funding': bn_funding * 100,
            'hl_funding': hl_funding * 100,
            'hl_collected': hl_collected * 100,
            'bn_collected': bn_collected * 100,
            'fees': fees * 100,
            'profit': estimated_profit_pct
        })

    # Sort by profit
    opportunities.sort(key=lambda x: x['profit'], reverse=True)

    # Display results
    print("🔝 TOP 25 ARBITRAGE OPPORTUNITIES (with REAL Hyperliquid funding):")
    print("="*100)
    print(f"{'#':<3} {'Symbol':<8} {'Int':<4} {'BN Fund%':<12} {'HL Fund%':<12} {'HL×Int%':<10} {'Fees%':<8} {'NET%':<10}")
    print("-"*100)

    for i, opp in enumerate(opportunities[:25], 1):
        interval_emoji = "4h" if opp['interval'] == 4 else "8h"

        if opp['profit'] > 0.5:
            indicator = "🔥"
        elif opp['profit'] > 0.2:
            indicator = "✅"
        elif opp['profit'] > 0:
            indicator = "⚠️"
        else:
            indicator = "❌"

        print(f"{i:<3} {opp['symbol']:<8} {interval_emoji:<4} "
              f"{opp['bn_funding']:>+11.4f} "
              f"{opp['hl_funding']:>+11.4f} "
              f"{opp['hl_collected']:>9.4f} "
              f"{opp['fees']:>7.4f} "
              f"{opp['profit']:>+9.4f} {indicator}")

    print("\n" + "="*100)

    # Analysis
    profitable = [o for o in opportunities if o['profit'] > 0.15]
    great_opps = [o for o in opportunities if o['profit'] > 0.5]

    print(f"\n📊 ANALYSIS:")
    print(f"   • Total matched coins: {len(opportunities)}")
    print(f"   • Profitable opportunities (>0.15%): {len(profitable)}")
    print(f"   • Great opportunities (>0.5%): {len(great_opps)}")

    if len(opportunities) > 0:
        avg_bn = sum(abs(o['bn_funding']) for o in opportunities) / len(opportunities)
        avg_hl = sum(abs(o['hl_funding']) for o in opportunities) / len(opportunities)
        print(f"   • Average BN funding: {avg_bn:.4f}%")
        print(f"   • Average HL funding: {avg_hl:.4f}%")

    if len(great_opps) > 0:
        print(f"\n🔥 BEST OPPORTUNITIES RIGHT NOW:")
        for opp in great_opps[:5]:
            bn_dir = "shorts pay" if opp['bn_funding'] < 0 else "longs pay"
            hl_dir = "shorts pay" if opp['hl_funding'] < 0 else "longs pay"
            print(f"   • {opp['symbol']:6s}: {opp['profit']:+.3f}% profit")
            print(f"     - Binance: {opp['bn_funding']:+.4f}% ({bn_dir})")
            print(f"     - Hyperliquid: {opp['hl_funding']:+.4f}% ({hl_dir})")
            print(f"     - Collect over {opp['interval']} hours")

    print(f"\n💡 Strategy:")
    print(f"   • Go SHORT on exchange with negative funding (collect)")
    print(f"   • Go LONG on exchange with positive funding (or less negative)")
    print(f"   • Hedge = delta neutral, profit from funding difference")

asyncio.run(debug_scan())
