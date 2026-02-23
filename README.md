# Funding Arbitrage Bot - Quick Reference

## 🚀 Quick Start

### 1. First Time Setup
```bash
./quick_start.sh setup
nano .env  # Add your API keys
```

### 2. Scan for Opportunities
```bash
./quick_start.sh scan
```

### 3. Test on Testnet
```bash
./quick_start.sh test
```

### 4. Run Production
```bash
./quick_start.sh production
```

## 📁 Files Overview

| File | Purpose |
|------|---------|
| `multi_interval_arbitrage_bot.py` | Main bot code with real API integration |
| `run_bot.py` | Launcher script |
| `quick_start.sh` | Quick start helper scripts |
| `.env` | Your API keys (create from .env.template) |
| `MULTI_INTERVAL_GUIDE.md` | Complete strategy documentation |
| `requirements_full.txt` | Python dependencies |

## 🎯 Strategy Summary

- **Target**: Coins with 4hr or 8hr Binance funding
- **Method**: Long/short hedge between Hyperliquid and Binance
- **Entry**: Grid of 20 limit orders (fee savings)
- **Hold**: Dynamic - stays on HL if funding remains good
- **Exit**: Grid orders 60min before Binance funding
- **Expected**: 0.5-1.0% per cycle after fees

## 📊 Example Performance

**ETH with 8hr Binance funding:**
- Collect 8× hourly HL funding: 0.80%
- Collect 1× Binance funding: 0.40%
- Gross: 1.20%
- Fees: -0.15%
- **Net: 1.05% per 8-hour cycle**

## ⚠️ Important Notes

1. **Start Small**: Test with $1,000-$5,000 first
2. **Use Testnet**: Run in test mode before production
3. **Monitor Closely**: First 24 hours, watch every cycle
4. **Capital Split**: 50% on each exchange
5. **API Permissions**: Enable futures trading on Binance

## 🛠️ Troubleshooting

**Bot won't start:**
- Check .env file has correct API keys
- Verify API permissions (futures enabled)
- Run: `./quick_start.sh status`

**No opportunities found:**
- Funding rates may be too small
- Try lowering `MIN_PROFIT_THRESHOLD` in .env
- Check exchanges are accessible

**Orders not filling:**
- Increase `GRID_RANGE_PCT` for wider spread
- Check market liquidity
- Use smaller position size

## 📚 Full Documentation

See `MULTI_INTERVAL_GUIDE.md` for:
- Complete strategy explanation
- Risk management details
- Production deployment guide
- Tax and legal considerations

## 🆘 Support

- Read MULTI_INTERVAL_GUIDE.md
- Check logs: `./quick_start.sh logs`
- Test in scan mode: `./quick_start.sh scan`

## ⚖️ Disclaimer

Educational purposes only. Cryptocurrency trading involves substantial risk. Test thoroughly before using real capital.
