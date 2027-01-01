"""
Logging system for ScrapeForge
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry)


class ScrapeForgeLogger:
    """Custom logger for ScrapeForge with structured logging"""
    
    def __init__(self, name: str = "scrapeforge"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
        
        # Prevent duplicate handlers
        if self.logger.handlers:
            return
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
    
    def add_file_handler(self, log_file: str, json_format: bool = True):
        """Add file handler for logging"""
        # Create logs directory if it doesn't exist
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        
        if json_format:
            formatter = JSONFormatter()
        else:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
    
    def log_request(self, url: str, method: str = "GET", status_code: Optional[int] = None, 
                   response_time: Optional[float] = None, error: Optional[str] = None):
        """Log HTTP request details"""
        extra_fields = {
            'type': 'http_request',
            'url': url,
            'method': method,
            'status_code': status_code,
            'response_time_ms': response_time,
            'error': error
        }
        
        if error:
            self.logger.error(f"Request failed: {method} {url}", extra={'extra_fields': extra_fields})
        else:
            self.logger.info(f"Request successful: {method} {url} -> {status_code}", 
                           extra={'extra_fields': extra_fields})
    
    def log_evidence(self, url: str, file_path: str, file_hash: str, file_size: int):
        """Log evidence capture"""
        extra_fields = {
            'type': 'evidence_capture',
            'url': url,
            'file_path': file_path,
            'file_hash': file_hash,
            'file_size_bytes': file_size
        }
        
        self.logger.info(f"Evidence captured: {url} -> {file_path}", 
                        extra={'extra_fields': extra_fields})
    
    def log_parsing(self, url: str, extracted_items: int, parser_used: str):
        """Log parsing results"""
        extra_fields = {
            'type': 'parsing',
            'url': url,
            'extracted_items': extracted_items,
            'parser_used': parser_used
        }
        
        self.logger.info(f"Parsing completed: {url} -> {extracted_items} items", 
                        extra={'extra_fields': extra_fields})
    
    def log_security(self, event_type: str, details: Dict[str, Any]):
        """Log security-related events"""
        extra_fields = {
            'type': 'security',
            'event_type': event_type,
            **details
        }
        
        self.logger.warning(f"Security event: {event_type}", 
                          extra={'extra_fields': extra_fields})
    
    def log_robots_check(self, url: str, allowed: bool, user_agent: str):
        """Log robots.txt check results"""
        extra_fields = {
            'type': 'robots_check',
            'url': url,
            'allowed': allowed,
            'user_agent': user_agent
        }
        
        if allowed:
            self.logger.info(f"Robots.txt check passed: {url}", 
                           extra={'extra_fields': extra_fields})
        else:
            self.logger.warning(f"Robots.txt check failed: {url}", 
                              extra={'extra_fields': extra_fields})
    
    def log_rate_limit(self, url: str, delay: float):
        """Log rate limiting"""
        extra_fields = {
            'type': 'rate_limit',
            'url': url,
            'delay_seconds': delay
        }
        
        self.logger.info(f"Rate limiting: {url} -> {delay}s delay", 
                        extra={'extra_fields': extra_fields})
    
    def debug(self, message: str, **kwargs):
        """Debug level logging"""
        self.logger.debug(message, extra={'extra_fields': kwargs})
    
    def info(self, message: str, **kwargs):
        """Info level logging"""
        self.logger.info(message, extra={'extra_fields': kwargs})
    
    def warning(self, message: str, **kwargs):
        """Warning level logging"""
        self.logger.warning(message, extra={'extra_fields': kwargs})
    
    def error(self, message: str, **kwargs):
        """Error level logging"""
        self.logger.error(message, extra={'extra_fields': kwargs})
    
    def critical(self, message: str, **kwargs):
        """Critical level logging"""
        self.logger.critical(message, extra={'extra_fields': kwargs})


def setup_logger(log_level: str = "INFO", log_file: Optional[str] = None, 
                json_format: bool = True) -> ScrapeForgeLogger:
    """Setup and configure logger"""
    logger = ScrapeForgeLogger()
    
    # Set log level
    level_map = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    
    logger.logger.setLevel(level_map.get(log_level.upper(), logging.INFO))
    
    # Add file handler if specified
    if log_file:
        logger.add_file_handler(log_file, json_format)
    
    return logger
