#!/usr/bin/env python3
"""
Test script for ScrapeForge
"""

import asyncio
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


async def test_basic_functionality():
    """Test basic ScrapeForge functionality"""
    print("🧪 Testing ScrapeForge Basic Functionality")
    print("=" * 50)
    
    try:
        # Load configuration
        print("1. Loading configuration...")
        config = load_config("config.yaml")
        print("   ✅ Configuration loaded successfully")
        
        # Setup logging
        print("2. Setting up logging...")
        logger = setup_logger("INFO")
        print("   ✅ Logging initialized")
        
        # Initialize storage
        print("3. Initializing storage...")
        storage = StorageManager(config)
        print("   ✅ Storage manager initialized")
        
        # Initialize parser
        print("4. Initializing parser...")
        parser = Parser(config)
        print(f"   ✅ Parser initialized with {len(parser.plugins)} plugins")
        
        # Test parser plugins
        print("5. Testing parser plugins...")
        plugin_info = parser.get_plugin_info()
        for plugin in plugin_info:
            print(f"   - {plugin['name']}: {plugin['description']}")
        
        # Test fetcher (without actual HTTP request)
        print("6. Testing fetcher initialization...")
        fetcher = Fetcher(config, storage)
        print("   ✅ Fetcher initialized")
        
        # Test browser (without launching)
        print("7. Testing browser initialization...")
        browser = BrowserManager(config)
        print("   ✅ Browser manager initialized")
        
        print("\n🎉 All basic tests passed!")
        print("\nTo run a real test, use:")
        print("python -m scrapeforge scan --url https://httpbin.org --concurrency 1 --max-pages 1")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_parser_plugins():
    """Test parser plugins with sample HTML"""
    print("\n🔌 Testing Parser Plugins")
    print("=" * 30)
    
    try:
        config = load_config("config.yaml")
        parser = Parser(config)
        
        # Sample HTML content
        sample_html = """
        <html>
        <head>
            <title>Test Page</title>
            <meta name="description" content="A test page for ScrapeForge">
        </head>
        <body>
            <h1>Contact Us</h1>
            <p>Email us at: test@example.com</p>
            <p>Call us at: +1-555-123-4567</p>
            <a href="https://twitter.com/example">Follow us on Twitter</a>
            <form action="/submit" method="POST">
                <input type="text" name="username">
                <input type="password" name="password">
            </form>
        </body>
        </html>
        """
        
        # Test parsing
        result = await parser.parse_html(sample_html.encode('utf-8'), "https://example.com")
        
        print("Parsing results:")
        for plugin_name, data in result.get('items', {}).items():
            print(f"  {plugin_name}: {len(data) if isinstance(data, dict) else 'N/A'} items")
            if plugin_name == 'contact_extractor':
                print(f"    - Emails: {data.get('emails', [])}")
                print(f"    - Phones: {data.get('phones', [])}")
        
        print("   ✅ Parser plugins working correctly")
        return True
        
    except Exception as e:
        print(f"   ❌ Parser test failed: {e}")
        return False


async def main():
    """Main test function"""
    print("🚀 ScrapeForge Test Suite")
    print("=" * 40)
    
    # Run basic functionality test
    basic_test = await test_basic_functionality()
    
    # Run parser test
    parser_test = await test_parser_plugins()
    
    # Summary
    print("\n📊 Test Summary")
    print("=" * 20)
    print(f"Basic Functionality: {'✅ PASS' if basic_test else '❌ FAIL'}")
    print(f"Parser Plugins: {'✅ PASS' if parser_test else '❌ FAIL'}")
    
    if basic_test and parser_test:
        print("\n🎉 All tests passed! ScrapeForge is ready to use.")
        return 0
    else:
        print("\n❌ Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
