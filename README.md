# ScrapeForge 🔧

**Advanced Command-Line Web Scraping Tool for Cybersecurity and Digital Forensics**

ScrapeForge is a powerful, ethical web scraping tool designed specifically for cybersecurity research, digital forensics, and authorized penetration testing. It provides comprehensive data extraction capabilities while maintaining strict ethical guidelines and legal compliance.

## ⚠️ Legal Disclaimer

This tool is intended for:
- **Cybersecurity research**
- **Forensic data collection**
- **Authorized penetration testing**

**Do not use it to scrape sites without permission or to bypass security measures.**

## 🚀 Features

### Core Capabilities
- **Asynchronous HTTP scraping** with aiohttp
- **Headless browser support** using Playwright for JavaScript-rendered pages
- **Proxy rotation** and user-agent randomization
- **Robots.txt compliance** checking
- **Rate limiting** and retry mechanisms
- **Evidence collection** with hash verification
- **Plugin system** for custom data extraction

### Security & Forensics
- **PII detection** and optional redaction
- **Security vulnerability analysis**
- **Hash verification** for evidence integrity
- **Comprehensive logging** with structured JSON output
- **Evidence bundling** with manifest files

### Data Storage
- **SQLite database** for structured data storage
- **Multiple export formats** (JSON, CSV, ZIP)
- **Evidence preservation** with timestamps and metadata
- **Resume capability** for interrupted scraping jobs

## 📦 Installation

### Prerequisites
- Python 3.11+
- Poetry (recommended) or pip

### Install with Poetry
```bash
# Clone the repository
git clone https://github.com/PriyanshSHada/scrapper.git
cd scrapper

# Install dependencies
poetry install

# Install Playwright browsers
poetry run playwright install
```

### Install with pip
```bash
# Clone the repository
git clone https://github.com/PriyanshSHada/scrapper.git
cd scrapper

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install
```

### Platform installers

#### Linux

Install into the current user's `~/.local` directory:

```bash
chmod +x installers/linux/install.sh
./installers/linux/install.sh
```

To install elsewhere, set `PREFIX`:

```bash
PREFIX=/opt/scrapeforge ./installers/linux/install.sh
```

The desktop entry starts the GUI. CLI usage remains available as `scrapeforge`.

To build a Debian package from the source checkout:

```bash
chmod +x installers/linux/build-deb.sh
./installers/linux/build-deb.sh
sudo apt install ./dist/linux/scrapeforge_0.1.0_amd64.deb
```

#### Windows

Run this in PowerShell on Windows with Python 3.11+ and NSIS installed:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\installers\windows\build-installer.ps1
```

The script creates `dist\windows\ScrapeForge-Setup.exe`. It installs the GUI for the
current user and adds Start Menu and desktop shortcuts.

## 🛠️ Configuration

ScrapeForge uses a YAML configuration file (`config.yaml`):

```yaml
general:
  concurrency: 5
  obey_robots: true
  headless: true
  retry_attempts: 3
  backoff_factor: 1.5
  timeout: 30
  delay_between_requests: 1.0

network:
  proxies:
    - "http://127.0.0.1:8080"
    - "socks5://127.0.0.1:9050"
  user_agents:
    - "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    - "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

storage:
  sqlite_path: "./data/scrapeforge.db"
  evidence_path: "./evidence"
  data_path: "./data"

outputs:
  jsonl: true
  csv: true
  zip: true

logging:
  level: "INFO"
  file: "./logs/scrapeforge.log"
  json_format: true

security:
  detect_pii: true
  redact_pii: false
  legal_disclaimer: true
```

## 🎯 Usage

### Basic Commands

#### Scan a Website
```bash
# Basic scan
python -m scrapeforge scan --url https://example.com

# With custom concurrency and headless browser
python -m scrapeforge scan --url https://example.com --concurrency 3 --headless

# Limit number of pages
python -m scrapeforge scan --url https://example.com --max-pages 50
```

#### Fetch Single URL
```bash
# Regular HTTP fetch
python -m scrapeforge fetch --url https://example.com

# With headless browser for JS rendering
python -m scrapeforge fetch --url https://example.com --headless
```

#### Parse Stored HTML
```bash
# Parse HTML files from directory
python -m scrapeforge parse --input ./evidence/pages --output ./data
```

#### Export Data
```bash
# Export to JSON
python -m scrapeforge export --format json --output ./exports

# Export to CSV
python -m scrapeforge export --format csv --output ./exports

# Export to ZIP bundle
python -m scrapeforge export --format zip --output ./exports
```

#### Generate Evidence Bundle
```bash
# Create comprehensive evidence bundle
python -m scrapeforge evidence --output ./evidence_bundle
```

### Advanced Usage

#### Custom Configuration
```bash
# Use custom config file
python -m scrapeforge --config custom_config.yaml scan --url https://example.com
```

#### Verbose Logging
```bash
# Enable detailed logging
python -m scrapeforge --verbose scan --url https://example.com
```

## 🔌 Plugin System

ScrapeForge supports custom plugins for specialized data extraction. Plugins are automatically loaded from the `scrapeforge/plugins/` directory.

### Built-in Plugins
- **Contact Extractor**: Extracts emails, phone numbers, social media links
- **Link Extractor**: Finds and categorizes all links
- **Metadata Extractor**: Extracts HTML metadata and structured data
- **Security Analyzer**: Identifies security vulnerabilities and issues

### Creating Custom Plugins

Create a new file in `scrapeforge/plugins/` (e.g., `my_plugin.py`):

```python
from scrapeforge.core.parser import ParserPlugin

class MyCustomPlugin(ParserPlugin):
    def __init__(self):
        super().__init__("my_custom_plugin")
    
    def match(self, url: str, html_content: str) -> bool:
        # Return True if this plugin should be used
        return "example.com" in url
    
    def parse(self, html_content: str, url: str) -> dict:
        # Extract your custom data
        return {
            "custom_data": "extracted_value",
            "items": ["item1", "item2"]
        }
```

## 📊 Output Formats

### JSON Export
```json
{
  "url": "https://example.com/about",
  "status_code": 200,
  "fetch_time": "2025-01-23T14:30:00",
  "response_time_ms": 412,
  "hash": "sha256:abcd1234...",
  "html_path": "evidence/pages/about.html",
  "screenshot": "evidence/pages/about.png",
  "headers": {"content-type": "text/html"},
  "extracted": {
    "emails": ["info@example.com"],
    "phones": ["+91 9876543210"],
    "links": ["https://example.com/contact"]
  }
}
```

### Evidence Bundle
The evidence bundle includes:
- Raw HTML files with SHA256 hashes
- Screenshots (for headless browser captures)
- SQLite database with all extracted data
- Hash manifest for integrity verification
- Export data in JSON format

## 🗂️ Project Structure

```
scrapeforge/
├── cli.py              # CLI entrypoint and commands
├── config.yaml         # Configuration file
├── core/               # Core modules
│   ├── fetcher.py      # HTTP requests and retry logic
│   ├── browser.py      # Headless browser operations
│   ├── storage.py      # Database and evidence management
│   ├── parser.py       # HTML parsing and plugin system
│   ├── logger.py       # Structured logging
│   └── utils.py        # Utility functions
├── plugins/            # Custom parser plugins
│   ├── contact_extractor.py
│   └── security_analyzer.py
├── evidence/           # Stored HTML and screenshots
├── data/               # SQLite database and exports
└── logs/               # Log files
```

## 🔒 Security Features

- **Robots.txt compliance** checking before scraping
- **Rate limiting** to avoid overwhelming target servers
- **PII detection** and optional redaction
- **Security vulnerability analysis**
- **Hash verification** for evidence integrity
- **Comprehensive audit logging**

## 🧪 Testing

```bash
# Run tests
poetry run pytest

# Run with coverage
poetry run pytest --cov=scrapeforge
```

## 📝 Logging

ScrapeForge provides comprehensive logging in both human-readable and JSON formats:

- **Console output**: Real-time progress and status updates
- **File logging**: Detailed logs saved to `logs/scrapeforge.log`
- **Structured JSON**: Machine-readable log entries for analysis
- **Evidence tracking**: All file operations logged with hashes

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## ⚠️ Ethical Guidelines

When using ScrapeForge:

1. **Always respect robots.txt** and website terms of service
2. **Only scrape with permission** or for legitimate security research
3. **Use appropriate rate limiting** to avoid overwhelming servers
4. **Handle sensitive data responsibly** and in compliance with privacy laws
5. **Document your activities** for audit purposes

## 🆘 Support

For issues, questions, or contributions:
- Create an issue on GitHub
- Check the documentation
- Review the example configurations

---

**Remember: Use this tool responsibly and ethically. Always ensure you have proper authorization before scraping any website.**
