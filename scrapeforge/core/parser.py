"""
Parser module for ScrapeForge
Handles HTML parsing and plugin system for data extraction
"""

import asyncio
import importlib
import inspect
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable

from bs4 import BeautifulSoup
from lxml import html, etree

try:
    from scrapeforge.core.logger import ScrapeForgeLogger
    from scrapeforge.core.utils import detect_pii, extract_links, extract_metadata
except ImportError:
    from .logger import ScrapeForgeLogger
    from .utils import detect_pii, extract_links, extract_metadata


class ParserPlugin:
    """Base class for parser plugins"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = ScrapeForgeLogger(f"plugin_{name}")
    
    def match(self, url: str, html_content: str) -> bool:
        """Check if this plugin should be used for the given URL/content"""
        return True
    
    def parse(self, html_content: str, url: str) -> Dict[str, Any]:
        """Parse HTML content and extract data"""
        return {}


class ContactExtractorPlugin(ParserPlugin):
    """Extract contact information (emails, phones, etc.)"""
    
    def __init__(self):
        super().__init__("contact_extractor")
    
    def parse(self, html_content: str, url: str) -> Dict[str, Any]:
        """Extract contact information"""
        try:
            # Email pattern
            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            emails = re.findall(email_pattern, html_content)
            
            # Phone pattern (various formats)
            phone_patterns = [
                r'\+?1[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})',  # US format
                r'\+?[0-9]{1,3}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}',  # International
                r'\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}',  # Simple US
            ]
            
            phones = []
            for pattern in phone_patterns:
                matches = re.findall(pattern, html_content)
                if isinstance(matches[0], tuple) if matches else False:
                    phones.extend([''.join(match) for match in matches])
                else:
                    phones.extend(matches)
            
            # Social media links
            social_patterns = {
                'twitter': r'https?://(?:www\.)?twitter\.com/[a-zA-Z0-9_]+',
                'facebook': r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9.]+',
                'linkedin': r'https?://(?:www\.)?linkedin\.com/in/[a-zA-Z0-9-]+',
                'instagram': r'https?://(?:www\.)?instagram\.com/[a-zA-Z0-9_.]+',
            }
            
            social_links = {}
            for platform, pattern in social_patterns.items():
                matches = re.findall(pattern, html_content)
                social_links[platform] = list(set(matches))
            
            return {
                'emails': list(set(emails)),
                'phones': list(set(phones)),
                'social_links': social_links
            }
            
        except Exception as e:
            self.logger.error(f"Contact extraction failed: {e}")
            return {}


class LinkExtractorPlugin(ParserPlugin):
    """Extract all links from HTML"""
    
    def __init__(self):
        super().__init__("link_extractor")
    
    def parse(self, html_content: str, url: str) -> Dict[str, Any]:
        """Extract all links"""
        try:
            links = extract_links(html_content, url)
            
            # Categorize links
            internal_links = []
            external_links = []
            file_links = []
            
            for link in links:
                if link.startswith(url.split('/')[0] + '//' + url.split('/')[2]):
                    internal_links.append(link)
                elif any(link.endswith(ext) for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.zip']):
                    file_links.append(link)
                else:
                    external_links.append(link)
            
            return {
                'all_links': links,
                'internal_links': internal_links,
                'external_links': external_links,
                'file_links': file_links,
                'total_links': len(links)
            }
            
        except Exception as e:
            self.logger.error(f"Link extraction failed: {e}")
            return {}


class MetadataExtractorPlugin(ParserPlugin):
    """Extract metadata from HTML"""
    
    def __init__(self):
        super().__init__("metadata_extractor")
    
    def parse(self, html_content: str, url: str) -> Dict[str, Any]:
        """Extract metadata"""
        try:
            metadata = extract_metadata(html_content)
            
            # Additional metadata extraction
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Open Graph tags
            og_tags = {}
            for tag in soup.find_all('meta', property=lambda x: x and x.startswith('og:')):
                og_tags[tag.get('property')] = tag.get('content')
            
            # Twitter Card tags
            twitter_tags = {}
            for tag in soup.find_all('meta', attrs={'name': lambda x: x and x.startswith('twitter:')}):
                twitter_tags[tag.get('name')] = tag.get('content')
            
            # Schema.org structured data
            schema_data = []
            for script in soup.find_all('script', type='application/ld+json'):
                try:
                    import json
                    data = json.loads(script.string)
                    schema_data.append(data)
                except:
                    pass
            
            return {
                'basic_metadata': metadata,
                'og_tags': og_tags,
                'twitter_tags': twitter_tags,
                'schema_data': schema_data
            }
            
        except Exception as e:
            self.logger.error(f"Metadata extraction failed: {e}")
            return {}


class SecurityHeadersPlugin(ParserPlugin):
    """Extract security-related information"""
    
    def __init__(self):
        super().__init__("security_headers")
    
    def parse(self, html_content: str, url: str) -> Dict[str, Any]:
        """Extract security information"""
        try:
            # This would typically work with response headers
            # For now, we'll extract what we can from HTML
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Look for security-related meta tags
            security_meta = {}
            security_patterns = [
                'x-frame-options', 'x-content-type-options', 'x-xss-protection',
                'content-security-policy', 'strict-transport-security', 'referrer-policy'
            ]
            
            for meta in soup.find_all('meta'):
                name = meta.get('name', '').lower()
                if any(pattern in name for pattern in security_patterns):
                    security_meta[name] = meta.get('content')
            
            # Look for forms and potential security issues
            forms = soup.find_all('form')
            form_analysis = []
            
            for form in forms:
                form_data = {
                    'action': form.get('action', ''),
                    'method': form.get('method', 'GET').upper(),
                    'has_https': form.get('action', '').startswith('https://'),
                    'inputs': []
                }
                
                for input_tag in form.find_all('input'):
                    input_data = {
                        'type': input_tag.get('type', 'text'),
                        'name': input_tag.get('name', ''),
                        'required': input_tag.has_attr('required')
                    }
                    form_data['inputs'].append(input_data)
                
                form_analysis.append(form_data)
            
            return {
                'security_meta_tags': security_meta,
                'forms_analysis': form_analysis,
                'total_forms': len(forms)
            }
            
        except Exception as e:
            self.logger.error(f"Security analysis failed: {e}")
            return {}


class Parser:
    """Main parser class that manages plugins and extraction"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = ScrapeForgeLogger("parser")
        
        # Plugin management
        self.plugins: List[ParserPlugin] = []
        self.plugins_dir = Path("scrapeforge/plugins")
        
        # Initialize built-in plugins
        self._init_builtin_plugins()
        
        # Load external plugins
        self._load_external_plugins()
    
    def _init_builtin_plugins(self):
        """Initialize built-in plugins"""
        builtin_plugins = [
            ContactExtractorPlugin(),
            LinkExtractorPlugin(),
            MetadataExtractorPlugin(),
            SecurityHeadersPlugin()
        ]
        
        self.plugins.extend(builtin_plugins)
        self.logger.info(f"Loaded {len(builtin_plugins)} built-in plugins")
    
    def _load_external_plugins(self):
        """Load external plugins from plugins directory"""
        if not self.plugins_dir.exists():
            self.plugins_dir.mkdir(parents=True, exist_ok=True)
            return
        
        try:
            # Look for Python files in plugins directory
            for plugin_file in self.plugins_dir.glob("*.py"):
                if plugin_file.name.startswith("__"):
                    continue
                
                try:
                    # Import the plugin module
                    module_name = f"scrapeforge.plugins.{plugin_file.stem}"
                    spec = importlib.util.spec_from_file_location(module_name, plugin_file)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    
                    # Find plugin classes
                    for name, obj in inspect.getmembers(module):
                        if (inspect.isclass(obj) and 
                            issubclass(obj, ParserPlugin) and 
                            obj != ParserPlugin):
                            
                            plugin_instance = obj()
                            self.plugins.append(plugin_instance)
                            self.logger.info(f"Loaded external plugin: {plugin_instance.name}")
                
                except Exception as e:
                    self.logger.warning(f"Failed to load plugin {plugin_file}: {e}")
        
        except Exception as e:
            self.logger.error(f"Failed to load external plugins: {e}")
    
    async def parse_html(self, html_content: bytes, url: str) -> Dict[str, Any]:
        """Parse HTML content using all applicable plugins"""
        try:
            # Decode HTML content
            html_str = html_content.decode('utf-8', errors='ignore')
            
            # Initialize result
            result = {
                'url': url,
                'parser_name': 'multi_parser',
                'items': {},
                'total_items': 0,
                'plugins_used': []
            }
            
            # Run each plugin
            for plugin in self.plugins:
                try:
                    # Check if plugin should be used
                    if plugin.match(url, html_str):
                        plugin_result = plugin.parse(html_str, url)
                        
                        if plugin_result:
                            result['items'][plugin.name] = plugin_result
                            result['plugins_used'].append(plugin.name)
                            
                            # Count items
                            if isinstance(plugin_result, dict):
                                result['total_items'] += len(plugin_result)
                            elif isinstance(plugin_result, list):
                                result['total_items'] += len(plugin_result)
                
                except Exception as e:
                    self.logger.warning(f"Plugin {plugin.name} failed for {url}: {e}")
            
            # Detect PII if enabled
            if self.config.get('security', {}).get('detect_pii', False):
                pii_data = detect_pii(html_str)
                if any(pii_data.values()):
                    result['items']['pii_detection'] = pii_data
                    result['total_items'] += sum(len(items) for items in pii_data.values())
            
            self.logger.log_parsing(url, result['total_items'], 'multi_parser')
            return result
            
        except Exception as e:
            self.logger.error(f"HTML parsing failed for {url}: {e}")
            return {}
    
    async def parse_html_directory(self, directory: str) -> List[Dict[str, Any]]:
        """Parse all HTML files in a directory"""
        results = []
        directory_path = Path(directory)
        
        if not directory_path.exists():
            self.logger.error(f"Directory not found: {directory}")
            return results
        
        # Find HTML files
        html_files = list(directory_path.glob("**/*.html"))
        
        self.logger.info(f"Found {len(html_files)} HTML files to parse")
        
        # Parse each file
        for html_file in html_files:
            try:
                with open(html_file, 'rb') as f:
                    content = f.read()
                
                # Extract URL from filename or use file path
                url = f"file://{html_file.absolute()}"
                
                result = await self.parse_html(content, url)
                if result:
                    results.append(result)
                
            except Exception as e:
                self.logger.error(f"Failed to parse {html_file}: {e}")
        
        self.logger.info(f"Parsed {len(results)} files successfully")
        return results
    
    def get_plugin_info(self) -> List[Dict[str, Any]]:
        """Get information about loaded plugins"""
        plugin_info = []
        
        for plugin in self.plugins:
            info = {
                'name': plugin.name,
                'type': type(plugin).__name__,
                'description': plugin.__doc__ or "No description available"
            }
            plugin_info.append(info)
        
        return plugin_info
    
    def add_plugin(self, plugin: ParserPlugin):
        """Add a custom plugin"""
        self.plugins.append(plugin)
        self.logger.info(f"Added custom plugin: {plugin.name}")
    
    def remove_plugin(self, plugin_name: str) -> bool:
        """Remove a plugin by name"""
        for i, plugin in enumerate(self.plugins):
            if plugin.name == plugin_name:
                del self.plugins[i]
                self.logger.info(f"Removed plugin: {plugin_name}")
                return True
        
        self.logger.warning(f"Plugin not found: {plugin_name}")
        return False
