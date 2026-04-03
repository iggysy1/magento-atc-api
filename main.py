from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl
from typing import List, Optional, Dict, Any
import logging
from scraper import MagentoScraper
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="Magento Add-to-Cart API",
    description="Python API for scraping Magento Add-to-Cart data",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize scraper
scraper = MagentoScraper(
    timeout=int(os.getenv("TIMEOUT", 30)),
    max_retries=int(os.getenv("MAX_RETRIES", 3))
)

# Request/Response Models
class ScrapeRequest(BaseModel):
    url: HttpUrl
    qty: int = 1
    headers: Optional[Dict[str, str]] = None

class ScrapeResponse(BaseModel):
    success: bool
    product_id: Optional[str] = None
    atc_url: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    configurable_options: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class BatchRequest(BaseModel):
    urls: List[HttpUrl]
    qty: int = 1
    headers: Optional[Dict[str, str]] = None

class StatusResponse(BaseModel):
    status: str
    version: str

# Endpoints
@app.get("/api/atc/status", response_model=StatusResponse)
async def status():
    """Health check endpoint"""
    return {
        "status": "online",
        "version": "1.0.0"
    }

@app.post("/api/atc/scrape", response_model=ScrapeResponse)
async def scrape_single(request: ScrapeRequest):
    """Scrape single Magento product URL"""
    try:
        result = await scraper.scrape(str(request.url), request.qty, request.headers)
        return result
    except Exception as e:
        logger.error(f"Scrape error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/atc/batch", response_model=List[ScrapeResponse])
async def scrape_batch(request: BatchRequest):
    """Scrape multiple Magento product URLs"""
    try:
        results = await scraper.scrape_batch(
            [str(url) for url in request.urls],
            request.qty,
            request.headers
        )
        return results
    except Exception as e:
        logger.error(f"Batch scrape error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/")
async def root():
    """API documentation redirect"""
    return {"message": "Visit /docs for API documentation"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
