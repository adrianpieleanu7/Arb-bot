import requests
import pandas as pd
from datetime import datetime, timezone
import time
import math

class FundingArbitrageScanner:
    """
    Scanner for funding rate arbitrage between Hyperliquid and Binance
    Accounts for variable funding intervals and fee thresholds
    TIME-AWARE: Shows remaining collections until next Binance payment
    """
    
    def __init__(self, fee_threshold=0.0688, min_daily_volume=500000):
        """
        Initialize scanner
        
        Args:
            fee_threshold: Entry+Exit fees per position as % (default 0.0688%)
            min_daily_volume: Minimum daily volume in USD on Hyperliquid (default $500,000)
        """
        self.hyperliquid_url = "https://api.hyperliquid.xyz/info"
        self.binance_base_url = "https://fapi.binance.com"
        self.fee_threshold = fee_threshold
        self.min_daily_volume = min_daily_volume
        
    def get_hyperliquid_funding_rates(self):
        """Fetch current funding rates from Hyperliquid (hourly payments)"""
        try:
            payload = {"type": "metaAndAssetCtxs"}
            response = requests.post(self.hyperliquid_url, json=payload, timeout=10)
            data = response.json()
            
            funding_data = {}
            
            # data[0] contains universe (asset names), data[1] contains contexts
            universe = data[0]['universe']
            contexts = data[1]
            
            # Match universe names with context data
            for i, asset_ctx in enumerate(contexts):
                if i < len(universe):
                    coin = universe[i]['name']
                    
                    # Get funding rate from context
                    funding_rate = float(asset_ctx.get('funding', '0'))
                    mark_price = float(asset_ctx.get('markPx', '0'))
                    open_interest = float(asset_ctx.get('openInterest', '0'))
                    daily_volume = float(asset_ctx.get('dayNtlVlm', '0'))
                    
                    # Convert to percentage
                    funding_rate_pct = funding_rate * 100
                    
                    # Filter by liquidity: mark price > 0, open interest > 0, daily volume >= min threshold
                    if mark_price > 0 and open_interest > 0 and daily_volume >= self.min_daily_volume:
                        funding_data[coin] = {
                            'funding_rate_pct': funding_rate_pct,
                            'mark_price': mark_price,
                            'open_interest': open_interest,
                            'daily_volume': daily_volume,
                            'interval_hours': 1,
                            'next_funding_min': self._get_hl_next_funding_minutes()
                        }
                
            return funding_data
            
        except Exception as e:
            print(f"Error fetching Hyperliquid data: {e}")
            return {}
    
    def _get_hl_next_funding_minutes(self):
        """Calculate minutes until next Hyperliquid funding (every hour at :00)"""
        now = datetime.now(timezone.utc)
        minutes_past_hour = now.minute
        seconds_past_minute = now.second
        
        minutes_until = 60 - minutes_past_hour - (1 if seconds_past_minute > 0 else 0)
        return minutes_until
    
    def get_binance_funding_rates(self):
        """Fetch funding rates and intervals from Binance"""
        try:
            # Get funding rates
            premium_url = f"{self.binance_base_url}/fapi/v1/premiumIndex"
            response = requests.get(premium_url, timeout=10)
            premium_data = response.json()
            
            # Get funding intervals
            funding_info_url = f"{self.binance_base_url}/fapi/v1/fundingInfo"
            funding_info_response = requests.get(funding_info_url, timeout=10)
            funding_info = funding_info_response.json()
            
            # Create interval lookup
            interval_map = {}
            for info in funding_info:
                symbol = info['symbol']
                # Extract interval in hours
                interval_hours = int(info.get('fundingIntervalHours', 8))
                interval_map[symbol] = interval_hours
            
            funding_data = {}
            
            for item in premium_data:
                symbol = item['symbol']
                
                # Convert BTCUSDT to BTC
                if symbol.endswith('USDT'):
                    coin = symbol.replace('USDT', '')
                else:
                    continue
                
                funding_rate = float(item.get('lastFundingRate', 0))
                mark_price = float(item.get('markPrice', 0))
                next_funding_time = int(item.get('nextFundingTime', 0))
                
                # Get interval for this coin
                interval_hours = interval_map.get(symbol, 8)
                
                # Calculate minutes until next funding
                current_time_ms = int(time.time() * 1000)
                minutes_until = (next_funding_time - current_time_ms) / (1000 * 60)
                
                # Convert to percentage
                funding_rate_pct = funding_rate * 100
                
                funding_data[coin] = {
                    'funding_rate_pct': funding_rate_pct,
                    'mark_price': mark_price,
                    'interval_hours': interval_hours,
                    'next_funding_min': max(0, minutes_until),
                    'next_funding_time_ms': next_funding_time
                }
                
            return funding_data
            
        except Exception as e:
            print(f"Error fetching Binance data: {e}")
            return {}
    
    def calculate_opportunities(self):
        """
        Calculate arbitrage opportunities with timing-based collection strategy
        TIME-AWARE: Only counts remaining HL collections until next BN payment
        """
        hl_data = self.get_hyperliquid_funding_rates()
        binance_data = self.get_binance_funding_rates()
        
        # Find common pairs - coins that exist on BOTH exchanges
        common_coins = set(hl_data.keys()).intersection(set(binance_data.keys()))
        
        opportunities = []
        
        for coin in common_coins:
            hl = hl_data[coin]
            bn = binance_data[coin]
            
            # Funding rates (no leverage)
            hl_funding = hl['funding_rate_pct']
            bn_funding = bn['funding_rate_pct']
            daily_volume = hl['daily_volume']
            
            bn_interval = bn['interval_hours']
            bn_next_funding_min = bn['next_funding_min']
            
            # Calculate REMAINING HL collections until next BN payment
            remaining_hl_collections = self._calculate_remaining_hl_collections(bn_next_funding_min)
            
            # Calculate ACTUAL HL total based on remaining collections RIGHT NOW
            actual_hl_total = hl_funding * remaining_hl_collections
            
            # HL NET PROFIT: Only deduct fees if we're actually opening a HL position
            if remaining_hl_collections > 0:
                hl_net_profit = abs(actual_hl_total) - self.fee_threshold
            else:
                hl_net_profit = 0  # No position = no fees
            
            # BN NET PROFIT: 
            # = BN funding collected - HL funding we PAY (as hedge) - position fees
            hl_hedge_cost = abs(hl_funding * 1)  # Cost of hedging on HL for 1 hour
            bn_net_profit = abs(bn_funding) - hl_hedge_cost - self.fee_threshold
            
            # Total net profit
            total_net_profit = hl_net_profit + bn_net_profit
            
            # Calculate collection strategy
            strategy = self._calculate_collection_strategy(
                hl_funding, 
                bn_funding, 
                bn_interval,
                remaining_hl_collections,
                actual_hl_total,
                hl_net_profit,
                bn_net_profit,
                total_net_profit
            )
            
            if strategy['is_profitable']:
                opportunities.append({
                    'Coin': coin,
                    'HL_Rate_%': round(hl_funding, 4),
                    'BN_Rate_%': round(bn_funding, 4),
                    'BN_Interval_hrs': bn_interval,
                    'Remaining_HL': remaining_hl_collections,
                    'HL_Total_%': round(actual_hl_total, 4),
                    'HL_Net_%': round(hl_net_profit, 4),
                    'BN_Net_%': round(bn_net_profit, 4),
                    'Total_Net_%': round(total_net_profit, 4),
                    'Daily_Return_%': round(strategy['daily_return'], 2),
                    'HL_Volume_24h': f"${daily_volume:,.0f}",
                    'Strategy': strategy['description'],
                    'BN_Next_min': round(bn_next_funding_min, 1)
                })
        
        # Create DataFrame and sort by total net profit
        df = pd.DataFrame(opportunities)
        if len(df) > 0:
            df = df.sort_values('Total_Net_%', ascending=False)
        
        return df
    
    def _calculate_remaining_hl_collections(self, bn_next_funding_min):
        """
        Calculate how many HL hourly fundings remain until next BN payment
        
        Args:
            bn_next_funding_min: Minutes until next Binance funding
            
        Returns:
            Number of HL collections that can be captured before BN payment
        """
        # Convert minutes to hours
        hours_until_bn = bn_next_funding_min / 60
        
        # Floor to get complete hourly collections we can capture
        remaining_collections = math.floor(hours_until_bn)
        
        # Ensure at least 0
        return max(0, remaining_collections)
    
    def _calculate_collection_strategy(self, hl_funding, bn_funding, bn_interval, 
                                      remaining_hl_collections, actual_hl_total,
                                      hl_net_profit, bn_net_profit, total_net_profit):
        """
        Calculate optimal collection strategy based on ACTUAL remaining time
        """
        # Determine strategy based on funding signs
        if hl_funding < 0 and bn_funding < 0:
            # Both negative (collect on long)
            if remaining_hl_collections > 0:
                description = f"Long HL {remaining_hl_collections}x, flip Long BN (hedge Short HL)"
            else:
                description = f"Long BN (hedge Short HL)"
            
        elif hl_funding > 0 and bn_funding > 0:
            # Both positive (pay on long, so short to collect)
            if remaining_hl_collections > 0:
                description = f"Short HL {remaining_hl_collections}x, flip Short BN (hedge Long HL)"
            else:
                description = f"Short BN (hedge Long HL)"
            
        else:
            # Mixed signs
            if remaining_hl_collections > 0:
                description = f"Mixed: HL {remaining_hl_collections}x + BN flip (hedged)"
            else:
                description = f"BN only (hedged on HL)"
        
        is_profitable = total_net_profit > 0
        
        # Calculate DAILY return based on full cycles
        cycles_per_day = 24 / bn_interval
        
        # For daily return, use FULL CYCLE potential
        full_cycle_hl_collections = bn_interval - 1  # Collect HL (bn_interval - 1) times
        full_cycle_hl_total = hl_funding * full_cycle_hl_collections
        
        # Full cycle net profits
        full_cycle_hl_net = abs(full_cycle_hl_total) - self.fee_threshold
        # BN net: BN funding - HL hedge cost (1 hour) - fees
        full_cycle_bn_net = abs(bn_funding) - abs(hl_funding * 1) - self.fee_threshold
        full_cycle_total_net = full_cycle_hl_net + full_cycle_bn_net
        
        daily_return = full_cycle_total_net * cycles_per_day if full_cycle_total_net > 0 else 0
        
        return {
            'is_profitable': is_profitable,
            'description': description,
            'daily_return': daily_return
        }
    
    def scan(self, show_stats=True):
        """Run a single scan and display results"""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        
        print(f"\n{'='*120}")
        print(f"FUNDING ARBITRAGE SCANNER - {timestamp}")
        print(f"Fee per Position: {self.fee_threshold}% | Min HL Volume: ${self.min_daily_volume:,.0f}/day")
        print(f"{'='*120}\n")
        
        df = self.calculate_opportunities()
        
        if len(df) > 0:
            if show_stats:
                print(f"Found {len(df)} profitable opportunities\n")
            print(df.to_string(index=False))
        else:
            print("No profitable opportunities found above fee threshold.")
        
        return df
    
    def monitor(self, interval_seconds=60):
        """
        Continuous monitoring mode - updates every minute by default
        
        Args:
            interval_seconds: Seconds between scans (default 60 = 1 minute)
        """
        print(f"\n{'='*120}")
        print(f"STARTING CONTINUOUS MONITORING")
        print(f"Update interval: {interval_seconds} seconds")
        print(f"Press Ctrl+C to stop")
        print(f"{'='*120}")
        
        scan_count = 0
        
        try:
            while True:
                scan_count += 1
                print(f"\n[Scan #{scan_count}]")
                self.scan(show_stats=True)
                
                # Countdown to next scan
                print(f"\nNext update in {interval_seconds} seconds...")
                time.sleep(interval_seconds)
                
        except KeyboardInterrupt:
            print(f"\n\n{'='*120}")
            print(f"MONITORING STOPPED")
            print(f"Total scans completed: {scan_count}")
            print(f"{'='*120}\n")


# Usage
if __name__ == "__main__":
    # Create scanner with 0.0688% fee threshold and $500k minimum daily volume
    scanner = FundingArbitrageScanner(fee_threshold=0.0688, min_daily_volume=500000)
    
    # Start continuous monitoring (updates every 60 seconds)
    scanner.monitor(interval_seconds=300)
