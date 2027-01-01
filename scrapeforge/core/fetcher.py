"""
HTTP Fetcher module for ScrapeForge
Handles requests, retries, proxies, and robots.txt compliance
"""

import asyncio
import random
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import aiohttp
from aiohttp import ClientSession, ClientTimeout, ClientError
from bs4 import BeautifulSoup

try:
    from scrapeforge.core.logger import ScrapeForgeLogger
    from scrapeforge.core.utils import (
        check_robots_txt, extract_domain, extract_links, get_crawl_delay,
        is_same_domain, is_valid_url, normalize_url
    )
except ImportError:
    from .logger import ScrapeForgeLogger
    from .utils import (
        check_robots_txt, extract_domain, extract_links, get_crawl_delay,
        is_same_domain, is_valid_url, normalize_url
    )


class Fetcher:
    """Asynchronous HTTP fetcher with retry, proxy, and rate limiting support"""
    
    def __init__(self, config: Dict[str, Any], storage_manager=None):
        self.config = config
        self.storage = storage_manager
        self.logger = ScrapeForgeLogger("fetcher")
        
        # Network settings
        self.concurrency = config['general']['concurrency']
        self.retry_attempts = config['general']['retry_attempts']
        self.backoff_factor = config['general']['backoff_factor']
        self.timeout = config['general']['timeout']
        self.delay_between_requests = config['general']['delay_between_requests']
        self.obey_robots = config['general']['obey_robots']
        
        # Proxies and user agents
        self.proxies = config['network']['proxies']
        self.user_agents = config['network']['user_agents']
        
        # State tracking
        self.visited_urls: Set[str] = set()
        self.failed_urls: Set[str] = set()
        self.session: Optional[ClientSession] = None
        self.semaphore: Optional[asyncio.Semaphore] = None
        
        # Rate limiting per domain
        self.domain_delays: Dict[str, float] = {}
        self.last_request_time: Dict[str, float] = {}
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
    
    async def initialize(self):
        """Initialize the fetcher"""
        # Create semaphore for concurrency control
        self.semaphore = asyncio.Semaphore(self.concurrency)
        
        # Create HTTP session
        timeout = ClientTimeout(total=self.timeout)
        connector = aiohttp.TCPConnector(limit=self.concurrency * 2)
        
        self.session = ClientSession(
            timeout=timeout,
            connector=connector,
            headers={'User-Agent': random.choice(self.user_agents)}
        )
        
        self.logger.info(f"Fetcher initialized with concurrency {self.concurrency}")
    
    async def close(self):
        """Close the fetcher and cleanup resources"""
        if self.session:
            await self.session.close()
        self.logger.info("Fetcher closed")
    
    def get_random_proxy(self) -> Optional[str]:
        """Get a random proxy from the list"""
        if not self.proxies:
            return None
        return random.choice(self.proxies)
    
    def get_random_user_agent(self) -> str:
        """Get a random user agent from the list"""
        return random.choice(self.user_agents)
    
    async def check_robots_compliance(self, url: str) -> Tuple[bool, float]:
        """Check if URL is allowed by robots.txt and get crawl delay"""
        if not self.obey_robots:
            return True, self.delay_between_requests
        
        try:
            user_agent = self.get_random_user_agent()
            allowed = check_robots_txt(url, user_agent)
            delay = get_crawl_delay(url, user_agent)
            
            self.logger.log_robots_check(url, allowed, user_agent)
            
            return allowed, delay
        except Exception as e:
            self.logger.warning(f"Robots.txt check failed for {url}: {e}")
            return True, self.delay_between_requests
    
    async def apply_rate_limiting(self, url: str):
        """Apply rate limiting based on domain"""
        domain = extract_domain(url)
        if not domain:
            return
        
        current_time = time.time()
        
        # Check if we need to wait
        if domain in self.last_request_time:
            time_since_last = current_time - self.last_request_time[domain]
            required_delay = self.domain_delays.get(domain, self.delay_between_requests)
            
            if time_since_last < required_delay:
                wait_time = required_delay - time_since_last
                self.logger.log_rate_limit(url, wait_time)
                await asyncio.sleep(wait_time)
        
        # Update timing
        self.last_request_time[domain] = time.time()
    
    async def fetch_url(self, url: str, use_proxy: bool = True) -> Optional[Dict[str, Any]]:
        """Fetch a single URL with retry logic"""
        if url in self.visited_urls:
            return None
        
        if url in self.failed_urls:
            return None
        
        # Check robots.txt compliance
        allowed, delay = await self.check_robots_compliance(url)
        if not allowed:
            self.logger.warning(f"URL blocked by robots.txt: {url}")
            return None
        
        # Update domain delay
        domain = extract_domain(url)
        if domain:
            self.domain_delays[domain] = delay
        
        # Apply rate limiting
        await self.apply_rate_limiting(url)
        
        # Use semaphore for concurrency control
        async with self.semaphore:
            return await self._fetch_with_retry(url, use_proxy)
    
    async def _fetch_with_retry(self, url: str, use_proxy: bool) -> Optional[Dict[str, Any]]:
        """Fetch URL with exponential backoff retry"""
        last_exception = None
        
        for attempt in range(self.retry_attempts + 1):
            try:
                result = await self._single_fetch(url, use_proxy)
                if result:
                    self.visited_urls.add(url)
                    return result
                
            except Exception as e:
                last_exception = e
                self.logger.warning(f"Fetch attempt {attempt + 1} failed for {url}: {e}")
                
                if attempt < self.retry_attempts:
                    # Exponential backoff
                    delay = self.backoff_factor ** attempt
                    self.logger.debug(f"Retrying {url} in {delay} seconds")
                    await asyncio.sleep(delay)
        
        # All retries failed
        self.failed_urls.add(url)
        self.logger.error(f"All fetch attempts failed for {url}: {last_exception}")
        return None
    
    async def _single_fetch(self, url: str, use_proxy: bool) -> Optional[Dict[str, Any]]:
        """Perform a single fetch request"""
        if not self.session:
            raise Exception("Session not initialized")
        
        # Prepare request
        headers = {'User-Agent': self.get_random_user_agent()}
        proxy = self.get_random_proxy() if use_proxy else None
        
        start_time = time.time()
        
        try:
            async with self.session.get(url, headers=headers, proxy=proxy) as response:
                response_time = (time.time() - start_time) * 1000
                
                # Read content
                content = await response.read()
                
                # Log request
                self.logger.log_request(
                    url, "GET", response.status, response_time
                )
                
                # Check for success
                if response.status >= 400:
                    raise ClientError(f"HTTP {response.status}")
                
                # Prepare result
                result = {
                    'url': url,
                    'status_code': response.status,
                    'headers': dict(response.headers),
                    'content': content,
                    'response_time_ms': response_time,
                    'fetch_time': time.time(),
                    'proxy_used': proxy,
                    'user_agent': headers['User-Agent']
                }
                
                return result
                
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.logger.log_request(url, "GET", None, response_time, str(e))
            raise
    
    async def scan_url(self, start_url: str, max_pages: int = 100, 
                      browser=None, parser=None) -> List[Dict[str, Any]]:
        """Scan a website starting from a URL"""
        self.logger.info(f"Starting scan of {start_url} (max {max_pages} pages)")
        
        if not is_valid_url(start_url):
            raise ValueError(f"Invalid URL: {start_url}")
        
        # Initialize
        await self.initialize()
        
        try:
            # Start with the initial URL
            urls_to_visit = [start_url]
            results = []
            base_domain = extract_domain(start_url)
            
            while urls_to_visit and len(results) < max_pages:
                # Get next batch of URLs
                current_batch = urls_to_visit[:self.concurrency]
                urls_to_visit = urls_to_visit[self.concurrency:]
                
                # Fetch batch concurrently
                tasks = []
                for url in current_batch:
                    if url not in self.visited_urls and url not in self.failed_urls:
                        task = self.fetch_url(url)
                        tasks.append(task)
                
                if not tasks:
                    break
                
                # Wait for batch completion
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Process results
                for result in batch_results:
                    if isinstance(result, Exception):
                        self.logger.error(f"Batch fetch error: {result}")
                        continue
                    
                    if result:
                        results.append(result)
                        
                        # Extract new URLs if we're still under the limit
                        if len(results) < max_pages:
                            new_urls = self._extract_new_urls(result, base_domain)
                            urls_to_visit.extend(new_urls)
                        
                        # Save evidence if storage is available
                        if self.storage:
                            await self.storage.save_evidence(result)
                        
                        # Parse content if parser is available
                        if parser:
                            parsed_data = await parser.parse_html(
                                result['content'], result['url']
                            )
                            if parsed_data and self.storage:
                                await self.storage.save_parsed_data({
                                    'url': result['url'],
                                    'parsed_data': parsed_data,
                                    'parse_time': time.time()
                                })
            
            self.logger.info(f"Scan completed: {len(results)} pages fetched")
            return results
            
        finally:
            await self.close()
    
    def _extract_new_urls(self, result: Dict[str, Any], base_domain: str) -> List[str]:
        """Extract new URLs from a fetched result"""
        try:
            # Decode content
            content = result['content'].decode('utf-8', errors='ignore')
            
            # Extract links
            links = extract_links(content, result['url'])
            
            # Filter for same domain and unvisited URLs
            new_urls = []
            for link in links:
                if (is_same_domain(link, result['url']) and 
                    link not in self.visited_urls and 
                    link not in self.failed_urls):
                    new_urls.append(link)
            
            return new_urls
            
        except Exception as e:
            self.logger.warning(f"Failed to extract URLs from {result['url']}: {e}")
            return []
    
    async def fetch_single_url(self, url: str, browser=None, parser=None) -> Optional[Dict[str, Any]]:
        """Fetch a single URL"""
        if not is_valid_url(url):
            raise ValueError(f"Invalid URL: {url}")
        
        await self.initialize()
        
        try:
            # Try regular HTTP fetch first
            result = await self.fetch_url(url)
            
            # If that fails and browser is available, try headless browser
            if not result and browser:
                self.logger.info(f"HTTP fetch failed, trying headless browser for {url}")
                result = await browser.fetch_page(url)
            
            if result:
                # Save evidence
                if self.storage:
                    await self.storage.save_evidence(result)
                
                # Parse content
                if parser:
                    parsed_data = await parser.parse_html(result['content'], result['url'])
                    if parsed_data and self.storage:
                        await self.storage.save_parsed_data({
                            'url': result['url'],
                            'parsed_data': parsed_data,
                            'parse_time': time.time()
                        })
            
            return result
            
        finally:
            await self.close()
