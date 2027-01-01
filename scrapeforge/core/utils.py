"""
Utility functions for ScrapeForge
"""

import hashlib
import re
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser


def load_config(config_path: str) -> Dict[str, Any]:
    """Load configuration from YAML file"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        raise Exception(f"Failed to load config from {config_path}: {e}")


def generate_hash(content: bytes) -> str:
    """Generate SHA256 hash of content"""
    return hashlib.sha256(content).hexdigest()


def is_valid_url(url: str) -> bool:
    """Check if URL is valid"""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def normalize_url(url: str, base_url: str = None) -> str:
    """Normalize URL by joining with base URL if relative"""
    if base_url:
        return urljoin(base_url, url)
    return url


def extract_domain(url: str) -> str:
    """Extract domain from URL"""
    try:
        return urlparse(url).netloc
    except Exception:
        return ""


def is_same_domain(url1: str, url2: str) -> bool:
    """Check if two URLs are from the same domain"""
    domain1 = extract_domain(url1)
    domain2 = extract_domain(url2)
    return domain1 == domain2 and domain1 != ""


def clean_filename(filename: str) -> str:
    """Clean filename for safe storage"""
    # Remove or replace invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Limit length
    if len(filename) > 200:
        filename = filename[:200]
    return filename


def detect_pii(text: str) -> Dict[str, List[str]]:
    """Detect PII in text"""
    pii = {
        'emails': [],
        'phones': [],
        'ssns': [],
        'credit_cards': []
    }
    
    # Email pattern
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    pii['emails'] = re.findall(email_pattern, text)
    
    # Phone pattern
    phone_pattern = r'(\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})'
    pii['phones'] = re.findall(phone_pattern, text)
    
    # SSN pattern (US format)
    ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
    pii['ssns'] = re.findall(ssn_pattern, text)
    
    # Credit card pattern (basic)
    cc_pattern = r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b'
    pii['credit_cards'] = re.findall(cc_pattern, text)
    
    return pii


def redact_pii(text: str, pii_data: Dict[str, List[str]]) -> str:
    """Redact PII from text"""
    redacted = text
    
    # Redact emails
    for email in pii_data['emails']:
        redacted = redacted.replace(email, '[REDACTED_EMAIL]')
    
    # Redact phones
    for phone in pii_data['phones']:
        if isinstance(phone, tuple):
            phone_str = ''.join(phone)
        else:
            phone_str = phone
        redacted = redacted.replace(phone_str, '[REDACTED_PHONE]')
    
    # Redact SSNs
    for ssn in pii_data['ssns']:
        redacted = redacted.replace(ssn, '[REDACTED_SSN]')
    
    # Redact credit cards
    for cc in pii_data['credit_cards']:
        redacted = redacted.replace(cc, '[REDACTED_CC]')
    
    return redacted


def check_robots_txt(url: str, user_agent: str = "*") -> bool:
    """Check if URL is allowed by robots.txt"""
    try:
        domain = extract_domain(url)
        if not domain:
            return False
        
        robots_url = f"http://{domain}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        
        return rp.can_fetch(user_agent, url)
    except Exception:
        # If robots.txt check fails, assume it's allowed
        return True


def get_crawl_delay(url: str, user_agent: str = "*") -> float:
    """Get crawl delay from robots.txt"""
    try:
        domain = extract_domain(url)
        if not domain:
            return 1.0
        
        robots_url = f"http://{domain}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        
        return rp.crawl_delay(user_agent) or 1.0
    except Exception:
        return 1.0


def create_directory_structure(base_path: str) -> None:
    """Create necessary directory structure"""
    paths = [
        f"{base_path}/data",
        f"{base_path}/evidence",
        f"{base_path}/evidence/pages",
        f"{base_path}/evidence/screenshots",
        f"{base_path}/logs",
        f"{base_path}/exports"
    ]
    
    for path in paths:
        Path(path).mkdir(parents=True, exist_ok=True)


def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f}{size_names[i]}"


def extract_links(html: str, base_url: str) -> List[str]:
    """Extract all links from HTML"""
    from bs4 import BeautifulSoup
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        links = []
        
        for tag in soup.find_all(['a', 'link']):
            href = tag.get('href')
            if href:
                full_url = urljoin(base_url, href)
                if is_valid_url(full_url):
                    links.append(full_url)
        
        return list(set(links))  # Remove duplicates
    except Exception:
        return []


def extract_metadata(html: str) -> Dict[str, str]:
    """Extract metadata from HTML"""
    from bs4 import BeautifulSoup
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        metadata = {}
        
        # Title
        title_tag = soup.find('title')
        if title_tag:
            metadata['title'] = title_tag.get_text().strip()
        
        # Meta tags
        for meta in soup.find_all('meta'):
            name = meta.get('name') or meta.get('property')
            content = meta.get('content')
            if name and content:
                metadata[name] = content
        
        return metadata
    except Exception:
        return {}
