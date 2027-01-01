"""
Security Analyzer Plugin
Analyzes web pages for security vulnerabilities and issues
"""

import re
from bs4 import BeautifulSoup
from scrapeforge.core.parser import ParserPlugin


class SecurityAnalyzerPlugin(ParserPlugin):
    """Analyze web pages for security issues"""
    
    def __init__(self):
        super().__init__("security_analyzer")
    
    def match(self, url: str, html_content: str) -> bool:
        """Match all pages for security analysis"""
        return True
    
    def parse(self, html_content: str, url: str) -> dict:
        """Analyze page for security issues"""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            issues = []
            warnings = []
            info = []
            
            # Check for forms
            forms = soup.find_all('form')
            form_issues = self._analyze_forms(forms)
            issues.extend(form_issues['issues'])
            warnings.extend(form_issues['warnings'])
            info.extend(form_issues['info'])
            
            # Check for external resources
            resource_issues = self._analyze_external_resources(soup)
            issues.extend(resource_issues['issues'])
            warnings.extend(resource_issues['warnings'])
            info.extend(resource_issues['info'])
            
            # Check for inline scripts
            script_issues = self._analyze_scripts(soup)
            issues.extend(script_issues['issues'])
            warnings.extend(script_issues['warnings'])
            info.extend(script_issues['info'])
            
            # Check for mixed content
            mixed_content = self._check_mixed_content(html_content, url)
            if mixed_content:
                warnings.append("Mixed content detected (HTTP resources on HTTPS page)")
            
            # Check for sensitive data exposure
            sensitive_data = self._check_sensitive_data(html_content)
            if sensitive_data:
                issues.extend(sensitive_data)
            
            return {
                'security_issues': issues,
                'security_warnings': warnings,
                'security_info': info,
                'total_issues': len(issues),
                'total_warnings': len(warnings),
                'risk_level': self._calculate_risk_level(issues, warnings)
            }
            
        except Exception as e:
            self.logger.error(f"Security analysis failed: {e}")
            return {}
    
    def _analyze_forms(self, forms) -> dict:
        """Analyze forms for security issues"""
        issues = []
        warnings = []
        info = []
        
        for i, form in enumerate(forms):
            form_id = f"form_{i}"
            
            # Check form action
            action = form.get('action', '')
            if not action:
                warnings.append(f"{form_id}: Form has no action attribute")
            elif action.startswith('http://') and not action.startswith('https://'):
                issues.append(f"{form_id}: Form action uses HTTP instead of HTTPS")
            
            # Check form method
            method = form.get('method', 'GET').upper()
            if method == 'GET' and any(input_tag.get('type') == 'password' for input_tag in form.find_all('input')):
                issues.append(f"{form_id}: Password field in GET form")
            
            # Check for password fields
            password_fields = form.find_all('input', {'type': 'password'})
            if password_fields:
                info.append(f"{form_id}: Contains {len(password_fields)} password field(s)")
                
                # Check if password field has autocomplete disabled
                for field in password_fields:
                    if not field.get('autocomplete') == 'off':
                        warnings.append(f"{form_id}: Password field should have autocomplete='off'")
            
            # Check for CSRF protection
            csrf_fields = form.find_all('input', {'name': re.compile(r'csrf|token', re.I)})
            if not csrf_fields and method == 'POST':
                warnings.append(f"{form_id}: POST form without apparent CSRF protection")
            
            # Check for file uploads
            file_inputs = form.find_all('input', {'type': 'file'})
            if file_inputs:
                info.append(f"{form_id}: Contains file upload field(s)")
                
                # Check for file type restrictions
                for field in file_inputs:
                    accept = field.get('accept', '')
                    if not accept:
                        warnings.append(f"{form_id}: File upload without type restrictions")
        
        return {'issues': issues, 'warnings': warnings, 'info': info}
    
    def _analyze_external_resources(self, soup) -> dict:
        """Analyze external resources for security issues"""
        issues = []
        warnings = []
        info = []
        
        # Check external scripts
        scripts = soup.find_all('script', src=True)
        external_scripts = [s for s in scripts if s['src'].startswith('http')]
        
        for script in external_scripts:
            src = script['src']
            if src.startswith('http://'):
                issues.append(f"External script loaded over HTTP: {src}")
            else:
                info.append(f"External script loaded: {src}")
        
        # Check external stylesheets
        stylesheets = soup.find_all('link', rel='stylesheet', href=True)
        external_css = [s for s in stylesheets if s['href'].startswith('http')]
        
        for css in external_css:
            href = css['href']
            if href.startswith('http://'):
                issues.append(f"External stylesheet loaded over HTTP: {href}")
            else:
                info.append(f"External stylesheet loaded: {href}")
        
        # Check external images
        images = soup.find_all('img', src=True)
        external_images = [img for img in images if img['src'].startswith('http')]
        
        for img in external_images:
            src = img['src']
            if src.startswith('http://'):
                warnings.append(f"External image loaded over HTTP: {src}")
        
        return {'issues': issues, 'warnings': warnings, 'info': info}
    
    def _analyze_scripts(self, soup) -> dict:
        """Analyze inline scripts for security issues"""
        issues = []
        warnings = []
        info = []
        
        scripts = soup.find_all('script', string=True)
        
        for i, script in enumerate(scripts):
            script_id = f"script_{i}"
            content = script.string or ''
            
            # Check for eval usage
            if 'eval(' in content:
                issues.append(f"{script_id}: Uses eval() function")
            
            # Check for innerHTML usage
            if 'innerHTML' in content:
                warnings.append(f"{script_id}: Uses innerHTML (potential XSS risk)")
            
            # Check for document.write
            if 'document.write' in content:
                warnings.append(f"{script_id}: Uses document.write")
            
            # Check for inline event handlers
            inline_handlers = re.findall(r'on\w+\s*=', content)
            if inline_handlers:
                warnings.append(f"{script_id}: Contains inline event handlers: {', '.join(inline_handlers)}")
            
            # Check for hardcoded credentials
            credential_patterns = [
                r'password\s*[:=]\s*["\'][^"\']+["\']',
                r'api[_-]?key\s*[:=]\s*["\'][^"\']+["\']',
                r'token\s*[:=]\s*["\'][^"\']+["\']'
            ]
            
            for pattern in credential_patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    issues.append(f"{script_id}: Potential hardcoded credentials detected")
                    break
        
        return {'issues': issues, 'warnings': warnings, 'info': info}
    
    def _check_mixed_content(self, html_content: str, url: str) -> bool:
        """Check for mixed content issues"""
        if not url.startswith('https://'):
            return False
        
        # Look for HTTP resources
        http_patterns = [
            r'src=["\']http://[^"\']+["\']',
            r'href=["\']http://[^"\']+["\']',
            r'url\(["\']?http://[^"\']*["\']?\)'
        ]
        
        for pattern in http_patterns:
            if re.search(pattern, html_content):
                return True
        
        return False
    
    def _check_sensitive_data(self, html_content: str) -> list:
        """Check for sensitive data exposure"""
        issues = []
        
        # Common sensitive data patterns
        sensitive_patterns = {
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            'phone': r'\+?1?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})',
            'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
            'credit_card': r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b',
            'api_key': r'api[_-]?key["\']?\s*[:=]\s*["\']?[a-zA-Z0-9_-]{20,}["\']?',
            'password': r'password["\']?\s*[:=]\s*["\']?[^"\']{6,}["\']?'
        }
        
        for data_type, pattern in sensitive_patterns.items():
            matches = re.findall(pattern, html_content, re.IGNORECASE)
            if matches:
                issues.append(f"Potential {data_type} exposure detected: {len(matches)} matches")
        
        return issues
    
    def _calculate_risk_level(self, issues: list, warnings: list) -> str:
        """Calculate overall risk level"""
        if len(issues) >= 5:
            return "HIGH"
        elif len(issues) >= 2 or len(warnings) >= 5:
            return "MEDIUM"
        elif len(issues) >= 1 or len(warnings) >= 2:
            return "LOW"
        else:
            return "MINIMAL"
