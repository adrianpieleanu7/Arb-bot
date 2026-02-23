#!/usr/bin/env python3
"""
Diagnostic v2 - Check the SECOND item in meta_and_asset_ctxs (contexts)
"""

from hyperliquid.info import Info
from hyperliquid.utils import constants
import json

print("🔍 Checking Hyperliquid API contexts (item [1])...\n")

try:
    hl_info = Info(constants.MAINNET_API_URL, skip_ws=True)

    result = hl_info.meta_and_asset_ctxs()

    print(f"meta_and_asset_ctxs() returns list with {len(result)} items\n")

    if len(result) >= 2:
        print("="*70)
        print("ITEM [1] - Asset Contexts (should have funding rates):")
        print("="*70)

        contexts = result[1]
        print(f"Type: {type(contexts)}")

        if isinstance(contexts, list):
            print(f"Length: {len(contexts)}")
            if len(contexts) > 0:
                print(f"\nFirst 3 context items:")
                for i, ctx in enumerate(contexts[:3]):
                    print(f"\nContext {i}:")
                    print(json.dumps(ctx, indent=2)[:300])

        elif isinstance(contexts, dict):
            print(f"Keys: {list(contexts.keys())[:20]}")

            # Check first few keys
            for key in list(contexts.keys())[:3]:
                print(f"\n{key}:")
                print(json.dumps(contexts[key], indent=2)[:300])

    print("\n" + "="*70)
    print("\n💡 Now I can fix the code with correct structure!")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
