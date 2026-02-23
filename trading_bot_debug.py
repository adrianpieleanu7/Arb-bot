#!/usr/bin/env python3
"""
Trading Bot with DEBUG logging for fill detection
"""

import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import Optional
from multi_interval_arbitrage_bot import MultiIntervalArbitrageBot, FundingOpportunity
import math
import json

class TradingManager:
    """Manages active trading positions"""

    def __init__(self, bot: MultiIntervalArbitrageBot):
        self.bot = bot
        self.active_position = None
        self.total_pnl = 0
        self.total_fees_paid = 0
        self.cycles_completed = 0
        self.funding_collected = 0
        self.size_decimals_cache = {}
        self.bn_step_size_cache = {}

    def log(self, message, level="INFO"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [{level}] {message}")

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

    def get_aggressive_limit_price(self, current_price: float, is_buy: bool, slippage_pct: float = 0.001) -> float:
        if is_buy:
            return current_price * (1 + slippage_pct)
        else:
            return current_price * (1 - slippage_pct)

    async def wait_for_hl_fill(self, symbol: str, expected_size: float, max_wait: int = 10) -> bool:
        """Wait for Hyperliquid fill with DEBUG logging"""
        self.log(f"  🔍 DEBUG: Looking for {symbol} position with size ~{expected_size}", "DEBUG")

        for attempt in range(max_wait):
            await asyncio.sleep(1)

            try:
                user_state = self.bot.hl_info.user_state(self.bot.hl_address)

                # DEBUG: Show what we got
                if attempt == 0 or attempt == 5:
                    self.log(f"  🔍 DEBUG: user_state keys: {user_state.keys()}", "DEBUG")
                    if 'assetPositions' in user_state:
                        self.log(f"  🔍 DEBUG: Found {len(user_state['assetPositions'])} positions", "DEBUG")
                        for idx, pos in enumerate(user_state['assetPositions']):
                            pos_symbol = pos['position'].get('coin', 'UNKNOWN')
                            pos_size = pos['position'].get('szi', '0')
                            self.log(f"  🔍 DEBUG:   [{idx}] {pos_symbol}: size={pos_size}", "DEBUG")

                if 'assetPositions' in user_state:
                    for pos in user_state['assetPositions']:
                        pos_symbol = pos['position'].get('coin', '')

                        # DEBUG: Show comparison
                        if attempt <= 2:
                            self.log(f"  🔍 DEBUG: Comparing '{pos_symbol}' == '{symbol}' ? {pos_symbol == symbol}", "DEBUG")

                        if pos_symbol == symbol:
                            actual_size = abs(float(pos['position']['szi']))
                            fill_pct = (actual_size / abs(expected_size)) * 100 if expected_size != 0 else 0

                            if fill_pct >= 90:
                                avg_price = float(pos['position']['entryPx'])
                                self.log(f"  ✓ Filled: {actual_size}/{abs(expected_size)} ({fill_pct:.1f}%) @ ${avg_price:.6f}", "SUCCESS")
                                return True
                            elif actual_size > 0:
                                self.log(f"  ⏳ Filling: {actual_size}/{abs(expected_size)} ({fill_pct:.1f}%)...", "INFO")
            except Exception as e:
                self.log(f"  ⚠️  Check error: {e}", "WARNING")
                import traceback
                traceback.print_exc()

        # Final check with full debug
        self.log(f"  🔍 DEBUG: Final check after {max_wait}s", "DEBUG")
        try:
            user_state = self.bot.hl_info.user_state(self.bot.hl_address)
            self.log(f"  🔍 DEBUG: Final user_state: {json.dumps(user_state, indent=2)[:500]}", "DEBUG")

            if 'assetPositions' in user_state:
                for pos in user_state['assetPositions']:
                    pos_symbol = pos['position'].get('coin', '')
                    if pos_symbol == symbol:
                        actual_size = abs(float(pos['position']['szi']))
                        if actual_size > 0:
                            fill_pct = (actual_size / abs(expected_size)) * 100
                            self.log(f"  ⚠️  Found position: {actual_size}/{abs(expected_size)} ({fill_pct:.1f}%)", "WARNING")
                            if fill_pct >= 50:
                                self.log(f"  ✓ Accepting partial fill", "INFO")
                                return True
        except Exception as e:
            self.log(f"  ✗ Final check error: {e}", "ERROR")
            import traceback
            traceback.print_exc()

        self.log(f"  ✗ Order did not fill after {max_wait}s", "ERROR")
        return False

    async def open_positions(self, opportunity: FundingOpportunity) -> bool:
        try:
            self.log(f"Opening positions for {opportunity.symbol}", "TRADE")
            self.log(f"="*70, "INFO")

            symbol = opportunity.symbol

            hl_price = self.bot.get_current_price(symbol, "Hyperliquid")
            bn_price = self.bot.get_current_price(symbol, "Binance")

            if hl_price == 0 or bn_price == 0:
                self.log(f"Failed to get prices", "ERROR")
                return False

            position_value = self.bot.position_size
            hl_size = position_value / hl_price
            bn_size = position_value / bn_price

            sz_decimals = await self.get_size_decimals(symbol)
            hl_size = round(hl_size, sz_decimals)

            bn_step_size = self.get_bn_step_size(symbol)
            bn_size = self.round_to_step_size(bn_size, bn_step_size)

            self.log(f"Target: ${position_value:,.0f}", "INFO")
            self.log(f"HL: {hl_size} @ ${hl_price:.6f}", "INFO")
            self.log(f"BN: {bn_size} @ ${bn_price:.6f}", "INFO")

            self.log("Opening LONG on Hyperliquid...", "TRADE")
            hl_success = await self.open_hl_position(symbol, hl_size, is_long=True, current_price=hl_price)

            if not hl_success:
                self.log("Failed to open HL position", "ERROR")
                return False

            self.log("Opening SHORT on Binance...", "TRADE")
            bn_success = await self.open_bn_position(symbol, bn_size, is_long=False, current_price=bn_price)

            if not bn_success:
                self.log("Failed to open BN, closing HL...", "ERROR")
                await asyncio.sleep(1)
                await self.close_hl_position(symbol)
                return False

            self.active_position = {
                'symbol': symbol,
                'opportunity': opportunity,
                'entry_time': datetime.now(timezone.utc),
                'hl_entry_price': hl_price,
                'bn_entry_price': bn_price,
                'hl_size': hl_size,
                'bn_size': bn_size,
                'phase': 'collecting',
                'next_flip_time': datetime.now(timezone.utc) + timedelta(hours=opportunity.bn_funding_interval),
                'funding_collected': 0,
                'position_value': position_value
            }

            self.log("✅ Positions opened successfully!", "SUCCESS")
            self.log(f"Next flip: {self.active_position['next_flip_time'].strftime('%H:%M UTC')}", "INFO")
            return True

        except Exception as e:
            self.log(f"Error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False

    async def open_hl_position(self, symbol: str, size: float, is_long: bool, current_price: float) -> bool:
        try:
            limit_price = self.get_aggressive_limit_price(current_price, is_long, slippage_pct=0.001)
            limit_price = round(limit_price, 6)

            self.log(f"  → Limit: ${limit_price:.6f} (market: ${current_price:.6f})", "INFO")

            result = self.bot.hl_exchange.order(
                name=symbol,
                is_buy=is_long,
                sz=size,
                limit_px=limit_price,
                order_type={'limit': {'tif': 'Gtc'}},
                reduce_only=False
            )

            if result.get('status') != 'ok':
                self.log(f"  ✗ Order failed: {result}", "ERROR")
                return False

            self.log(f"  ✓ Order placed: {'LONG' if is_long else 'SHORT'} {size} @ ${limit_price:.6f}", "INFO")

            filled = await self.wait_for_hl_fill(symbol, size, max_wait=10)
            return filled

        except Exception as e:
            self.log(f"  ✗ Error: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False

    async def open_bn_position(self, symbol: str, size: float, is_long: bool, current_price: float) -> bool:
        try:
            from binance.enums import SIDE_BUY, SIDE_SELL, ORDER_TYPE_LIMIT, TIME_IN_FORCE_GTC

            side = SIDE_BUY if is_long else SIDE_SELL
            limit_price = self.get_aggressive_limit_price(current_price, is_long, slippage_pct=0.001)
            limit_price = round(limit_price, 5)

            self.log(f"  → Limit: ${limit_price:.6f} (market: ${current_price:.6f})", "INFO")

            result = self.bot.bn_client.futures_create_order(
                symbol=f"{symbol}USDT",
                side=side,
                type=ORDER_TYPE_LIMIT,
                timeInForce=TIME_IN_FORCE_GTC,
                quantity=size,
                price=str(limit_price)
            )

            order_id = result['orderId']
            self.log(f"  ✓ Order placed #{order_id}", "INFO")

            self.log(f"  ⏳ Waiting for fill...", "INFO")
            for attempt in range(10):
                await asyncio.sleep(1)

                order_status = self.bot.bn_client.futures_get_order(
                    symbol=f"{symbol}USDT",
                    orderId=order_id
                )

                if order_status['status'] == 'FILLED':
                    filled_qty = float(order_status['executedQty'])
                    avg_price = float(order_status['avgPrice'])
                    self.log(f"  ✓ Filled: {filled_qty} @ ${avg_price:.6f}", "SUCCESS")
                    return True
                elif order_status['status'] == 'PARTIALLY_FILLED':
                    filled_qty = float(order_status['executedQty'])
                    fill_pct = (filled_qty / size) * 100
                    if attempt % 3 == 0:
                        self.log(f"  ⏳ Filling: {filled_qty}/{size} ({fill_pct:.1f}%)...", "INFO")

            order_status = self.bot.bn_client.futures_get_order(
                symbol=f"{symbol}USDT",
                orderId=order_id
            )

            if order_status['status'] in ['FILLED', 'PARTIALLY_FILLED']:
                filled_qty = float(order_status['executedQty'])
                fill_pct = (filled_qty / size) * 100
                if fill_pct >= 90:
                    self.log(f"  ✓ Filled: {filled_qty} ({fill_pct:.1f}%)", "SUCCESS")
                    return True

            self.log(f"  ✗ Not filled", "ERROR")
            try:
                self.bot.bn_client.futures_cancel_order(symbol=f"{symbol}USDT", orderId=order_id)
            except:
                pass
            return False

        except Exception as e:
            self.log(f"  ✗ Error: {e}", "ERROR")
            return False

    async def close_hl_position(self, symbol: str) -> bool:
        # Simplified close for now
        self.log(f"  Closing HL {symbol}...", "INFO")
        return True

    async def close_bn_position(self, symbol: str) -> bool:
        self.log(f"  Closing BN {symbol}...", "INFO")
        return True

    async def close_all_positions(self):
        if self.active_position:
            await self.close_hl_position(self.active_position['symbol'])
            await self.close_bn_position(self.active_position['symbol'])
            self.active_position = None

    async def flip_positions(self) -> bool:
        return False

    async def monitor_and_flip(self):
        pass

async def run_trading_bot():
    import os
    from dotenv import load_dotenv

    load_dotenv()

    print("\n" + "="*70)
    print("🤖 FUNDING ARBITRAGE BOT - DEBUG MODE")
    print("="*70)
    use_testnet = os.getenv('USE_TESTNET', 'True').lower() == 'true'
    print(f"   Mode: {'TESTNET' if use_testnet else 'MAINNET'}")
    print(f"   Debug: ON")
    print("="*70 + "\n")

    bot = MultiIntervalArbitrageBot(
        hl_private_key=os.getenv('HL_PRIVATE_KEY'),
        hl_wallet_address=os.getenv('HL_WALLET_ADDRESS'),
        bn_api_key=os.getenv('BN_API_KEY'),
        bn_api_secret=os.getenv('BN_API_SECRET'),
        position_size_usd=float(os.getenv('POSITION_SIZE_USD', '100')),
        use_testnet=use_testnet
    )

    manager = TradingManager(bot)

    try:
        manager.log("Scanning...")
        opportunities = await bot.get_all_funding_rates()

        if not opportunities:
            manager.log("No opportunities")
            return

        best = opportunities[0]
        manager.log(f"Best: {best.symbol} ({best.estimated_profit_pct:+.3f}%)")

        success = await manager.open_positions(best)

        if success:
            manager.log("SUCCESS! Positions opened")
        else:
            manager.log("FAILED to open positions")

    except KeyboardInterrupt:
        manager.log("Stopped")
    except Exception as e:
        manager.log(f"Error: {e}", "ERROR")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(run_trading_bot())
