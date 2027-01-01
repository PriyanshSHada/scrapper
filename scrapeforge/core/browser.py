"""
Browser module for ScrapeForge using Playwright
Handles headless browser operations for JavaScript-rendered pages
"""

import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from playwright.async_api import Playwright

try:
    from scrapeforge.core.logger import ScrapeForgeLogger
    from scrapeforge.core.utils import clean_filename, generate_hash
except ImportError:
    from .logger import ScrapeForgeLogger
    from .utils import clean_filename, generate_hash


class BrowserManager:
    """Manages headless browser operations using Playwright"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = ScrapeForgeLogger("browser")
        
        # Browser settings
        self.headless = config['general']['headless']
        self.timeout = config['general']['timeout'] * 1000  # Convert to ms
        self.evidence_path = config['storage']['evidence_path']
        
        # Browser instances
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        
        # User agents
        self.user_agents = config['network']['user_agents']
        
        # Create evidence directories
        Path(f"{self.evidence_path}/screenshots").mkdir(parents=True, exist_ok=True)
        Path(f"{self.evidence_path}/pages").mkdir(parents=True, exist_ok=True)
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
    
    async def initialize(self):
        """Initialize Playwright browser"""
        try:
            self.playwright = await async_playwright().start()
            
            # Launch browser
            self.browser = await self.playwright.chromium.launch(
                headless=self.headless,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-accelerated-2d-canvas',
                    '--no-first-run',
                    '--no-zygote',
                    '--disable-gpu'
                ]
            )
            
            # Create context with random user agent
            import random
            user_agent = random.choice(self.user_agents)
            
            self.context = await self.browser.new_context(
                user_agent=user_agent,
                viewport={'width': 1920, 'height': 1080},
                ignore_https_errors=True
            )
            
            self.logger.info("Browser initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize browser: {e}")
            raise
    
    async def close(self):
        """Close browser and cleanup resources"""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            
            self.logger.info("Browser closed")
            
        except Exception as e:
            self.logger.error(f"Error closing browser: {e}")
    
    async def fetch_page(self, url: str, wait_for: str = "networkidle") -> Optional[Dict[str, Any]]:
        """Fetch a page using headless browser"""
        if not self.context:
            await self.initialize()
        
        page = None
        start_time = time.time()
        
        try:
            # Create new page
            page = await self.context.new_page()
            
            # Set timeout
            page.set_default_timeout(self.timeout)
            
            # Navigate to URL
            self.logger.info(f"Navigating to {url}")
            response = await page.goto(url, wait_until=wait_for)
            
            if not response:
                self.logger.error(f"Failed to load page: {url}")
                return None
            
            response_time = (time.time() - start_time) * 1000
            
            # Get page content
            html_content = await page.content()
            content_bytes = html_content.encode('utf-8')
            
            # Take screenshot
            screenshot_path = await self._take_screenshot(page, url)
            
            # Save HTML content
            html_path = await self._save_html_content(content_bytes, url)
            
            # Get response headers
            headers = await self._get_response_headers(page)
            
            # Prepare result
            result = {
                'url': url,
                'status_code': response.status,
                'headers': headers,
                'content': content_bytes,
                'response_time_ms': response_time,
                'fetch_time': time.time(),
                'method': 'browser',
                'screenshot_path': screenshot_path,
                'html_path': html_path,
                'user_agent': await page.evaluate("navigator.userAgent")
            }
            
            self.logger.log_request(url, "GET", response.status, response_time)
            
            return result
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.logger.log_request(url, "GET", None, response_time, str(e))
            self.logger.error(f"Browser fetch failed for {url}: {e}")
            return None
            
        finally:
            if page:
                await page.close()
    
    async def _take_screenshot(self, page: Page, url: str) -> Optional[str]:
        """Take screenshot of the page"""
        try:
            # Generate filename
            domain = url.replace('https://', '').replace('http://', '').split('/')[0]
            filename = clean_filename(f"{domain}_{int(time.time())}.png")
            screenshot_path = f"{self.evidence_path}/screenshots/{filename}"
            
            # Take screenshot
            await page.screenshot(path=screenshot_path, full_page=True)
            
            self.logger.debug(f"Screenshot saved: {screenshot_path}")
            return screenshot_path
            
        except Exception as e:
            self.logger.warning(f"Failed to take screenshot for {url}: {e}")
            return None
    
    async def _save_html_content(self, content: bytes, url: str) -> Optional[str]:
        """Save HTML content to file"""
        try:
            # Generate filename
            domain = url.replace('https://', '').replace('http://', '').split('/')[0]
            filename = clean_filename(f"{domain}_{int(time.time())}.html")
            html_path = f"{self.evidence_path}/pages/{filename}"
            
            # Save content
            with open(html_path, 'wb') as f:
                f.write(content)
            
            self.logger.debug(f"HTML content saved: {html_path}")
            return html_path
            
        except Exception as e:
            self.logger.warning(f"Failed to save HTML content for {url}: {e}")
            return None
    
    async def _get_response_headers(self, page: Page) -> Dict[str, str]:
        """Get response headers from the page"""
        try:
            # Get headers from the main response
            response = page.url
            # Note: Playwright doesn't directly expose response headers in the same way
            # We'll return basic headers that we can determine
            headers = {
                'content-type': 'text/html',
                'user-agent': await page.evaluate("navigator.userAgent")
            }
            
            return headers
            
        except Exception as e:
            self.logger.warning(f"Failed to get response headers: {e}")
            return {}
    
    async def extract_links(self, url: str) -> List[str]:
        """Extract all links from a page using browser"""
        if not self.context:
            await self.initialize()
        
        page = None
        try:
            page = await self.context.new_page()
            page.set_default_timeout(self.timeout)
            
            await page.goto(url, wait_until="networkidle")
            
            # Extract all links
            links = await page.evaluate("""
                () => {
                    const links = Array.from(document.querySelectorAll('a[href]'));
                    return links.map(link => link.href);
                }
            """)
            
            # Filter valid URLs
            valid_links = []
            for link in links:
                if link and link.startswith(('http://', 'https://')):
                    valid_links.append(link)
            
            self.logger.info(f"Extracted {len(valid_links)} links from {url}")
            return valid_links
            
        except Exception as e:
            self.logger.error(f"Failed to extract links from {url}: {e}")
            return []
            
        finally:
            if page:
                await page.close()
    
    async def wait_for_element(self, url: str, selector: str, timeout: int = 10000) -> bool:
        """Wait for a specific element to appear on the page"""
        if not self.context:
            await self.initialize()
        
        page = None
        try:
            page = await self.context.new_page()
            page.set_default_timeout(timeout)
            
            await page.goto(url, wait_until="networkidle")
            
            # Wait for element
            await page.wait_for_selector(selector, timeout=timeout)
            
            self.logger.info(f"Element {selector} found on {url}")
            return True
            
        except Exception as e:
            self.logger.warning(f"Element {selector} not found on {url}: {e}")
            return False
            
        finally:
            if page:
                await page.close()
    
    async def execute_script(self, url: str, script: str) -> Any:
        """Execute JavaScript on a page and return the result"""
        if not self.context:
            await self.initialize()
        
        page = None
        try:
            page = await self.context.new_page()
            page.set_default_timeout(self.timeout)
            
            await page.goto(url, wait_until="networkidle")
            
            # Execute script
            result = await page.evaluate(script)
            
            self.logger.info(f"Script executed on {url}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to execute script on {url}: {e}")
            return None
            
        finally:
            if page:
                await page.close()
    
    async def get_page_metadata(self, url: str) -> Dict[str, Any]:
        """Get comprehensive page metadata using browser"""
        if not self.context:
            await self.initialize()
        
        page = None
        try:
            page = await self.context.new_page()
            page.set_default_timeout(self.timeout)
            
            await page.goto(url, wait_until="networkidle")
            
            # Extract metadata
            metadata = await page.evaluate("""
                () => {
                    return {
                        title: document.title,
                        url: window.location.href,
                        domain: window.location.hostname,
                        protocol: window.location.protocol,
                        port: window.location.port,
                        pathname: window.location.pathname,
                        search: window.location.search,
                        hash: window.location.hash,
                        userAgent: navigator.userAgent,
                        language: navigator.language,
                        platform: navigator.platform,
                        cookieEnabled: navigator.cookieEnabled,
                        onLine: navigator.onLine,
                        referrer: document.referrer,
                        lastModified: document.lastModified,
                        readyState: document.readyState,
                        characterSet: document.characterSet,
                        doctype: document.doctype ? document.doctype.name : null,
                        viewport: {
                            width: window.innerWidth,
                            height: window.innerHeight
                        },
                        links: Array.from(document.querySelectorAll('a[href]')).map(a => ({
                            href: a.href,
                            text: a.textContent.trim()
                        })),
                        images: Array.from(document.querySelectorAll('img[src]')).map(img => ({
                            src: img.src,
                            alt: img.alt,
                            width: img.width,
                            height: img.height
                        })),
                        forms: Array.from(document.querySelectorAll('form')).map(form => ({
                            action: form.action,
                            method: form.method,
                            inputs: Array.from(form.querySelectorAll('input')).map(input => ({
                                type: input.type,
                                name: input.name,
                                value: input.value
                            }))
                        }))
                    };
                }
            """)
            
            self.logger.info(f"Metadata extracted from {url}")
            return metadata
            
        except Exception as e:
            self.logger.error(f"Failed to get metadata from {url}: {e}")
            return {}
            
        finally:
            if page:
                await page.close()
