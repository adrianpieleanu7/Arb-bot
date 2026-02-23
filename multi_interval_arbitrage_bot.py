import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass
import requests

from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from eth_account import Account

from binance.client import Client
from binance.enums import *

@dataclass
class FundingOpportunity:
    symbol: str
    hl_funding_rate: float
    bn_funding_rate: float
    bn_funding_interval: int
    bn_next_funding_time: datetime
    estimated_profit_pct: float
    hl_collected_between: float
    bn_flip_profit: float

@dataclass
class Position:
    exchange: str
    symbol: str
    side: str
    size: float
    entry_price: float
    unrealized_pnl: float = 0.0

class MultiIntervalArbitrageBot:
    """
    Funding arbitrage bot with DYNAMIC FLIPPING strategy
    FIXED: Uses main wallet address for info, API wallet for trading
    """

    def __init__(
        self,
        hl_private_key: str,
        hl_wallet_address: str,
        bn_api_key: str,
        bn_api_secret: str,
        position_size_usd: float = 10000,
        grid_levels: int = 20,
        grid_range_pct: float = 0.003,
        min_profit_threshold: float = 0.001,
        use_testnet: bool = False
    ):
        # Validate inputs
        if not hl_private_key or hl_private_key == 'your_hyperliquid_private_key_here':
            raise ValueError("❌ HL_PRIVATE_KEY not set in .env file!")

        if not hl_wallet_address or hl_wallet_address == 'your_hyperliquid_wallet_address_here':
            raise ValueError("❌ HL_WALLET_ADDRESS not set in .env file!")

        if not bn_api_key or bn_api_key == 'your_binance_api_key_here':
            raise ValueError("❌ BN_API_KEY not set in .env file!")

        if not bn_api_secret or bn_api_secret == 'your_binance_api_secret_here':
            raise ValueError("❌ BN_API_SECRET not set in .env file!")

        # Hyperliquid setup
        base_url = constants.TESTNET_API_URL if use_testnet else constants.MAINNET_API_URL

        # Create API wallet from private key (for trading)
        if hl_private_key.startswith('0x'):
            hl_private_key = hl_private_key[2:]

        self.api_wallet = Account.from_key(hl_private_key)
        self.api_address = self.api_wallet.address

        # Store main wallet address (for info requests)
        self.hl_address = hl_wallet_address

        print(f"🤖 API wallet (trading): {self.api_address}")
        print(f"👤 Main wallet (info): {self.hl_address}")

        # Initialize Info and Exchange
        self.hl_info = Info(base_url, skip_ws=True)
        self.hl_exchange = Exchange(
            wallet=self.api_wallet,
            base_url=base_url
        )

        # Binance setup
        self.bn_client = Client(bn_api_key, bn_api_secret, testnet=use_testnet)

        # Bot configuration
        self.position_size = position_size_usd
        self.grid_levels = grid_levels
        self.grid_range = grid_range_pct
        self.min_profit = min_profit_threshold

        # Active positions
        self.positions: Dict[str, Dict[str, Position]] = {}

        # Statistics
        self.total_profit = 0.0
        self.cycles_completed = 0

    async def get_binance_funding_intervals(self) -> Dict[str, int]:
        """Query Binance funding intervals"""
        try:
            url = "https://fapi.binance.com/fapi/v1/fundingInfo"
            response = requests.get(url)
            data = response.json()

            funding_intervals = {}
            for contract in data:
                symbol = contract.get('symbol')
                if symbol:
                    interval = int(contract.get('fundingIntervalHours', 8))
                    funding_intervals[symbol] = interval

            return funding_intervals

        except Exception as e:
            print(f"⚠️ Error fetching funding intervals: {e}")
            return {}

    async def get_all_hyperliquid_funding_rates(self) -> Dict[str, float]:
        """Fetch ALL Hyperliquid funding rates"""
        try:
            result = self.hl_info.meta_and_asset_ctxs()

            if not isinstance(result, list) or len(result) < 2:
                return {}

            meta = result[0]
            contexts = result[1]
            universe = meta.get('universe', [])

            funding_rates = {}

            for i, asset in enumerate(universe):
                if i < len(contexts):
                    name = asset.get('name')
                    ctx = contexts[i]

                    if name and isinstance(ctx, dict):
                        funding = ctx.get('funding')
                        if funding is not None:
                            try:
                                funding_rates[name] = float(funding)
                            except:
                                pass

            return funding_rates

        except Exception as e:
            print(f"⚠️ Error fetching Hyperliquid funding: {e}")
            return {}

    async def get_all_funding_rates(self) -> List[FundingOpportunity]:
        """Scan and calculate opportunities"""
        opportunities = []

        print(f"\n{'='*70}")
        print("🔍 Scanning for Arbitrage Opportunities...")
        print(f"{'='*70}")

        # Get Binance funding intervals
        print("📊 Step 1/5: Getting Binance funding intervals...")
        bn_intervals = await self.get_binance_funding_intervals()
        target_symbols = {
            symbol: interval 
            for symbol, interval in bn_intervals.items() 
            if interval in [4, 8]
        }
        print(f"   ✅ Found {len(target_symbols)} coins with 4hr/8hr intervals")

        # Get Hyperliquid coins
        print("📊 Step 2/5: Getting Hyperliquid coins...")
        try:
            hl_meta = self.hl_info.meta()
            hl_symbols = [asset['name'] for asset in hl_meta['universe']]
            print(f"   ✅ Found {len(hl_symbols)} coins on Hyperliquid")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return []

        # Get Binance rates
        print("📊 Step 3/5: Getting Binance funding rates...")
        try:
            url = "https://fapi.binance.com/fapi/v1/premiumIndex"
            response = requests.get(url)
            bn_rates_data = response.json()

            bn_rates = {}
            for item in bn_rates_data:
                symbol = item.get('symbol')
                if symbol:
                    funding = float(item.get('lastFundingRate', 0))
                    bn_rates[symbol] = funding

            print(f"   ✅ Got rates for {len(bn_rates)} pairs")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return []

        # Get HL rates
        print("📊 Step 4/5: Getting Hyperliquid funding rates...")
        start_time = time.time()
        hl_funding_rates = await self.get_all_hyperliquid_funding_rates()
        elapsed = time.time() - start_time
        print(f"   ✅ Got {len(hl_funding_rates)} rates in {elapsed:.1f}s")

        if len(hl_funding_rates) == 0:
            print("   ⚠️ No HL data!")
            return []

        # Calculate opportunities
        print("📊 Step 5/5: Calculating profits...")

        matched = 0
        for symbol_raw in bn_rates.keys():
            try:
                if not symbol_raw.endswith('USDT'):
                    continue

                symbol = symbol_raw[:-4]

                if symbol_raw not in target_symbols:
                    continue

                if symbol not in hl_symbols:
                    continue

                if symbol not in hl_funding_rates:
                    continue

                matched += 1

                interval = target_symbols[symbol_raw]
                bn_funding = bn_rates[symbol_raw]
                hl_funding = hl_funding_rates[symbol]

                hl_rate_abs = abs(hl_funding)
                bn_rate_abs = abs(bn_funding)

                if hl_rate_abs < 0.00001 and bn_rate_abs < 0.00001:
                    continue

                # Profit calculation
                hl_collected_between = hl_rate_abs * (interval - 1)
                bn_flip_profit = bn_rate_abs - hl_rate_abs
                total_collected = hl_collected_between + bn_flip_profit
                flip_fees = 0.0006
                estimated_profit = total_collected - flip_fees
                estimated_profit_pct = estimated_profit * 100

                if estimated_profit_pct > (self.min_profit * 100):
                    now = datetime.now(timezone.utc)
                    next_funding_dt = now + timedelta(hours=interval)

                    opportunities.append(FundingOpportunity(
                        symbol=symbol,
                        hl_funding_rate=hl_funding,
                        bn_funding_rate=bn_funding,
                        bn_funding_interval=interval,
                        bn_next_funding_time=next_funding_dt,
                        estimated_profit_pct=estimated_profit_pct,
                        hl_collected_between=hl_collected_between * 100,
                        bn_flip_profit=bn_flip_profit * 100
                    ))

            except Exception as e:
                continue

        opportunities.sort(key=lambda x: x.estimated_profit_pct, reverse=True)
        print(f"✅ Matched {matched} coins, found {len(opportunities)} profitable\n")

        return opportunities

    def get_current_price(self, symbol: str, exchange: str) -> float:
        """Get current market price"""
        try:
            if exchange == "Hyperliquid":
                all_mids = self.hl_info.all_mids()
                return float(all_mids.get(symbol, 0))
            else:  # Binance
                ticker = self.bn_client.futures_symbol_ticker(symbol=f"{symbol}USDT")
                return float(ticker['price'])
        except Exception as e:
            print(f"⚠️ Error fetching price for {symbol} on {exchange}: {e}")
            return 0.0

    async def run(self):
        """Main bot loop"""
        print(f"\n{'='*70}")
        print(f"🤖 Funding Arbitrage Bot - FLIPPING STRATEGY")
        print(f"{'='*70}")
        print(f"   Position Size: ${self.position_size:,.0f}")
        print(f"   Min Profit: {self.min_profit*100:.2f}%")
        print(f"{'='*70}")

        while True:
            try:
                opportunities = await self.get_all_funding_rates()

                if not opportunities:
                    print(f"\n⏸️  No profitable opportunities")
                    print(f"    Waiting 5 minutes...")
                    await asyncio.sleep(300)
                    continue

                print(f"\n{'='*110}")
                print(f"🔝 Top Opportunities")
                print(f"{'='*110}")
                print(f"{'#':<3} {'Symbol':<8} {'Int':<5} {'HL%':<10} {'BN%':<10} {'Total%':<10}")
                print("-"*110)

                for i, opp in enumerate(opportunities[:20], 1):
                    interval_str = f"{opp.bn_funding_interval}h"

                    if opp.estimated_profit_pct > 0.5:
                        indicator = "🔥"
                    elif opp.estimated_profit_pct > 0.2:
                        indicator = "✅"
                    else:
                        indicator = "⚠️"

                    print(f"{i:<3} {opp.symbol:<8} {interval_str:<5} "
                          f"{opp.hl_funding_rate*100:>+9.4f} "
                          f"{opp.bn_funding_rate*100:>+9.4f} "
                          f"{opp.estimated_profit_pct:>+9.3f}% {indicator}")

                print(f"\n⏸️  Scan complete. Waiting 60 seconds...")

                await asyncio.sleep(60)

            except KeyboardInterrupt:
                print(f"\n\n🛑 Bot stopped")
                break
            except Exception as e:
                print(f"\n❌ Error: {e}")
                import traceback
                traceback.print_exc()
                await asyncio.sleep(60)


if __name__ == "__main__":
    import os
    from dotenv import load_dotenv

    load_dotenv()

    bot = MultiIntervalArbitrageBot(
        hl_private_key=os.getenv('HL_PRIVATE_KEY'),
        hl_wallet_address=os.getenv('HL_WALLET_ADDRESS'),
        bn_api_key=os.getenv('BN_API_KEY'),
        bn_api_secret=os.getenv('BN_API_SECRET'),
        position_size_usd=float(os.getenv('POSITION_SIZE_USD', '100')),
        min_profit_threshold=float(os.getenv('MIN_PROFIT_THRESHOLD', '0.001')),
        use_testnet=os.getenv('USE_TESTNET', 'True').lower() == 'true'
    )

    asyncio.run(bot.run())
