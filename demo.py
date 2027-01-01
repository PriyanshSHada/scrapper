#!/usr/bin/env python3
"""
ScrapeForge Demo Script
Demonstrates the key features of ScrapeForge
"""

import asyncio
import json
import sys
from pathlib import Path

# Add the current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

from scrapeforge.core.logger import setup_logger
from scrapeforge.core.storage import StorageManager
from scrapeforge.core.fetcher import Fetcher
from scrapeforge.core.browser import BrowserManager
from scrapeforge.core.parser import Parser
from scrapeforge.core.utils import load_config


async def demo_scrapeforge():
    """Demonstrate ScrapeForge capabilities"""
    print("🔧 ScrapeForge Demo - Advanced Web Scraping Tool")
    print("=" * 60)
    
    try:
        # Load configuration
        print("1. Loading configuration...")
        config = load_config("config.yaml")
        print("   ✅ Configuration loaded")
        
        # Setup logging
        print("2. Setting up logging...")
        logger = setup_logger("INFO")
        print("   ✅ Logging initialized")
        
        # Initialize components
        print("3. Initializing components...")
        storage = StorageManager(config)
        fetcher = Fetcher(config, storage)
        browser = BrowserManager(config)
        parser = Parser(config)
        print("   ✅ All components initialized")
        
        # Show loaded plugins
        print("4. Loaded parser plugins:")
        plugin_info = parser.get_plugin_info()
        for plugin in plugin_info:
            print(f"   - {plugin['name']}: {plugin['description']}")
        
        # Demo URL
        demo_url = "https://httpbin.org/html"
        print(f"\n5. Demonstrating fetch of: {demo_url}")
        
        # Fetch with regular HTTP
        print("   Fetching with HTTP...")
        result = await fetcher.fetch_single_url(demo_url, browser=None, parser=parser)
        
        if result:
            print(f"   ✅ HTTP fetch successful - Status: {result['status_code']}")
            print(f"   📄 Content length: {len(result['content'])} bytes")
            print(f"   ⏱️  Response time: {result['response_time_ms']:.2f}ms")
            
            # Show extracted data
            if 'parsed_data' in result:
                parsed = result['parsed_data']
                print(f"   🔍 Extracted data:")
                for plugin_name, data in parsed.get('items', {}).items():
                    if isinstance(data, dict):
                        item_count = len(data)
                        print(f"      - {plugin_name}: {item_count} items")
                        if plugin_name == 'contact_extractor' and data.get('emails'):
                            print(f"        Emails found: {data['emails']}")
        
        # Fetch with headless browser
        print("\n6. Demonstrating headless browser fetch...")
        browser_result = await browser.fetch_page(demo_url)
        
        if browser_result:
            print(f"   ✅ Browser fetch successful - Status: {browser_result['status_code']}")
            print(f"   📄 Content length: {len(browser_result['content'])} bytes")
            print(f"   📸 Screenshot: {browser_result.get('screenshot_path', 'N/A')}")
            print(f"   🌐 User Agent: {browser_result.get('user_agent', 'N/A')[:50]}...")
        
        # Show database records
        print("\n7. Database records:")
        pages = await storage.get_page_records(limit=5)
        print(f"   📊 Total pages in database: {len(pages)}")
        
        for page in pages:
            print(f"   - {page['url']} (Status: {page['status_code']}, Time: {page['response_time_ms']:.2f}ms)")
        
        # Show parsed data
        parsed_data = await storage.get_parsed_data()
        print(f"   🔍 Total parsed records: {len(parsed_data)}")
        
        # Export demonstration
        print("\n8. Exporting data...")
        export_path = await storage.export_to_json("./demo_exports")
        print(f"   ✅ Data exported to: {export_path}")
        
        # Show file structure
        print("\n9. Generated file structure:")
        print("   📁 data/")
        print("      - scrapeforge.db (SQLite database)")
        print("   📁 evidence/")
        print("      - pages/ (HTML files)")
        print("      - screenshots/ (Screenshots from browser)")
        print("   📁 logs/")
        print("      - scrapeforge.log (Structured logs)")
        print("   📁 demo_exports/")
        print("      - scrapeforge_export_*.json (Exported data)")
        
        print("\n🎉 Demo completed successfully!")
        print("\nTo use ScrapeForge:")
        print("  python -m scrapeforge scan --url https://example.com")
        print("  python -m scrapeforge fetch --url https://example.com --headless")
        print("  python -m scrapeforge export --format json --output ./exports")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # Cleanup
        if 'browser' in locals():
            await browser.close()
        if 'fetcher' in locals():
            await fetcher.close()


async def main():
    """Main demo function"""
    success = await demo_scrapeforge()
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
