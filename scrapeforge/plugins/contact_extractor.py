"""
Contact Information Extractor Plugin
Extracts emails, phone numbers, and social media links
"""

import re
from scrapeforge.core.parser import ParserPlugin


class ContactExtractorPlugin(ParserPlugin):
    """Extract contact information from web pages"""
    
    def __init__(self):
        super().__init__("contact_extractor")
    
    def match(self, url: str, html_content: str) -> bool:
        """Match pages that might contain contact information"""
        # Look for common contact-related keywords
        contact_keywords = [
            'contact', 'about', 'team', 'staff', 'support', 'help',
            'email', 'phone', 'address', 'location', 'office'
        ]
        
        content_lower = html_content.lower()
        return any(keyword in content_lower for keyword in contact_keywords)
    
    def parse(self, html_content: str, url: str) -> dict:
        """Extract contact information"""
        try:
            # Email patterns
            email_patterns = [
                r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
                r'mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,})'
            ]
            
            emails = []
            for pattern in email_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                emails.extend(matches)
            
            # Phone number patterns
            phone_patterns = [
                r'\+?1[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})',  # US format
                r'\+?[0-9]{1,3}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}',  # International
                r'\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}',  # Simple US
                r'tel:([+\d\s\-\(\)]+)'
            ]
            
            phones = []
            for pattern in phone_patterns:
                matches = re.findall(pattern, html_content)
                if matches and isinstance(matches[0], tuple):
                    phones.extend([''.join(match) for match in matches])
                else:
                    phones.extend(matches)
            
            # Social media links
            social_patterns = {
                'twitter': r'https?://(?:www\.)?twitter\.com/[a-zA-Z0-9_]+',
                'facebook': r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9.]+',
                'linkedin': r'https?://(?:www\.)?linkedin\.com/in/[a-zA-Z0-9-]+',
                'instagram': r'https?://(?:www\.)?instagram\.com/[a-zA-Z0-9_.]+',
                'youtube': r'https?://(?:www\.)?youtube\.com/(?:c/|channel/|user/)?[a-zA-Z0-9_-]+',
                'github': r'https?://(?:www\.)?github\.com/[a-zA-Z0-9_-]+'
            }
            
            social_links = {}
            for platform, pattern in social_patterns.items():
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                social_links[platform] = list(set(matches))
            
            # Address patterns (basic)
            address_patterns = [
                r'\d+\s+[A-Za-z0-9\s,.-]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Place|Pl)',
                r'[A-Za-z0-9\s,.-]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Place|Pl)\s*\d+'
            ]
            
            addresses = []
            for pattern in address_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                addresses.extend(matches)
            
            return {
                'emails': list(set(emails)),
                'phones': list(set(phones)),
                'social_links': social_links,
                'addresses': list(set(addresses)),
                'total_contacts': len(set(emails)) + len(set(phones)) + sum(len(links) for links in social_links.values())
            }
            
        except Exception as e:
            self.logger.error(f"Contact extraction failed: {e}")
            return {}
