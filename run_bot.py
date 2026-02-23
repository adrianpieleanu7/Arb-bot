#!/usr/bin/env python3
"""
Run the arbitrage bot with detailed flipping strategy output
"""

import asyncio
import os
from dotenv import load_dotenv
from multi_interval_arbitrage_bot import MultiIntervalArbitrageBot

async def scan_opportunities():
    """Scan for opportunities without trading"""
    load_dotenv()

    HL_PRIVATE_KEY = os.getenv('HL_PRIVATE_KEY')
    HL_WALLET_ADDRESS = os.getenv('HL_WALLET_ADDRESS')
    BN_API_KEY = os.getenv('BN_API_KEY')
    BN_API_SECRET = os.getenv('BN_API_SECRET')
    MIN_PROFIT = float(os.getenv('MIN_PROFIT_THRESHOLD', '0.001'))

    print("🔍 Scanning for opportunities (no trading)...")

    try:
        bot = MultiIntervalArbitrageBot(
            hl_private_key=HL_PRIVATE_KEY,
            hl_wallet_address=HL_WALLET_ADDRESS,
            bn_api_key=BN_API_KEY,
            bn_api_secret=BN_API_SECRET,
            min_profit_threshold=MIN_PROFIT,
            use_testnet=True
        )

        # Get opportunities
        opportunities = await bot.get_all_funding_rates()

        print(f"\n📊 Found {len(opportunities)} opportunities:\n")

        if opportunities:
            # Detailed table output
            print("="*130)
            print(f"{'#':<4}{'Symbol':<10}{'Interval':<10}{'HL Rate%':<12}{'BN Rate%':<12}{'HL Collect':<14}{'Flip Gain':<14}{'Total Profit':<14}")
            print("="*130)

            for i, opp in enumerate(opportunities, 1):
                interval_str = f"{opp.bn_funding_interval}hr"

                # Indicators
                if opp.estimated_profit_pct > 0.5:
                    indicator = "🔥"
                elif opp.estimated_profit_pct > 0.2:
                    indicator = "✅"
                else:
                    indicator = "⚠️"

                print(f"{i:<4}{opp.symbol:<10}{interval_str:<10}"
                      f"{opp.hl_funding_rate*100:>+10.4f}% "
                      f"{opp.bn_funding_rate*100:>+10.4f}% "
                      f"{opp.hl_collected_between:>12.3f}% "
                      f"{opp.bn_flip_profit:>12.3f}% "
                      f"{opp.estimated_profit_pct:>+12.3f}% {indicator}")

            print("="*130)
            print(f"\n💡 Strategy Breakdown:")
            print(f"   • HL Collect = Funding collected between BN payments (hours 1 to N-1)")
            print(f"   • Flip Gain = Additional profit from flipping at BN funding time")
            print(f"   • Total Profit = HL Collect + Flip Gain - fees (0.06%)")
            print(f"\n📈 How it works:")
            print(f"   1️⃣  Between BN payments: LONG HL + SHORT BN → collect HL hourly")
            print(f"   2️⃣  At BN payment: FLIP to SHORT HL + LONG BN → collect difference")
            print(f"   3️⃣  Repeat the cycle")
            print(f"\n🎯 Legend: 🔥 Great (>0.5%) | ✅ Good (>0.2%) | ⚠️ Marginal (<0.2%)")

            # Show top 3 with examples
            if len(opportunities) > 0:
                print(f"\n" + "="*130)
                print(f"📊 TOP 3 DETAILED EXAMPLES:")
                print("="*130)

                for i, opp in enumerate(opportunities[:3], 1):
                    print(f"\n{i}. {opp.symbol} ({opp.bn_funding_interval}hr Binance interval):")
                    print(f"   Current Rates:")
                    print(f"      • Hyperliquid: {opp.hl_funding_rate*100:+.4f}% per hour")
                    print(f"      • Binance: {opp.bn_funding_rate*100:+.4f}% per {opp.bn_funding_interval}hr")
                    print(f"\n   Strategy Execution:")
                    print(f"      Hours 1-{opp.bn_funding_interval-1}: LONG HL + SHORT BN")
                    print(f"         → Collect {abs(opp.hl_funding_rate)*100:.4f}% × {opp.bn_funding_interval-1} hours = {opp.hl_collected_between:.3f}%")
                    print(f"      Hour {opp.bn_funding_interval}: FLIP positions (SHORT HL + LONG BN)")
                    print(f"         → Collect difference: {opp.bn_flip_profit:.3f}%")
                    print(f"\n   💰 Net Profit: {opp.estimated_profit_pct:+.3f}% per {opp.bn_funding_interval}-hour cycle")

                    # Annual projection
                    cycles_per_day = 24 / opp.bn_funding_interval
                    daily_profit = opp.estimated_profit_pct * cycles_per_day
                    annual_profit = daily_profit * 365
                    print(f"   📈 Projected: {daily_profit:.2f}% daily | {annual_profit:.1f}% annual")
        else:
            print("   No profitable opportunities found with current funding rates.")
            print(f"   Minimum threshold: {MIN_PROFIT*100:.2f}%")
            print("\n   💡 Tips:")
            print("      • Lower MIN_PROFIT_THRESHOLD in .env to see more opportunities")
            print("      • Check again when market volatility increases funding rates")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(scan_opportunities())
