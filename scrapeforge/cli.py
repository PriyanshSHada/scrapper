"""
ScrapeForge CLI - Command Line Interface
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import click
import yaml
from click import Context

from scrapeforge.core.logger import setup_logger
from scrapeforge.core.storage import StorageManager
from scrapeforge.core.fetcher import Fetcher
from scrapeforge.core.browser import BrowserManager
from scrapeforge.core.parser import Parser
from scrapeforge.core.utils import load_config


@click.group()
@click.option('--config', '-c', type=click.Path(exists=True), default='config.yaml',
              help='Path to configuration file')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.pass_context
def cli(ctx: Context, config: str, verbose: bool):
    """ScrapeForge - Advanced Command-Line Web Scraping Tool for Cybersecurity and Digital Forensics"""
    ctx.ensure_object(dict)
    
    # Load configuration
    try:
        ctx.obj['config'] = load_config(config)
    except Exception as e:
        click.echo(f"Error loading config: {e}", err=True)
        sys.exit(1)
    
    # Setup logging
    log_level = "DEBUG" if verbose else ctx.obj['config']['logging']['level']
    ctx.obj['logger'] = setup_logger(log_level)
    
    # Show legal disclaimer on first run
    if ctx.obj['config']['security']['legal_disclaimer']:
        click.echo("""
⚠️  LEGAL DISCLAIMER ⚠️
This tool is intended for:
- Cybersecurity research
- Forensic data collection  
- Authorized penetration testing

Do not use it to scrape sites without permission or to bypass security measures.
By using this tool, you agree to use it ethically and legally.
        """)


@cli.command()
@click.option('--url', '-u', required=True, help='URL to scan')
@click.option('--concurrency', '-c', default=5, help='Number of concurrent requests')
@click.option('--headless', is_flag=True, help='Use headless browser for JS rendering')
@click.option('--output', '-o', default='./data', help='Output directory')
@click.option('--max-pages', default=100, help='Maximum pages to scrape')
@click.pass_context
def scan(ctx: Context, url: str, concurrency: int, headless: bool, output: str, max_pages: int):
    """Scan a website and extract data"""
    logger = ctx.obj['logger']
    config = ctx.obj['config']
    
    # Update config with CLI options
    config['general']['concurrency'] = concurrency
    config['general']['headless'] = headless
    config['storage']['data_path'] = output
    
    logger.info(f"Starting scan of {url} with concurrency {concurrency}")
    
    async def run_scan():
        try:
            # Initialize components
            storage = StorageManager(config)
            fetcher = Fetcher(config, storage)
            browser = BrowserManager(config) if headless else None
            parser = Parser(config)
            
            # Start scanning
            await fetcher.scan_url(url, max_pages=max_pages, browser=browser, parser=parser)
            
            logger.info("Scan completed successfully")
            click.echo(f"✅ Scan completed! Results saved to {output}")
            
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            click.echo(f"❌ Scan failed: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(run_scan())


@cli.command()
@click.option('--url', '-u', required=True, help='URL to fetch')
@click.option('--headless', is_flag=True, help='Use headless browser for JS rendering')
@click.option('--output', '-o', default='./data', help='Output directory')
@click.pass_context
def fetch(ctx: Context, url: str, headless: bool, output: str):
    """Fetch a single URL"""
    logger = ctx.obj['logger']
    config = ctx.obj['config']
    
    config['general']['headless'] = headless
    config['storage']['data_path'] = output
    
    logger.info(f"Fetching single URL: {url}")
    
    async def run_fetch():
        try:
            storage = StorageManager(config)
            fetcher = Fetcher(config, storage)
            browser = BrowserManager(config) if headless else None
            parser = Parser(config)
            
            result = await fetcher.fetch_single_url(url, browser=browser, parser=parser)
            
            if result:
                logger.info("Fetch completed successfully")
                click.echo(f"✅ Fetch completed! Results saved to {output}")
            else:
                logger.error("Fetch failed")
                click.echo("❌ Fetch failed", err=True)
                sys.exit(1)
                
        except Exception as e:
            logger.error(f"Fetch failed: {e}")
            click.echo(f"❌ Fetch failed: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(run_fetch())


@cli.command()
@click.option('--input', '-i', required=True, help='Input directory with HTML files')
@click.option('--output', '-o', default='./data', help='Output directory')
@click.pass_context
def parse(ctx: Context, input: str, output: str):
    """Parse stored HTML files and extract data"""
    logger = ctx.obj['logger']
    config = ctx.obj['config']
    
    config['storage']['data_path'] = output
    
    logger.info(f"Parsing HTML files from {input}")
    
    async def run_parse():
        try:
            storage = StorageManager(config)
            parser = Parser(config)
            
            # Parse HTML files
            results = await parser.parse_html_directory(input)
            
            # Save results
            for result in results:
                await storage.save_parsed_data(result)
            
            logger.info("Parse completed successfully")
            click.echo(f"✅ Parse completed! Results saved to {output}")
            
        except Exception as e:
            logger.error(f"Parse failed: {e}")
            click.echo(f"❌ Parse failed: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(run_parse())


@cli.command()
@click.option('--format', '-f', type=click.Choice(['json', 'csv', 'zip']), 
              default='json', help='Export format')
@click.option('--output', '-o', default='./exports', help='Output directory')
@click.pass_context
def export(ctx: Context, format: str, output: str):
    """Export scraped data in various formats"""
    logger = ctx.obj['logger']
    config = ctx.obj['config']
    
    logger.info(f"Exporting data in {format} format to {output}")
    
    async def run_export():
        try:
            storage = StorageManager(config)
            
            if format == 'json':
                await storage.export_to_json(output)
            elif format == 'csv':
                await storage.export_to_csv(output)
            elif format == 'zip':
                await storage.export_to_zip(output)
            
            logger.info("Export completed successfully")
            click.echo(f"✅ Export completed! Files saved to {output}")
            
        except Exception as e:
            logger.error(f"Export failed: {e}")
            click.echo(f"❌ Export failed: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(run_export())


@cli.command()
@click.option('--output', '-o', default='./evidence', help='Output directory')
@click.pass_context
def evidence(ctx: Context, output: str):
    """Generate evidence bundle with hash manifest"""
    logger = ctx.obj['logger']
    config = ctx.obj['config']
    
    logger.info(f"Generating evidence bundle to {output}")
    
    async def run_evidence():
        try:
            storage = StorageManager(config)
            await storage.generate_evidence_bundle(output)
            
            logger.info("Evidence bundle generated successfully")
            click.echo(f"✅ Evidence bundle generated! Files saved to {output}")
            
        except Exception as e:
            logger.error(f"Evidence generation failed: {e}")
            click.echo(f"❌ Evidence generation failed: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(run_evidence())


def main():
    """Main entry point"""
    cli()


if __name__ == '__main__':
    main()
