# 🧪 TESTING WORKFLOW - Step by Step Guide

## Phase 1: Testnet Setup & Testing

### Step 1: Test Binance Testnet Connection
```bash
python3 test_binance_testnet.py
```

**Expected Output:**
```
✅ Test 1: Connection & Authentication
   Account connected: True

✅ Test 2: Account Balance
   Total Balance: $100,000.00 USDT

✅ Test 3: Market Data Access
   Available symbols: 200+

✅ Test 4: Funding Rate Data
   BTC funding rate: -0.0100%

✅ Test 5: Position Access
   Current open positions: 0

🎉 Binance Testnet Connection: SUCCESS!
```

**If it fails:**
- Check you're using TESTNET keys (not mainnet)
- Visit https://testnet.binancefuture.com/ to create testnet account
- Get testnet funds from "Get Test Funds" button

---

### Step 2: Test Hyperliquid Testnet Connection
```bash
python3 test_hyperliquid_testnet.py
```

**Expected Output:**
```
✅ Test 1: Wallet Setup
   Address: 0x...

✅ Test 2: Account State
   Balance: $1,000.00 USDC

✅ Test 3: Market Data
   Available coins: 206

✅ Test 4: Price Data
   BTC price: $75,850.00

✅ Test 5: Position Access
   Current open positions: 0

🎉 Hyperliquid Testnet Connection: SUCCESS!
```

**If it fails:**
- Check HL_PRIVATE_KEY in .env is correct
- Visit https://app.hyperliquid-testnet.xyz/
- Request testnet USDC from faucet

---

### Step 3: Run Paper Trading Simulation
```bash
python3 paper_trading.py
```

This will:
1. Find best opportunity
2. Simulate opening positions
3. Simulate hourly funding collection
4. Simulate position flip
5. Show theoretical P&L

**Expected Output:**
```
📊 PAPER TRADE: Opening position on MOVE
======================================================================
   Symbol: MOVE
   Interval: 4hr
   Expected Profit: +0.768%

   INITIAL POSITIONS (hours 1-3):
      Hyperliquid: LONG 8.3333 @ $120.00
      Binance: SHORT 8.3333 @ $120.00

💰 Hour 1: Collected $1.20 from HL
💰 Hour 2: Collected $1.20 from HL
💰 Hour 3: Collected $1.20 from HL

🔄 FLIPPING POSITIONS at Hour 4
======================================================================
   💰 Collected from BN: $5.80
   💸 Paid to HL: $1.20
   ✅ Flip Profit: $4.60

📈 CYCLE COMPLETE
======================================================================
   Total Funding Collected: $8.20
   Flip Fees: -$0.60
   Net Profit: $7.60 (+0.760%)
```

**What to check:**
- ✅ Profit calculation matches expected
- ✅ Flipping logic works correctly
- ✅ Fees are reasonable
- ✅ No errors in simulation

---

## Phase 2: Testnet Live Trading

### Step 4: Test with Testnet (Real Orders, Fake Money)
```bash
# Make sure .env has USE_TESTNET=True
python3 trading_bot.py
```

**What will happen:**
1. Scans for best opportunity
2. Opens REAL positions on TESTNET
3. Monitors funding collection
4. Flips positions at right time
5. Closes and reports P&L

**Monitor for:**
- ✅ Positions open correctly
- ✅ Sizes are equal value on both exchanges
- ✅ Funding is collected
- ✅ Flip happens at right time
- ✅ No errors or failed orders

**Let it run for at least ONE full cycle (4-8 hours)**

---

## Phase 3: Mainnet Testing (Small Size)

### Step 5: Switch to Mainnet with Tiny Position

**⚠️ CRITICAL SAFETY CHECKS:**

Before going live:
- [ ] Tested on testnet for 24+ hours
- [ ] Verified at least 2 successful cycles
- [ ] Confirmed funding collection works
- [ ] Checked fee calculations
- [ ] Ready to lose this money (risk management!)

**Update .env for mainnet:**
```bash
USE_TESTNET=False
POSITION_SIZE_USD=50  # Start TINY!

# Use MAINNET keys (different from testnet!)
BN_API_KEY=your_mainnet_api_key
BN_API_SECRET=your_mainnet_secret
HL_PRIVATE_KEY=your_mainnet_private_key
```

**Run:**
```bash
python3 trading_bot.py
```

**Monitor CLOSELY for first 24 hours:**
- Check positions every hour
- Verify funding is being collected
- Confirm flips happen correctly
- Watch for any errors

---

## Phase 4: Scale Up (Gradually)

Only after 24-48 hours of successful tiny trades:

```bash
# Gradually increase
POSITION_SIZE_USD=100   # Day 3
POSITION_SIZE_USD=250   # Day 5
POSITION_SIZE_USD=500   # Week 2
POSITION_SIZE_USD=1000  # Week 3
```

**Never go above what you can afford to lose!**

---

## Emergency Commands

### Stop Trading Immediately
```bash
Ctrl+C  # This will close all positions
```

### Manually Close All Positions
```python
# In Python console:
import asyncio
from trading_bot import TradingManager
# ... initialize bot ...
asyncio.run(manager.close_all_positions())
```

### Check Current Positions

**Hyperliquid:**
```python
user_state = bot.hl_info.user_state(bot.hl_address)
print(user_state['assetPositions'])
```

**Binance:**
```python
positions = bot.bn_client.futures_position_information()
active = [p for p in positions if float(p['positionAmt']) != 0]
print(active)
```

---

## Expected Returns

**Conservative estimates:**

| Position Size | Daily Profit (0.5% avg) | Monthly | Risk |
|--------------|-------------------------|---------|------|
| $100 | $0.50 | $15 | Very Low |
| $500 | $2.50 | $75 | Low |
| $1,000 | $5.00 | $150 | Medium |
| $5,000 | $25.00 | $750 | High |

**Actual returns vary based on:**
- Current funding rates
- Number of opportunities
- Execution efficiency
- Market volatility

---

## Troubleshooting

### "No opportunities found"
- Funding rates are too low
- Lower MIN_PROFIT_THRESHOLD in .env
- Wait for higher volatility

### "Failed to open position"
- Check account balance
- Verify API permissions
- Check position size isn't too large

### "Flip failed"
- Network issue - positions may be partially closed
- Manually check and close positions
- Restart bot

### Losses instead of profits
- Check fee calculations
- Verify funding rates are current
- Ensure flip timing is correct

---

## Success Checklist

Before considering the bot "production ready":

- [ ] Completed all 4 testing phases
- [ ] Minimum 10 successful cycles on testnet
- [ ] Minimum 5 successful cycles on mainnet (tiny size)
- [ ] Never lost more than expected (fees)
- [ ] Funding collection confirmed
- [ ] Flipping logic reliable
- [ ] Error handling works
- [ ] Can emergency stop anytime
- [ ] Comfortable with risk

---

## Next Steps

1. **Right now:** Run `python3 test_binance_testnet.py`
2. **Then:** Run `python3 test_hyperliquid_testnet.py`
3. **Then:** Run `python3 paper_trading.py`
4. **If all good:** Run `python3 trading_bot.py` on testnet
5. **After 24hr testnet success:** Consider tiny mainnet test

**Good luck! Start small, test thoroughly, scale gradually.** 🚀
