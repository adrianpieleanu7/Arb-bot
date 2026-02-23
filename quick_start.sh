#!/bin/bash

# Quick Start Script for Funding Arbitrage Bot

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}🤖 Funding Arbitrage Bot - Quick Start${NC}"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${RED}❌ .env file not found!${NC}"
    echo -e "   Please copy .env.template to .env and fill in your keys:"
    echo -e "   ${YELLOW}cp .env.template .env${NC}"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}📦 Creating virtual environment...${NC}"
    python3 -m venv venv
fi

# Activate virtual environment
echo -e "${BLUE}🔧 Activating virtual environment...${NC}"
source venv/bin/activate

# Check if dependencies are installed
if ! python3 -c "import dotenv" 2>/dev/null; then
    echo -e "${YELLOW}📦 Installing dependencies...${NC}"
    pip install --upgrade pip
    pip install python-dotenv hyperliquid-python-sdk python-binance eth-account requests
    echo -e "${GREEN}✅ Dependencies installed${NC}"
fi

# Parse command
case "$1" in
    scan)
        echo -e "${GREEN}🔍 Scanning for opportunities (no trading)...${NC}"
        echo ""
        python3 run_bot.py
        ;;
    trade)
        echo -e "${GREEN}🚀 Starting bot in TRADING mode...${NC}"
        echo -e "${YELLOW}⚠️  WARNING: Bot will execute real trades!${NC}"
        read -p "Are you sure? (yes/no): " confirm
        if [ "$confirm" = "yes" ]; then
            python3 multi_interval_arbitrage_bot.py
        else
            echo -e "${RED}Cancelled.${NC}"
        fi
        ;;
    test)
        echo -e "${GREEN}🧪 Running in test mode (testnet)...${NC}"
        export USE_TESTNET=True
        python3 run_bot.py
        ;;
    install)
        echo -e "${GREEN}📦 Installing dependencies...${NC}"
        pip install --upgrade pip
        pip install python-dotenv hyperliquid-python-sdk python-binance eth-account requests
        echo -e "${GREEN}✅ Dependencies installed${NC}"
        ;;
    *)
        echo -e "Usage: $0 {scan|trade|test|install}"
        echo ""
        echo -e "  ${GREEN}scan${NC}    - Scan for opportunities (no trading)"
        echo -e "  ${GREEN}trade${NC}   - Start bot in trading mode (LIVE)"
        echo -e "  ${GREEN}test${NC}    - Test mode with testnet"
        echo -e "  ${GREEN}install${NC} - Install/update dependencies"
        echo ""
        exit 1
        ;;
esac
