"""
Storage module for ScrapeForge
Handles SQLite database operations and evidence management
"""

import asyncio
import csv
import hashlib
import json
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiofiles
from pydantic import BaseModel

try:
    from scrapeforge.core.logger import ScrapeForgeLogger
    from scrapeforge.core.utils import create_directory_structure, generate_hash
except ImportError:
    from .logger import ScrapeForgeLogger
    from .utils import create_directory_structure, generate_hash


class PageRecord(BaseModel):
    """Model for page records in database"""
    url: str
    status_code: int
    fetch_time: float
    response_time_ms: float
    content_hash: str
    content_type: str
    content_length: int
    user_agent: str
    proxy_used: Optional[str] = None
    method: str = "http"
    html_path: Optional[str] = None
    screenshot_path: Optional[str] = None
    headers: Dict[str, str] = {}


class ParsedDataRecord(BaseModel):
    """Model for parsed data records"""
    url: str
    parser_name: str
    parse_time: float
    data: Dict[str, Any]
    item_count: int


class StorageManager:
    """Manages data storage and evidence collection"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = ScrapeForgeLogger("storage")
        
        # Paths
        self.data_path = config['storage']['data_path']
        self.evidence_path = config['storage']['evidence_path']
        self.sqlite_path = config['storage']['sqlite_path']
        
        # Create directories
        create_directory_structure(self.data_path)
        
        # Database connection
        self.db_path = f"{self.data_path}/{Path(self.sqlite_path).name}"
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database with required tables"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Pages table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS pages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        url TEXT UNIQUE NOT NULL,
                        status_code INTEGER NOT NULL,
                        fetch_time REAL NOT NULL,
                        response_time_ms REAL NOT NULL,
                        content_hash TEXT NOT NULL,
                        content_type TEXT,
                        content_length INTEGER,
                        user_agent TEXT,
                        proxy_used TEXT,
                        method TEXT DEFAULT 'http',
                        html_path TEXT,
                        screenshot_path TEXT,
                        headers TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Parsed data table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS parsed_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        url TEXT NOT NULL,
                        parser_name TEXT NOT NULL,
                        parse_time REAL NOT NULL,
                        data TEXT NOT NULL,
                        item_count INTEGER NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (url) REFERENCES pages (url)
                    )
                """)
                
                # Evidence manifest table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS evidence_manifest (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        file_path TEXT UNIQUE NOT NULL,
                        file_hash TEXT NOT NULL,
                        file_size INTEGER NOT NULL,
                        evidence_type TEXT NOT NULL,
                        url TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create indexes
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_pages_url ON pages (url)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_pages_fetch_time ON pages (fetch_time)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_data_url ON parsed_data (url)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_evidence_file_path ON evidence_manifest (file_path)")
                
                conn.commit()
                
            self.logger.info("Database initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize database: {e}")
            raise
    
    async def save_evidence(self, result: Dict[str, Any]) -> bool:
        """Save evidence (HTML, screenshots) and update database"""
        try:
            url = result['url']
            content = result['content']
            
            # Generate content hash
            content_hash = generate_hash(content)
            
            # Save HTML content
            html_path = await self._save_html_content(content, url)
            
            # Save screenshot if available
            screenshot_path = None
            if 'screenshot_path' in result and result['screenshot_path']:
                screenshot_path = result['screenshot_path']
            
            # Prepare page record
            page_record = PageRecord(
                url=url,
                status_code=result['status_code'],
                fetch_time=result['fetch_time'],
                response_time_ms=result['response_time_ms'],
                content_hash=content_hash,
                content_type=result['headers'].get('content-type', 'text/html'),
                content_length=len(content),
                user_agent=result.get('user_agent', ''),
                proxy_used=result.get('proxy_used'),
                method=result.get('method', 'http'),
                html_path=html_path,
                screenshot_path=screenshot_path,
                headers=result['headers']
            )
            
            # Save to database
            await self._save_page_record(page_record)
            
            # Update evidence manifest
            await self._update_evidence_manifest(html_path, content_hash, len(content), 'html', url)
            if screenshot_path:
                await self._update_evidence_manifest(screenshot_path, '', 0, 'screenshot', url)
            
            self.logger.log_evidence(url, html_path, content_hash, len(content))
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save evidence for {result.get('url', 'unknown')}: {e}")
            return False
    
    async def _save_html_content(self, content: bytes, url: str) -> str:
        """Save HTML content to file"""
        try:
            # Generate filename
            domain = url.replace('https://', '').replace('http://', '').split('/')[0]
            timestamp = int(datetime.now().timestamp())
            filename = f"{domain}_{timestamp}.html"
            file_path = f"{self.evidence_path}/pages/{filename}"
            
            # Ensure directory exists
            Path(file_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Save content
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(content)
            
            return file_path
            
        except Exception as e:
            self.logger.error(f"Failed to save HTML content: {e}")
            raise
    
    async def _save_page_record(self, record: PageRecord):
        """Save page record to database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO pages (
                        url, status_code, fetch_time, response_time_ms, content_hash,
                        content_type, content_length, user_agent, proxy_used, method,
                        html_path, screenshot_path, headers
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    record.url, record.status_code, record.fetch_time, record.response_time_ms,
                    record.content_hash, record.content_type, record.content_length,
                    record.user_agent, record.proxy_used, record.method,
                    record.html_path, record.screenshot_path, json.dumps(record.headers)
                ))
                
                conn.commit()
                
        except Exception as e:
            self.logger.error(f"Failed to save page record: {e}")
            raise
    
    async def _update_evidence_manifest(self, file_path: str, file_hash: str, 
                                      file_size: int, evidence_type: str, url: str):
        """Update evidence manifest"""
        try:
            # Get file size if not provided
            if file_size == 0 and Path(file_path).exists():
                file_size = Path(file_path).stat().st_size
            
            # Generate hash if not provided
            if not file_hash and Path(file_path).exists():
                with open(file_path, 'rb') as f:
                    content = f.read()
                file_hash = generate_hash(content)
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO evidence_manifest (
                        file_path, file_hash, file_size, evidence_type, url
                    ) VALUES (?, ?, ?, ?, ?)
                """, (file_path, file_hash, file_size, evidence_type, url))
                
                conn.commit()
                
        except Exception as e:
            self.logger.error(f"Failed to update evidence manifest: {e}")
    
    async def save_parsed_data(self, parsed_data: Dict[str, Any]) -> bool:
        """Save parsed data to database"""
        try:
            url = parsed_data['url']
            data = parsed_data['parsed_data']
            parse_time = parsed_data['parse_time']
            
            # Determine parser name
            parser_name = data.get('parser_name', 'default')
            item_count = len(data.get('items', []))
            
            # Create record
            record = ParsedDataRecord(
                url=url,
                parser_name=parser_name,
                parse_time=parse_time,
                data=data,
                item_count=item_count
            )
            
            # Save to database
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO parsed_data (
                        url, parser_name, parse_time, data, item_count
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    record.url, record.parser_name, record.parse_time,
                    json.dumps(record.data), record.item_count
                ))
                
                conn.commit()
            
            self.logger.log_parsing(url, item_count, parser_name)
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save parsed data: {e}")
            return False
    
    async def get_page_records(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get page records from database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT * FROM pages 
                    ORDER BY fetch_time DESC 
                    LIMIT ?
                """, (limit,))
                
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
                
        except Exception as e:
            self.logger.error(f"Failed to get page records: {e}")
            return []
    
    async def get_parsed_data(self, url: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get parsed data from database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                if url:
                    cursor.execute("""
                        SELECT * FROM parsed_data 
                        WHERE url = ?
                        ORDER BY parse_time DESC
                    """, (url,))
                else:
                    cursor.execute("""
                        SELECT * FROM parsed_data 
                        ORDER BY parse_time DESC
                    """)
                
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
                
        except Exception as e:
            self.logger.error(f"Failed to get parsed data: {e}")
            return []
    
    async def export_to_json(self, output_dir: str) -> str:
        """Export data to JSON format"""
        try:
            # Create output directory if it doesn't exist
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            output_path = f"{output_dir}/scrapeforge_export_{int(datetime.now().timestamp())}.json"
            
            # Get all data
            pages = await self.get_page_records()
            parsed_data = await self.get_parsed_data()
            
            export_data = {
                'export_time': datetime.now().isoformat(),
                'total_pages': len(pages),
                'total_parsed_records': len(parsed_data),
                'pages': pages,
                'parsed_data': parsed_data
            }
            
            # Save to file
            async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(export_data, indent=2, default=str))
            
            self.logger.info(f"Data exported to JSON: {output_path}")
            return output_path
            
        except Exception as e:
            self.logger.error(f"Failed to export to JSON: {e}")
            raise
    
    async def export_to_csv(self, output_dir: str) -> str:
        """Export data to CSV format"""
        try:
            # Create output directory if it doesn't exist
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            timestamp = int(datetime.now().timestamp())
            pages_path = f"{output_dir}/pages_{timestamp}.csv"
            parsed_path = f"{output_dir}/parsed_data_{timestamp}.csv"
            
            # Export pages
            pages = await self.get_page_records()
            if pages:
                with open(pages_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=pages[0].keys())
                    writer.writeheader()
                    writer.writerows(pages)
            
            # Export parsed data
            parsed_data = await self.get_parsed_data()
            if parsed_data:
                with open(parsed_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=parsed_data[0].keys())
                    writer.writeheader()
                    writer.writerows(parsed_data)
            
            self.logger.info(f"Data exported to CSV: {pages_path}, {parsed_path}")
            return f"{pages_path}, {parsed_path}"
            
        except Exception as e:
            self.logger.error(f"Failed to export to CSV: {e}")
            raise
    
    async def export_to_zip(self, output_dir: str) -> str:
        """Export data and evidence to ZIP format"""
        try:
            # Create output directory if it doesn't exist
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            timestamp = int(datetime.now().timestamp())
            zip_path = f"{output_dir}/scrapeforge_evidence_{timestamp}.zip"
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Add database
                zipf.write(self.db_path, 'scrapeforge.db')
                
                # Add evidence files
                evidence_dir = Path(self.evidence_path)
                if evidence_dir.exists():
                    for file_path in evidence_dir.rglob('*'):
                        if file_path.is_file():
                            arcname = file_path.relative_to(evidence_dir.parent)
                            zipf.write(file_path, arcname)
                
                # Add export data
                json_path = await self.export_to_json(output_dir)
                zipf.write(json_path, 'export_data.json')
            
            self.logger.info(f"Evidence bundle created: {zip_path}")
            return zip_path
            
        except Exception as e:
            self.logger.error(f"Failed to create evidence bundle: {e}")
            raise
    
    async def generate_evidence_bundle(self, output_dir: str) -> str:
        """Generate comprehensive evidence bundle with hash manifest"""
        try:
            timestamp = int(datetime.now().timestamp())
            bundle_path = f"{output_dir}/evidence_bundle_{timestamp}"
            
            # Create bundle directory
            Path(bundle_path).mkdir(parents=True, exist_ok=True)
            
            # Copy evidence files
            evidence_dir = Path(self.evidence_path)
            if evidence_dir.exists():
                import shutil
                shutil.copytree(evidence_dir, f"{bundle_path}/evidence")
            
            # Copy database
            shutil.copy2(self.db_path, f"{bundle_path}/scrapeforge.db")
            
            # Generate hash manifest
            manifest = await self._generate_hash_manifest(bundle_path)
            manifest_path = f"{bundle_path}/hash_manifest.json"
            
            async with aiofiles.open(manifest_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(manifest, indent=2))
            
            # Create ZIP bundle
            zip_path = f"{bundle_path}.zip"
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in Path(bundle_path).rglob('*'):
                    if file_path.is_file():
                        arcname = file_path.relative_to(bundle_path)
                        zipf.write(file_path, arcname)
            
            # Clean up temporary directory
            import shutil
            shutil.rmtree(bundle_path)
            
            self.logger.info(f"Evidence bundle generated: {zip_path}")
            return zip_path
            
        except Exception as e:
            self.logger.error(f"Failed to generate evidence bundle: {e}")
            raise
    
    async def _generate_hash_manifest(self, bundle_path: str) -> Dict[str, Any]:
        """Generate hash manifest for all files in bundle"""
        manifest = {
            'generated_at': datetime.now().isoformat(),
            'files': {}
        }
        
        try:
            for file_path in Path(bundle_path).rglob('*'):
                if file_path.is_file():
                    with open(file_path, 'rb') as f:
                        content = f.read()
                    
                    file_hash = generate_hash(content)
                    relative_path = str(file_path.relative_to(bundle_path))
                    
                    manifest['files'][relative_path] = {
                        'sha256': file_hash,
                        'size': len(content),
                        'modified': datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                    }
            
            return manifest
            
        except Exception as e:
            self.logger.error(f"Failed to generate hash manifest: {e}")
            return manifest
