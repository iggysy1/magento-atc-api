import requests
from bs4 import BeautifulSoup
import logging
import asyncio
import re
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse, parse_qs

logger = logging.getLogger(__name__)

class MagentoScraper:
    def __init__(self, timeout: int = 30, max_retries: int = 3):
        self.timeout = timeout
        self.max_retries = max_retries
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36'
        }

    async def scrape(self, url: str, qty: int = 1, custom_headers: Optional[Dict] = None) -> Dict[str, Any]:
        """Scrape single Magento product URL"""
        try:
            headers = {**self.headers, **(custom_headers or {})}
            html = await self._fetch_url(url, headers)
            
            if not html:
                return {
                    "success": False,
                    "error": "Failed to fetch URL",
                    "product_id": None,
                    "atc_url": None,
                    "payload": None
                }
            
            result = self._parse_html(html, url, qty)
            return result
            
        except Exception as e:
            logger.error(f"Scrape error for {url}: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "product_id": None,
                "atc_url": None,
                "payload": None
            }

    async def scrape_batch(self, urls: List[str], qty: int = 1, custom_headers: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Scrape multiple URLs concurrently"""
        tasks = [self.scrape(url, qty, custom_headers) for url in urls]
        results = await asyncio.gather(*tasks)
        return results

    async def _fetch_url(self, url: str, headers: Dict) -> Optional[str]:
        """Fetch URL with retries"""
        for attempt in range(self.max_retries):
            try:
                response = requests.get(url, headers=headers, timeout=self.timeout, allow_redirects=True)
                response.raise_for_status()
                return response.text
            except requests.exceptions.RequestException as e:
                if attempt == self.max_retries - 1:
                    logger.error(f"Failed to fetch {url} after {self.max_retries} attempts: {e}")
                    return None
                await asyncio.sleep(1)
        return None

    def _parse_html(self, html: str, url: str, qty: int) -> Dict[str, Any]:
        """Parse Magento product page HTML"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Find Add to Cart form
            form = soup.find('form', {'id': 'product_addtocart_form'})
            
            if not form:
                # Try alternative form selectors
                form = soup.find('form', {'class': re.compile(r'.*addtocart.*', re.I)})
            
            if not form:
                return {
                    "success": False,
                    "error": "Could not find Add-to-Cart form on page",
                    "product_id": None,
                    "atc_url": None,
                    "payload": None
                }
            
            # Extract ATC URL
            atc_url = form.get('action', '')
            
            # Extract product ID
            product_id = None
            product_input = form.find('input', {'name': 'product'})
            
            if product_input:
                product_id = product_input.get('value')
            
            # Fallback: extract from URL
            if not product_id:
                match = re.search(r'/product/(\d+)/', atc_url or url)
                if match:
                    product_id = match.group(1)
            
            if not product_id:
                return {
                    "success": False,
                    "error": "Could not extract product ID",
                    "product_id": None,
                    "atc_url": atc_url,
                    "payload": None
                }
            
            # Extract form key
            form_key = None
            form_key_input = form.find('input', {'name': 'form_key'})
            if form_key_input:
                form_key = form_key_input.get('value')
            
            # Extract configurable options
            configurable_options = self._extract_options(form)
            
            # Build payload
            payload = {
                "product": product_id,
                "qty": qty
            }
            
            if form_key:
                payload["form_key"] = form_key
            
            # Add other hidden inputs
            for hidden_input in form.find_all('input', {'type': 'hidden'}):
                name = hidden_input.get('name')
                value = hidden_input.get('value')
                if name and value and name not in payload:
                    payload[name] = value
            
            return {
                "success": True,
                "product_id": product_id,
                "atc_url": atc_url,
                "payload": payload,
                "configurable_options": configurable_options,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"Parse error: {str(e)}")
            return {
                "success": False,
                "error": f"Parse error: {str(e)}",
                "product_id": None,
                "atc_url": None,
                "payload": None
            }

    def _extract_options(self, form) -> Dict[str, Any]:
        """Extract configurable options (sizes, colors, etc.)"""
        options = {}
        
        # Find select elements (configurable options)
        for select in form.find_all('select'):
            name = select.get('name')
            if name:
                option_values = {}
                for option in select.find_all('option'):
                    opt_value = option.get('value')
                    opt_text = option.get_text(strip=True)
                    if opt_value and opt_text:
                        option_values[opt_value] = opt_text
                
                if option_values:
                    options[name] = option_values
        
        return options if options else None
