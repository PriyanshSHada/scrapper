"""
ScrapeForge GUI Application
Windows GUI interface for the ScrapeForge web scraping tool.
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import asyncio
import logging
from pathlib import Path
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

try:
    from scrapeforge.core.fetcher import Fetcher
    from scrapeforge.core.parser import Parser
    from scrapeforge.core.storage import StorageManager
    from scrapeforge.core.browser import BrowserManager
    from scrapeforge.core.logger import setup_logger
except ImportError:
    from core.fetcher import Fetcher
    from core.parser import Parser
    from core.storage import StorageManager
    from core.browser import BrowserManager
    from core.logger import setup_logger

class ScrapeForgeGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("ScrapeForge Ultra - Web Scraping & Intelligence Framework")
        self.root.geometry("900x700")
        self.root.resizable(True, True)

        # Initialize components with config
        config = {
            'general': {
                'concurrency': 2,
                'retry_attempts': 3,
                'backoff_factor': 2.0,
                'timeout': 30,
                'delay_between_requests': 1.0,
                'obey_robots': True,
                'headless': True
            },
            'network': {
                'proxies': [],
                'user_agents': ['ScrapeForge GUI/1.0']
            },
            'storage': {
                'data_path': './data',
                'evidence_path': './evidence',
                'sqlite_path': 'scrapeforge.db'
            },
            'security': {
                'detect_pii': False
            }
        }

        self.config = config
        self.storage = StorageManager(config)
        self.parser = Parser(config)
        self.browser = BrowserManager(config)
        self.scraper = None

        # Setup logging to GUI
        self.log_text = None
        self.logger = setup_logger()

        self.create_widgets()
        self.setup_layout()

    def create_widgets(self):
        """Create all GUI widgets."""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # URL input section
        url_frame = ttk.LabelFrame(main_frame, text="Target Configuration", padding="5")
        url_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Label(url_frame, text="URL:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.url_var = tk.StringVar(value="https://httpbin.org")
        url_entry = ttk.Entry(url_frame, textvariable=self.url_var, width=50)
        url_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))

        ttk.Label(url_frame, text="Concurrency:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.concurrency_var = tk.IntVar(value=2)
        ttk.Spinbox(url_frame, from_=1, to=10, textvariable=self.concurrency_var, width=5).grid(row=1, column=1, sticky=tk.W, pady=(5, 0))

        ttk.Label(url_frame, text="Max Pages:").grid(row=2, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.max_pages_var = tk.IntVar(value=5)
        ttk.Spinbox(url_frame, from_=1, to=100, textvariable=self.max_pages_var, width=5).grid(row=2, column=1, sticky=tk.W, pady=(5, 0))

        # Options section
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="5")
        options_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        self.respect_robots_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Respect robots.txt", variable=self.respect_robots_var).grid(row=0, column=0, sticky=tk.W)

        self.save_evidence_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Save evidence (HTML/screenshots)", variable=self.save_evidence_var).grid(row=0, column=1, sticky=tk.W)

        self.enable_plugins_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Enable plugins", variable=self.enable_plugins_var).grid(row=1, column=0, sticky=tk.W)

        # Action buttons
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=2, column=0, columnspan=2, pady=(0, 10))

        self.scan_button = ttk.Button(buttons_frame, text="Start Scan", command=self.start_scan)
        self.scan_button.grid(row=0, column=0, padx=(0, 10))

        self.stop_button = ttk.Button(buttons_frame, text="Stop", command=self.stop_scan, state=tk.DISABLED)
        self.stop_button.grid(row=0, column=1, padx=(0, 10))

        self.export_button = ttk.Button(buttons_frame, text="Export Results", command=self.export_results)
        self.export_button.grid(row=0, column=2, padx=(0, 10))

        self.clear_button = ttk.Button(buttons_frame, text="Clear Log", command=self.clear_log)
        self.clear_button.grid(row=0, column=3)

        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))

        # Status label
        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(main_frame, textvariable=self.status_var)
        status_label.grid(row=4, column=0, columnspan=2, sticky=tk.W)

        # Log output
        log_frame = ttk.LabelFrame(main_frame, text="Log Output", padding="5")
        log_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(10, 0))

        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(5, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        url_frame.columnconfigure(1, weight=1)

        # Setup logging handler for GUI
        self.setup_gui_logging()

    def setup_layout(self):
        """Configure the main window layout."""
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

    def setup_gui_logging(self):
        """Setup logging to output to GUI text widget."""
        class GUITextHandler(logging.Handler):
            def __init__(self, text_widget):
                super().__init__()
                self.text_widget = text_widget

            def emit(self, record):
                msg = self.format(record)
                self.text_widget.insert(tk.END, msg + '\n')
                self.text_widget.see(tk.END)

        gui_handler = GUITextHandler(self.log_text)
        gui_handler.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        gui_handler.setFormatter(formatter)

        logger = logging.getLogger()
        logger.addHandler(gui_handler)

    def start_scan(self):
        """Start the scanning process in a separate thread."""
        url = self.url_var.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a URL")
            return

        # Update UI
        self.scan_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.status_var.set("Scanning...")
        self.progress_var.set(0)

        # Start scan in thread
        self.scan_thread = threading.Thread(target=self.run_scan, args=(url,))
        self.scan_thread.daemon = True
        self.scan_thread.start()

    def run_scan(self, url):
        """Run the scan operation (called in separate thread)."""
        try:
            # Initialize scraper with config
            self.scraper = Fetcher(self.config, self.storage)

            # Run async scan
            asyncio.run(self.perform_scan(url))

            self.root.after(0, lambda: self.status_var.set("Scan completed"))
            self.root.after(0, lambda: self.progress_var.set(100))

        except Exception as e:
            logging.error(f"Scan failed: {e}")
            error_msg = str(e)
            self.root.after(0, lambda msg=error_msg: self.status_var.set(f"Scan failed: {msg}"))
        finally:
            self.root.after(0, lambda: self.scan_button.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.stop_button.config(state=tk.DISABLED))

    async def perform_scan(self, url):
        """Perform the actual scanning operation."""
        logging.info(f"Starting scan of {url}")

        # Initialize components
        # Note: StorageManager doesn't have an async initialize method
        await self.browser.initialize()

        # Perform scan
        results = []
        async with self.scraper:
            # Update config with GUI settings
            scan_config = self.config.copy()
            scan_config['general']['concurrency'] = self.concurrency_var.get()
            scan_config['general']['obey_robots'] = self.respect_robots_var.get()

            # Use the fetcher's scan_url method for proper crawling
            max_pages = self.max_pages_var.get()
            scan_results = await self.scraper.scan_url(url, max_pages, self.browser, self.parser)
            results.extend(scan_results)

            # Update progress
            self.root.after(0, lambda: self.progress_var.set(75))

            # Process results
            for i, page_data in enumerate(results):
                # Parse content if enabled
                if self.enable_plugins_var.get() and 'parsed_data' not in page_data:
                    try:
                        parsed_data = await self.parser.parse_html(page_data['content'], page_data['url'])
                        page_data['parsed_data'] = parsed_data
                    except Exception as e:
                        logging.warning(f"Failed to parse {page_data['url']}: {e}")

                # Save evidence if enabled
                if self.save_evidence_var.get():
                    try:
                        await self.storage.save_evidence(page_data)
                    except Exception as e:
                        logging.warning(f"Failed to save evidence for {page_data['url']}: {e}")

                # Update progress
                progress = 75 + (i + 1) / len(results) * 25
                self.root.after(0, lambda p=progress: self.progress_var.set(p))

        logging.info(f"Scan completed: {len(results)} pages processed")

    def stop_scan(self):
        """Stop the current scan operation."""
        if hasattr(self, 'scraper') and self.scraper:
            # In a full implementation, you'd need to implement cancellation
            logging.info("Stopping scan...")
            self.status_var.set("Stopping...")

    def export_results(self):
        """Export scan results to file."""
        # Ask user to choose export format
        export_format = self.choose_export_format()
        if not export_format:
            return

        # Ask user to choose folder
        folder_path = filedialog.askdirectory(title="Choose Export Folder")
        if not folder_path:
            return

        try:
            import asyncio
            import shutil
            import time
            from pathlib import Path

            # Export to temp location
            if export_format == 'json':
                asyncio.run(self.storage.export_to_json('./data/exports'))
                # Find the latest exported JSON file
                exports_dir = Path('./data/exports')
                json_files = list(exports_dir.glob('scrapeforge_export_*.json'))
                if json_files:
                    latest_file = max(json_files, key=lambda f: f.stat().st_mtime)
                    # Create filename with timestamp
                    timestamp = int(time.time())
                    filename = f"scrapeforge_results_{timestamp}.json"
                    destination = Path(folder_path) / filename
                    shutil.copy2(str(latest_file), str(destination))
                    messagebox.showinfo("Export", f"Results exported to {destination}")
                else:
                    messagebox.showerror("Export Error", "No data to export")
            elif export_format == 'csv':
                asyncio.run(self.storage.export_to_csv('./data/exports'))
                # Find the latest exported CSV file
                exports_dir = Path('./data/exports')
                csv_files = list(exports_dir.glob('scrapeforge_export_*.csv'))
                if csv_files:
                    latest_file = max(csv_files, key=lambda f: f.stat().st_mtime)
                    # Create filename with timestamp
                    timestamp = int(time.time())
                    filename = f"scrapeforge_results_{timestamp}.csv"
                    destination = Path(folder_path) / filename
                    shutil.copy2(str(latest_file), str(destination))
                    messagebox.showinfo("Export", f"Results exported to {destination}")
                else:
                    messagebox.showerror("Export Error", "No data to export")
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export: {e}")

    def choose_export_format(self):
        """Ask user to choose export format."""
        format_window = tk.Toplevel(self.root)
        format_window.title("Choose Export Format")
        format_window.geometry("300x150")
        format_window.resizable(False, False)

        ttk.Label(format_window, text="Choose export format:").pack(pady=10)

        format_var = tk.StringVar(value="json")

        format_frame = ttk.Frame(format_window)
        format_frame.pack(pady=5)

        ttk.Radiobutton(format_frame, text="JSON", variable=format_var, value="json").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(format_frame, text="CSV", variable=format_var, value="csv").pack(side=tk.LEFT, padx=10)

        result = [None]

        def on_ok():
            result[0] = format_var.get()
            format_window.destroy()

        def on_cancel():
            result[0] = None
            format_window.destroy()

        button_frame = ttk.Frame(format_window)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="OK", command=on_ok).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=on_cancel).pack(side=tk.LEFT, padx=5)

        # Center the window
        format_window.transient(self.root)
        format_window.grab_set()
        self.root.wait_window(format_window)

        return result[0]

    def clear_log(self):
        """Clear the log output."""
        self.log_text.delete(1.0, tk.END)

def main():
    """Main entry point for GUI application."""
    root = tk.Tk()
    app = ScrapeForgeGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
