#!/usr/bin/env python3
"""
Paper Trading Simulator - Test flipping strategy without real trades
"""

import asyncio
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from multi_interval_arbitrage_bot import MultiIntervalArbitrageBot

class PaperTradingBot:
    """Simulates trading without executing real orders"""

    def __init__(self, bot, position_size=1000):
        self.bot = bot
        self.position_size = position_size
        self.active_position = None
        self.total_pnl = 0
        self.trades_executed = 0
        self.funding_collected = 0

    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {message}")

    async def simulate_entry(self, opportunity):
        """Simulate opening positions"""
        self.log(f"\n{'='*70}")
        self.log(f"📊 PAPER TRADE: Opening position on {opportunity.symbol}")
        self.log(f"{'='*70}")

        # Get current prices
        hl_price = self.bot.get_current_price(opportunity.symbol, "Hyperliquid")
        bn_price = self.bot.get_current_price(opportunity.symbol, "Binance")

        # Calculate position sizes
        hl_size = self.position_size / hl_price
        bn_size = self.position_size / bn_price

        self.log(f"   Symbol: {opportunity.symbol}")
        self.log(f"   Interval: {opportunity.bn_funding_interval}hr")
        self.log(f"   Expected Profit: {opportunity.estimated_profit_pct:+.3f}%")
        self.log(f"\n   INITIAL POSITIONS (hours 1-{opportunity.bn_funding_interval-1}):")
        self.log(f"      Hyperliquid: LONG {hl_size:.4f} @ ${hl_price:.2f}")
        self.log(f"      Binance: SHORT {bn_size:.4f} @ ${bn_price:.2f}")

        # Store position
        self.active_position = {
            'symbol': opportunity.symbol,
            'opportunity': opportunity,
            'entry_time': datetime.now(timezone.utc),
            'hl_price': hl_price,
            'bn_price': bn_price,
            'hl_size': hl_size,
            'bn_size': bn_size,
            'phase': 'collecting_hl',  # Phase 1: collecting HL funding
            'funding_collected': 0,
            'hours_elapsed': 0
        }

        self.trades_executed += 2  # Entry on both exchanges

    async def simulate_funding_collection(self):
        """Simulate hourly funding collection"""
        if not self.active_position:
            return

        pos = self.active_position
        opp = pos['opportunity']

        pos['hours_elapsed'] += 1

        # Collect HL funding (hourly)
        hl_funding = abs(opp.hl_funding_rate) * self.position_size
        pos['funding_collected'] += hl_funding
        self.funding_collected += hl_funding

        self.log(f"\n💰 Hour {pos['hours_elapsed']}: Collected ${hl_funding:.2f} from HL")
        self.log(f"   Total collected so far: ${pos['funding_collected']:.2f}")

        # Check if it's time to flip
        if pos['hours_elapsed'] >= (opp.bn_funding_interval - 1):
            await self.simulate_flip()

    async def simulate_flip(self):
        """Simulate position flip at BN funding time"""
        if not self.active_position:
            return

        pos = self.active_position
        opp = pos['opportunity']

        self.log(f"\n{'='*70}")
        self.log(f"🔄 FLIPPING POSITIONS at Hour {opp.bn_funding_interval}")
        self.log(f"{'='*70}")

        # Close initial positions
        self.log(f"   1. Closing LONG HL position")
        self.log(f"   2. Closing SHORT BN position")

        # Open reverse positions
        self.log(f"\n   3. Opening SHORT HL position")
        self.log(f"   4. Opening LONG BN position")

        # Collect BN funding difference
        bn_funding_collected = abs(opp.bn_funding_rate) * self.position_size
        hl_funding_paid = abs(opp.hl_funding_rate) * self.position_size
        flip_profit = bn_funding_collected - hl_funding_paid

        pos['funding_collected'] += flip_profit
        self.funding_collected += flip_profit

        self.log(f"\n   💰 Collected from BN: ${bn_funding_collected:.2f}")
        self.log(f"   💸 Paid to HL: ${hl_funding_paid:.2f}")
        self.log(f"   ✅ Flip Profit: ${flip_profit:.2f}")

        # Calculate fees
        fees = self.position_size * 0.0006  # 0.06% for flip

        # Calculate total profit
        total_collected = pos['funding_collected']
        net_profit = total_collected - fees
        profit_pct = (net_profit / self.position_size) * 100

        self.log(f"\n{'='*70}")
        self.log(f"📈 CYCLE COMPLETE")
        self.log(f"{'='*70}")
        self.log(f"   Total Funding Collected: ${total_collected:.2f}")
        self.log(f"   Flip Fees: -${fees:.2f}")
        self.log(f"   Net Profit: ${net_profit:.2f} ({profit_pct:+.3f}%)")

        self.total_pnl += net_profit
        self.trades_executed += 4  # Flip involves 4 trades

        # Reset for next cycle
        self.active_position = None

        self.log(f"\n   📊 Cumulative P&L: ${self.total_pnl:.2f}")
        self.log(f"   🔢 Total Trades: {self.trades_executed}")

async def run_paper_trading():
    """Run paper trading simulation"""
    load_dotenv()

    print("\n" + "="*70)
    print("📝 PAPER TRADING SIMULATOR - Flipping Strategy")
    print("="*70)
    print("\n   This will simulate the trading strategy without real trades")
    print("   • Scan for opportunities")
    print("   • Simulate entry/exit/flipping")
    print("   • Track theoretical P&L")
    print("\n" + "="*70 + "\n")

    # Initialize bot
    HL_PRIVATE_KEY = os.getenv('HL_PRIVATE_KEY')
    HL_WALLET_ADDRESS = os.getenv('HL_WALLET_ADDRESS')
    BN_API_KEY = os.getenv('BN_API_KEY')
    BN_API_SECRET = os.getenv('BN_API_SECRET')

    bot = MultiIntervalArbitrageBot(
        hl_private_key=HL_PRIVATE_KEY,
        hl_wallet_address=HL_WALLET_ADDRESS,
        bn_api_key=BN_API_KEY,
        bn_api_secret=BN_API_SECRET,
        position_size_usd=1000,  # Paper trade with $1000
        use_testnet=True
    )

    paper = PaperTradingBot(bot, position_size=1000)

    # Get opportunities
    paper.log("🔍 Scanning for opportunities...")
    opportunities = await bot.get_all_funding_rates()

    if not opportunities:
        paper.log("❌ No opportunities found!")
        return

    # Take the best opportunity
    best = opportunities[0]
    paper.log(f"✅ Found {len(opportunities)} opportunities")
    paper.log(f"📊 Best: {best.symbol} with {best.estimated_profit_pct:+.3f}% expected profit")

    # Simulate entry
    await paper.simulate_entry(best)

    # Simulate funding collection cycle
    paper.log(f"\n⏰ Simulating {best.bn_funding_interval}-hour cycle...")

    for hour in range(best.bn_funding_interval):
        await asyncio.sleep(1)  # Wait 1 second instead of 1 hour for demo
        await paper.simulate_funding_collection()

    # Summary
    print("\n" + "="*70)
    print("📊 PAPER TRADING SUMMARY")
    print("="*70)
    print(f"   Total P&L: ${paper.total_pnl:.2f}")
    print(f"   Total Trades: {paper.trades_executed}")
    print(f"   Funding Collected: ${paper.funding_collected:.2f}")
    print(f"   Success Rate: 100% (paper trading)")
    print("="*70)
    print("\n✅ Paper trading complete!")
    print("\n📝 Next Steps:")
    print("   • If results look good, test on testnet")
    print("   • Run: bash quick_start.sh test")

if __name__ == "__main__":
    asyncio.run(run_paper_trading())
