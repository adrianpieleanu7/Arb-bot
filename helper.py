#!/usr/bin/env python3
"""
Python alternative to quick_start.sh
Works on all platforms without permission issues
"""

import sys
import os
import subprocess
import shutil

def setup():
    """First time setup"""
    print("📦 Installing dependencies...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements_full.txt"])

    if not os.path.exists(".env"):
        print("📝 Creating .env file...")
        shutil.copy(".env.template", ".env")
        print("✅ Created .env - Please edit it with your API keys")
        print("   Edit .env file with your text editor")
    else:
        print("⚠️  .env already exists")

    print("\n✅ Setup complete!")

def scan():
    """Scan for opportunities without trading"""
    print("🔍 Scanning for opportunities...")
    code = """
import asyncio
from multi_interval_arbitrage_bot import MultiIntervalArbitrageBot
from dotenv import load_dotenv
import os

load_dotenv()

bot = MultiIntervalArbitrageBot(
    hl_private_key=os.getenv('HL_PRIVATE_KEY'),
    hl_wallet_address=os.getenv('HL_WALLET_ADDRESS'),
    bn_api_key=os.getenv('BN_API_KEY'),
    bn_api_secret=os.getenv('BN_API_SECRET'),
    use_testnet=True
)

async def scan_only():
    opps = await bot.get_all_funding_rates()
    print(f'\n📊 Found {len(opps)} opportunities:\n')
    for i, opp in enumerate(opps[:20], 1):
        print(f'{i:2d}. {opp.symbol:6s} | Profit: {opp.estimated_profit_pct:.3f}% | Interval: {opp.bn_funding_interval}hr')

asyncio.run(scan_only())
"""
    subprocess.run([sys.executable, "-c", code])

def test():
    """Run in test mode"""
    print("🧪 Running in TEST MODE...")
    os.environ['USE_TESTNET'] = 'True'
    subprocess.run([sys.executable, "run_bot.py"])

def production():
    """Run in production mode"""
    print("🚀 Running in PRODUCTION MODE...")
    confirm = input("⚠️  This will trade with real money. Continue? (yes/no): ")
    if confirm.lower() == 'yes':
        os.environ['USE_TESTNET'] = 'False'
        subprocess.run([sys.executable, "run_bot.py"])
    else:
        print("Cancelled.")

def status():
    """Check bot status"""
    import psutil

    running = False
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = proc.info.get('cmdline', [])
            if cmdline and 'run_bot.py' in ' '.join(cmdline):
                print(f"✅ Bot is RUNNING (PID: {proc.info['pid']})")
                running = True
                break
        except:
            continue

    if not running:
        print("⏸️  Bot is STOPPED")

def main():
    """Main menu"""
    commands = {
        'setup': setup,
        'scan': scan,
        'test': test,
        'production': production,
        'prod': production,
        'status': status,
    }

    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print("""
Multi-Interval Funding Arbitrage Bot - Helper Script

Usage: python3 helper.py [command]

Commands:
  setup       - First time setup (install deps, create .env)
  scan        - Scan for opportunities only (no trading)
  test        - Run bot in testnet mode
  production  - Run bot with real money
  status      - Check if bot is running

Examples:
  python3 helper.py setup
  python3 helper.py scan
  python3 helper.py test
""")
        return

    command = sys.argv[1]
    commands[command]()

if __name__ == "__main__":
    main()
