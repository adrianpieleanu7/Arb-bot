#!/usr/bin/env python3
"""
Trading Bot - Price chasing strategy
"""

import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Tuple
from multi_interval_arbitrage_bot import MultiIntervalArbitrageBot, FundingOpportunity
import math
import requests

class TradingManager:
    """Advanced position manager with price chasing"""

    def __init__(self, bot: MultiIntervalArbitrageBot):
        self.bot = bot
        self.active_position = None
        self.total_pnl = 0
        self.total_fees_paid = 0
        self.cycles_completed = 0
        self.funding_collected = 0
        self.size_decimals_cache = {}
        self.price_decimals_cache = {}
        self.bn_step_size_cache = {}

        # Strategy settings
        self.num_chunks = 5

        # Price chasing settings
        self.chase_levels = [0.0003, 0.0002, 0.0001, 0]  # 0.03%, 0.02%, 0.01%, market
        self.chase_wait_seconds = 15  # Wait 15s at each level

        # Timing
        self.flip_before_funding_minutes = 30
        self.min_time_to_enter_minutes = 10

    def log(self, message, level="INFO"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [{level}] {message}")

    def get_next_binance_funding_time(self, symbol: str) -> Optional[Tuple[datetime, int]]:
        """Get ACTUAL next funding time from Binance"""
        try:
            url = "https://fapi.binance.com/fapi/v1/fundingInfo"
            response = requests.get(url, timeout=10)
            funding_info = response.json()

            interval_hours = 8
            for item in funding_info:
                if item.get('symbol') == f"{symbol}USDT":
                    interval_hours = int(item.get('fundingIntervalHours', 8))
                    break

            url2 = "https://fapi.binance.com/fapi/v1/premiumIndex"
            params = {"symbol": f"{symbol}USDT"}
            response2 = requests.get(url2, params=params, timeout=10)
            data = response2.json()

            if isinstance(data, dict):
                next_funding_time_ms = data.get('nextFundingTime')
                if next_funding_time_ms:
                    next_funding_dt = datetime.fromtimestamp(next_funding_time_ms / 1000, tz=timezone.utc)

                    now = datetime.now(timezone.utc)

                    while next_funding_dt <= now:
                        next_funding_dt = next_funding_dt + timedelta(hours=interval_hours)

                    return next_funding_dt, interval_hours

            return None, None

        except Exception as e:
            self.log(f"⚠️  Error getting Binance funding time: {e}", "WARNING")
            return None, None

    async def get_size_decimals(self, symbol: str) -> int:
        if symbol in self.size_decimals_cache:
            return self.size_decimals_cache[symbol]

        try:
            meta = self.bot.hl_info.meta()
            for asset in meta['universe']:
                if asset['name'] == symbol:
                    decimals = asset.get('szDecimals', 2)
                    self.size_decimals_cache[symbol] = decimals
                    return decimals
            return 2
        except:
            return 2

    async def get_price_decimals(self, symbol: str, current_price: float) -> int:
        if symbol in self.price_decimals_cache:
            return self.price_decimals_cache[symbol]

        try:
            if current_price >= 100:
                decimals = 2
            elif current_price >= 10:
                decimals = 3
            elif current_price >= 1:
                decimals = 4
            else:
                decimals = 5

            self.price_decimals_cache[symbol] = decimals
            return decimals
        except:
            return 4

    def get_bn_step_size(self, symbol: str) -> float:
        symbol_usdt = f"{symbol}USDT"

        if symbol_usdt in self.bn_step_size_cache:
            return self.bn_step_size_cache[symbol_usdt]

        try:
            exchange_info = self.bot.bn_client.futures_exchange_info()

            for symbol_info in exchange_info['symbols']:
                if symbol_info['symbol'] == symbol_usdt:
                    for filter in symbol_info['filters']:
                        if filter['filterType'] == 'LOT_SIZE':
                            step_size = float(filter['stepSize'])
                            self.bn_step_size_cache[symbol_usdt] = step_size
                            return step_size
            return 1.0
        except:
            return 1.0

    def round_to_step_size(self, quantity: float, step_size: float) -> float:
        if step_size == 0:
            return quantity

        precision = abs(int(math.log10(step_size)))
        rounded = round(quantity / step_size) * step_size
        return round(rounded, precision)

    async def get_hl_position_size(self, symbol: str) -> float:
        """Get current HL position size"""
        try:
            user_state = self.bot.hl_info.user_state(self.bot.hl_address)

            if 'assetPositions' in user_state:
                for pos in user_state['assetPositions']:
                    if pos['position']['coin'] == symbol:
                        return float(pos['position']['szi'])
            return 0
        except:
            return 0

    async def get_bn_position_size(self, symbol: str) -> float:
        """Get current BN position size"""
        try:
            positions = self.bot.bn_client.futures_position_information(symbol=f"{symbol}USDT")

            for pos in positions:
                if pos['symbol'] == f"{symbol}USDT":
                    return float(pos['positionAmt'])
            return 0
        except:
            return 0

    async def cancel_hl_orders(self, symbol: str):
        """Cancel all HL orders for symbol"""
        try:
            # Cancel using HL SDK method
            # Note: Need to cancel individual orders as there's no cancel_all
            open_orders = self.bot.hl_info.open_orders(self.bot.hl_address)
            if open_orders:
                for order in open_orders:
                    if order.get('coin') == symbol:
                        try:
                            self.bot.hl_exchange.cancel(symbol, order.get('oid'))
                        except:
                            pass
        except:
            pass

    async def cancel_bn_orders(self, symbol: str):
        """Cancel all BN orders for symbol"""
        try:
            self.bot.bn_client.futures_cancel_all_open_orders(symbol=f"{symbol}USDT")
        except:
            pass

    async def place_hl_order_with_chase(self, symbol: str, size: float, is_buy: bool, mid_price: float) -> Tuple[bool, float]:
        """
        Place HL order with price chasing:
        - Start passive (0.03% from mid)
        - Chase price every 15s if not filled
        - End with market order if needed
        """
        try:
            sz_decimals = await self.get_size_decimals(symbol)
            price_decimals = await self.get_price_decimals(symbol, mid_price)
            size = round(size, sz_decimals)

            position_before = await self.get_hl_position_size(symbol)

            for level_idx, spread in enumerate(self.chase_levels):
                # Calculate price for this level
                if spread == 0:
                    # Market order
                    self.log(f"  🚨 HL MARKET {('BUY' if is_buy else 'SELL')}: {size}", "WARNING")

                    result = self.bot.hl_exchange.market_open(symbol, is_buy, size, None)

                    if result.get('status') == 'ok':
                        await asyncio.sleep(2)
                        position_now = await self.get_hl_position_size(symbol)
                        filled = abs(position_now - position_before)
                        if filled >= size * 0.95:
                            self.log(f"  ✓ HL filled: {filled}", "SUCCESS")
                            return True, filled
                else:
                    # Limit order
                    if is_buy:
                        limit_price = mid_price * (1 - spread)
                    else:
                        limit_price = mid_price * (1 + spread)

                    limit_price = round(limit_price, price_decimals)

                    spread_pct = spread * 100
                    self.log(f"  📝 HL {('buy' if is_buy else 'sell')} {size} @ ${limit_price} ({spread_pct:.2f}% from mid)", "INFO")

                    # Cancel any existing orders first
                    await self.cancel_hl_orders(symbol)
                    await asyncio.sleep(0.5)

                    result = self.bot.hl_exchange.order(
                        name=symbol,
                        is_buy=is_buy,
                        sz=size,
                        limit_px=limit_price,
                        order_type={'limit': {'tif': 'Gtc'}},
                        reduce_only=False
                    )

                    if result.get('status') != 'ok':
                        continue

                    # Wait and check for fill
                    for wait_sec in range(self.chase_wait_seconds):
                        await asyncio.sleep(1)

                        position_now = await self.get_hl_position_size(symbol)
                        filled = abs(position_now - position_before)

                        if filled >= size * 0.95:
                            self.log(f"  ✓ HL filled: {filled}", "SUCCESS")
                            return True, filled
                        elif filled > 0 and wait_sec == self.chase_wait_seconds - 1:
                            self.log(f"  ⏳ HL partial: {filled}, chasing...", "INFO")

                    # Not filled, will try next level
                    if level_idx < len(self.chase_levels) - 1:
                        self.log(f"  🏃 Not filled, chasing price closer...", "INFO")

            # Check final position
            position_now = await self.get_hl_position_size(symbol)
            filled = abs(position_now - position_before)

            if filled > 0:
                self.log(f"  ⚠️  HL partial fill: {filled}", "WARNING")
                return True, filled

            return False, 0

        except Exception as e:
            self.log(f"  ✗ HL order error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False, 0

    async def place_bn_order_with_chase(self, symbol: str, size: float, is_buy: bool, mid_price: float) -> Tuple[bool, float]:
        """
        Place BN order with price chasing
        """
        try:
            from binance.enums import SIDE_BUY, SIDE_SELL, ORDER_TYPE_LIMIT, ORDER_TYPE_MARKET, TIME_IN_FORCE_GTC

            side = SIDE_BUY if is_buy else SIDE_SELL
            bn_step_size = self.get_bn_step_size(symbol)
            size = self.round_to_step_size(size, bn_step_size)

            for level_idx, spread in enumerate(self.chase_levels):
                # Calculate price for this level
                if spread == 0:
                    # Market order
                    self.log(f"  🚨 BN MARKET {side}: {size}", "WARNING")

                    # Cancel existing orders
                    await self.cancel_bn_orders(symbol)
                    await asyncio.sleep(0.5)

                    result = self.bot.bn_client.futures_create_order(
                        symbol=f"{symbol}USDT",
                        side=side,
                        type=ORDER_TYPE_MARKET,
                        quantity=size
                    )

                    if result.get('orderId'):
                        await asyncio.sleep(2)
                        filled = float(result.get('executedQty', size))
                        self.log(f"  ✓ BN filled: {filled}", "SUCCESS")
                        return True, filled
                else:
                    # Limit order
                    if is_buy:
                        limit_price = mid_price * (1 - spread)
                    else:
                        limit_price = mid_price * (1 + spread)

                    limit_price = round(limit_price, 5)

                    spread_pct = spread * 100
                    self.log(f"  📝 BN {side} {size} @ ${limit_price} ({spread_pct:.2f}% from mid)", "INFO")

                    # Cancel existing orders
                    await self.cancel_bn_orders(symbol)
                    await asyncio.sleep(0.5)

                    result = self.bot.bn_client.futures_create_order(
                        symbol=f"{symbol}USDT",
                        side=side,
                        type=ORDER_TYPE_LIMIT,
                        timeInForce=TIME_IN_FORCE_GTC,
                        quantity=size,
                        price=str(limit_price)
                    )

                    order_id = result.get('orderId')
                    if not order_id:
                        continue

                    # Wait and check for fill
                    for wait_sec in range(self.chase_wait_seconds):
                        await asyncio.sleep(1)

                        try:
                            order_status = self.bot.bn_client.futures_get_order(
                                symbol=f"{symbol}USDT",
                                orderId=order_id
                            )

                            filled_qty = float(order_status['executedQty'])

                            if order_status['status'] == 'FILLED':
                                self.log(f"  ✓ BN filled: {filled_qty}", "SUCCESS")
                                return True, filled_qty
                            elif filled_qty >= size * 0.95:
                                # Cancel remainder
                                try:
                                    self.bot.bn_client.futures_cancel_order(
                                        symbol=f"{symbol}USDT",
                                        orderId=order_id
                                    )
                                except:
                                    pass
                                self.log(f"  ✓ BN filled: {filled_qty}", "SUCCESS")
                                return True, filled_qty
                            elif filled_qty > 0 and wait_sec == self.chase_wait_seconds - 1:
                                self.log(f"  ⏳ BN partial: {filled_qty}, chasing...", "INFO")
                        except:
                            pass

                    # Not filled, will try next level
                    if level_idx < len(self.chase_levels) - 1:
                        self.log(f"  🏃 Not filled, chasing price closer...", "INFO")

            return False, 0

        except Exception as e:
            self.log(f"  ✗ BN order error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False, 0

    async def open_positions_incremental(self, symbol: str, total_hl_size: float, total_bn_size: float, 
                                        hl_is_long: bool, bn_is_long: bool) -> bool:
        """Open positions incrementally with price chasing"""

        chunk_size_hl = total_hl_size / self.num_chunks
        chunk_size_bn = total_bn_size / self.num_chunks

        total_hl_filled = 0
        total_bn_filled = 0

        self.log(f"📊 Incremental fill strategy: {self.num_chunks} chunks", "INFO")
        self.log(f"   HL chunks: {chunk_size_hl:.1f} each", "INFO")
        self.log(f"   BN chunks: {chunk_size_bn:.1f} each", "INFO")
        self.log(f"   Price chasing: 0.03% → 0.02% → 0.01% → market", "INFO")

        for chunk in range(self.num_chunks):
            self.log(f"\n🔄 Chunk {chunk+1}/{self.num_chunks}", "INFO")

            # Get current prices
            hl_price = self.bot.get_current_price(symbol, "Hyperliquid")
            bn_price = self.bot.get_current_price(symbol, "Binance")

            if hl_price == 0 or bn_price == 0:
                self.log(f"⚠️  Failed to get prices", "WARNING")
                break

            # Place HL order with price chasing
            hl_success, hl_filled = await self.place_hl_order_with_chase(
                symbol, chunk_size_hl, hl_is_long, hl_price
            )

            if not hl_success:
                self.log(f"⚠️  HL chunk {chunk+1} failed, stopping", "WARNING")
                break

            total_hl_filled += hl_filled

            # Place matching BN order with price chasing
            bn_success, bn_filled = await self.place_bn_order_with_chase(
                symbol, hl_filled, bn_is_long, bn_price
            )

            if not bn_success:
                self.log(f"⚠️  BN chunk {chunk+1} failed, stopping", "WARNING")
                break

            total_bn_filled += bn_filled

        # Check if we got enough filled
        hl_fill_pct = (total_hl_filled / total_hl_size) * 100
        bn_fill_pct = (total_bn_filled / total_bn_size) * 100

        self.log(f"\n📊 Final fills:", "INFO")
        self.log(f"   HL: {total_hl_filled:.1f}/{total_hl_size:.1f} ({hl_fill_pct:.1f}%)", "INFO")
        self.log(f"   BN: {total_bn_filled:.1f}/{total_bn_size:.1f} ({bn_fill_pct:.1f}%)", "INFO")

        if hl_fill_pct >= 80 and bn_fill_pct >= 80:
            self.log(f"✅ Sufficient fill!", "SUCCESS")
            return True
        else:
            self.log(f"❌ Insufficient fill", "ERROR")
            return False

    async def open_positions(self, opportunity: FundingOpportunity) -> bool:
        try:
            self.log(f"Opening positions for {opportunity.symbol}", "TRADE")
            self.log(f"="*70, "INFO")

            symbol = opportunity.symbol

            # Determine direction
            hl_funding_rate = opportunity.hl_funding_rate
            bn_funding_rate = opportunity.bn_funding_rate

            self.log(f"📊 Funding rates:", "INFO")
            self.log(f"   HL: {hl_funding_rate:+.4f}%", "INFO")
            self.log(f"   BN: {bn_funding_rate:+.4f}%", "INFO")

            if hl_funding_rate > bn_funding_rate:
                hl_is_long = False
                bn_is_long = True
                self.log(f"💡 Strategy: SHORT HL, LONG BN", "INFO")
            else:
                hl_is_long = True
                bn_is_long = False
                self.log(f"💡 Strategy: LONG HL, SHORT BN", "INFO")

            # Get timing
            next_funding_time, interval_hours = self.get_next_binance_funding_time(symbol)

            if not next_funding_time:
                self.log(f"⚠️  Could not get funding time, skipping", "WARNING")
                return False

            now = datetime.now(timezone.utc)
            time_to_funding_minutes = (next_funding_time - now).total_seconds() / 60

            self.log(f"📅 Next funding: {next_funding_time.strftime('%H:%M UTC')}", "INFO")
            self.log(f"⏰ Time until funding: {time_to_funding_minutes:.0f} minutes", "INFO")

            if time_to_funding_minutes < self.min_time_to_enter_minutes:
                self.log(f"⚠️  Too close to funding (<{self.min_time_to_enter_minutes}min), skipping", "WARNING")
                return False

            # Calculate flip time
            if time_to_funding_minutes < 60:
                funding_after_this = next_funding_time + timedelta(hours=interval_hours)
                flip_time = funding_after_this - timedelta(minutes=self.flip_before_funding_minutes)
                self.log(f"💰 Will collect funding at {next_funding_time.strftime('%H:%M UTC')}", "INFO")
            else:
                flip_time = next_funding_time - timedelta(minutes=self.flip_before_funding_minutes)

            self.log(f"🔄 Will flip at: {flip_time.strftime('%H:%M UTC')}", "INFO")

            hl_price = self.bot.get_current_price(symbol, "Hyperliquid")
            bn_price = self.bot.get_current_price(symbol, "Binance")

            if hl_price == 0 or bn_price == 0:
                self.log(f"Failed to get prices", "ERROR")
                return False

            position_value = self.bot.position_size
            total_hl_size = position_value / hl_price
            total_bn_size = position_value / bn_price

            sz_decimals = await self.get_size_decimals(symbol)
            total_hl_size = round(total_hl_size, sz_decimals)

            bn_step_size = self.get_bn_step_size(symbol)
            total_bn_size = self.round_to_step_size(total_bn_size, bn_step_size)

            self.log(f"Target: ${position_value:,.0f}", "INFO")
            self.log(f"HL: {'LONG' if hl_is_long else 'SHORT'} {total_hl_size}", "INFO")
            self.log(f"BN: {'LONG' if bn_is_long else 'SHORT'} {total_bn_size}", "INFO")

            # Open positions incrementally
            success = await self.open_positions_incremental(
                symbol, total_hl_size, total_bn_size,
                hl_is_long, bn_is_long
            )

            if not success:
                self.log("Failed to open positions", "ERROR")
                return False

            # Get actual filled sizes
            actual_hl_size = abs(await self.get_hl_position_size(symbol))
            actual_bn_size = abs(await self.get_bn_position_size(symbol))

            # Store position
            self.active_position = {
                'symbol': symbol,
                'opportunity': opportunity,
                'entry_time': datetime.now(timezone.utc),
                'hl_size': actual_hl_size,
                'bn_size': actual_bn_size,
                'hl_is_long': hl_is_long,
                'bn_is_long': bn_is_long,
                'next_funding_time': next_funding_time,
                'flip_time': flip_time,
                'position_value': position_value,
                'interval_hours': interval_hours
            }

            self.log("✅ Positions opened successfully!", "SUCCESS")
            return True

        except Exception as e:
            self.log(f"Error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False

    async def close_all_positions(self):
        """Close all positions using market orders"""
        if self.active_position:
            symbol = self.active_position['symbol']
            self.log(f"Closing all {symbol} positions...", "WARNING")

            # Close HL
            hl_pos = await self.get_hl_position_size(symbol)
            if hl_pos != 0:
                is_buy = hl_pos < 0
                size = abs(hl_pos)
                sz_decimals = await self.get_size_decimals(symbol)
                size = round(size, sz_decimals)
                self.bot.hl_exchange.market_open(symbol, is_buy, size, None)

            # Close BN
            bn_pos = await self.get_bn_position_size(symbol)
            if bn_pos != 0:
                from binance.enums import SIDE_BUY, SIDE_SELL, ORDER_TYPE_MARKET
                is_buy = bn_pos < 0
                side = SIDE_BUY if is_buy else SIDE_SELL
                size = abs(bn_pos)
                bn_step_size = self.get_bn_step_size(symbol)
                size = self.round_to_step_size(size, bn_step_size)
                self.bot.bn_client.futures_create_order(
                    symbol=f"{symbol}USDT",
                    side=side,
                    type=ORDER_TYPE_MARKET,
                    quantity=size
                )

            self.active_position = None

    async def monitor_and_manage(self):
        """Monitor position"""
        while self.active_position:
            try:
                pos = self.active_position
                now = datetime.now(timezone.utc)

                if now >= pos['flip_time']:
                    self.log("🔄 Time to flip positions!", "INFO")
                    await self.close_all_positions()
                    return

                time_to_flip = (pos['flip_time'] - now).total_seconds() / 60
                time_to_funding = (pos['next_funding_time'] - now).total_seconds() / 60

                self.log(
                    f"📊 Active | Flip in: {time_to_flip:.0f}min | Funding in: {time_to_funding:.0f}min",
                    "INFO"
                )

                await asyncio.sleep(300)

            except Exception as e:
                self.log(f"Monitor error: {e}", "ERROR")
                await asyncio.sleep(60)

async def run_trading_bot():
    """Main bot"""
    import os
    from dotenv import load_dotenv

    load_dotenv()

    print("\n" + "="*70)
    print("🤖 FUNDING ARBITRAGE BOT v4.1 - PRICE CHASING")
    print("="*70)
    use_testnet = os.getenv('USE_TESTNET', 'True').lower() == 'true'
    print(f"   Mode: {'TESTNET' if use_testnet else 'MAINNET'}")
    print(f"   Strategy:")
    print(f"     • Incremental fills (5 chunks)")
    print(f"     • Price chasing: 0.03% → 0.02% → 0.01% → market")
    print(f"     • 15 seconds at each price level")
    print(f"     • Ensures fills on both exchanges")
    print("="*70 + "\n")

    bot = MultiIntervalArbitrageBot(
        hl_private_key=os.getenv('HL_PRIVATE_KEY'),
        hl_wallet_address=os.getenv('HL_WALLET_ADDRESS'),
        bn_api_key=os.getenv('BN_API_KEY'),
        bn_api_secret=os.getenv('BN_API_SECRET'),
        position_size_usd=float(os.getenv('POSITION_SIZE_USD', '100')),
        min_profit_threshold=float(os.getenv('MIN_PROFIT_THRESHOLD', '0.002')),
        use_testnet=use_testnet
    )

    manager = TradingManager(bot)

    try:
        while True:
            manager.log("📡 Scanning for opportunities...")
            opportunities = await bot.get_all_funding_rates()

            if not opportunities:
                manager.log("No opportunities, waiting 5min...")
                await asyncio.sleep(300)
                continue

            best = opportunities[0]
            manager.log(f"Best: {best.symbol} ({best.estimated_profit_pct:+.3f}%)", "INFO")

            success = await manager.open_positions(best)

            if success:
                await manager.monitor_and_manage()

                print("\n" + "="*70)
                print("📊 POSITION CLOSED")
                print("="*70)

                manager.log("Waiting 2min before next scan...")
                await asyncio.sleep(120)
            else:
                manager.log("Failed to open, waiting 5min...")
                await asyncio.sleep(300)

    except KeyboardInterrupt:
        manager.log("\n🛑 Stopping bot...", "INFO")
        await manager.close_all_positions()
    except Exception as e:
        manager.log(f"Fatal error: {e}", "ERROR")
        await manager.close_all_positions()

if __name__ == "__main__":
    asyncio.run(run_trading_bot())
