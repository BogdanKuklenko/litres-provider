"""
Litres Metadata Provider for Audiobookshelf

Custom metadata provider that fetches audiobook information
from Litres.ru website.

API conforms to Audiobookshelf Custom Metadata Provider specification.
"""
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import re

from .models import BookMetadata, SearchResponse, BookResponse
from .litres_client import get_litres_client, LitresClient


class NormalizePathMiddleware(BaseHTTPMiddleware):
    """Middleware to normalize paths (removes double slashes)"""
    
    async def dispatch(self, request: Request, call_next):
        # Normalize path: remove multiple slashes
        path = request.scope["path"]
        normalized_path = re.sub(r'/+', '/', path)
        if normalized_path != path:
            request.scope["path"] = normalized_path
        return await call_next(request)

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management"""
    logger.info("Starting Litres Metadata Provider")
    yield
    # Close client on shutdown
    client = get_litres_client()
    await client.close()
    logger.info("Litres Metadata Provider stopped")


# Create FastAPI application
app = FastAPI(
    title="Litres Metadata Provider",
    description="Custom metadata provider for Audiobookshelf, fetching data from Litres.ru",
    version="1.0.0",
    lifespan=lifespan,
)

# Middleware for path normalization (must be first)
app.add_middleware(NormalizePathMiddleware)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint - provider information"""
    return {
        "name": "Litres Metadata Provider",
        "version": "1.0.0",
        "description": "Metadata provider for Russian audiobooks from Litres.ru",
        "endpoints": {
            "search": "/search?query=<title>&author=<author>",
            "book": "/book/{id}",
            "health": "/health",
        }
    }


@app.get("/health")
async def health_check():
    """Service health check"""
    return {"status": "healthy"}


@app.get("/search", response_model=SearchResponse)
async def search_books(
    query: Optional[str] = Query(None, description="Search query (book title)"),
    author: Optional[str] = Query(None, description="Author name"),
    title: Optional[str] = Query(None, description="Book title (alternative to query)"),
    mediaType: Optional[str] = Query(None, description="Media type (book, podcast)"),
):
    """
    Search for audiobooks on Litres.
    
    Conforms to Audiobookshelf Custom Metadata Provider specification.
    
    Parameters:
    - query: Search string (usually book title)
    - author: Author name (optional)
    - title: Alternative parameter for book title
    - mediaType: Media type (ignored, always searching audiobooks)
    
    Returns:
    - matches: List of found audiobooks with metadata
    """
    # Use title if query is empty
    search_query = query or title
    if not search_query:
        raise HTTPException(status_code=400, detail="Query parameter is required")
    
    logger.info(f"Search: query='{search_query}', author='{author}', mediaType='{mediaType}'")
    
    try:
        client = get_litres_client()
        results = await client.search_audiobooks(
            query=search_query,
            author=author,
            limit=20,
        )
        
        logger.info(f"Found {len(results)} results")
        
        return SearchResponse(matches=results)
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=f"Search error: {str(e)}")


@app.get("/book/{book_id}", response_model=BookResponse)
async def get_book(book_id: str):
    """
    Get detailed book information by ID.
    
    Parameters:
    - book_id: Book ID in Litres
    
    Returns:
    - Full book metadata
    """
    logger.info(f"Book request: id={book_id}")
    
    try:
        client = get_litres_client()
        book = await client.get_book_details(book_id)
        
        if not book:
            raise HTTPException(status_code=404, detail=f"Book with ID {book_id} not found")
        
        return BookResponse(
            id=book.id,
            title=book.title,
            subtitle=book.subtitle,
            author=book.author,
            authors=book.authors,
            narrator=book.narrator,
            narrators=book.narrators,
            series=book.series,
            genres=book.genres,
            publishedYear=book.publishedYear,
            publishedDate=book.publishedDate,
            publisher=book.publisher,
            description=book.description,
            isbn=book.isbn,
            asin=book.asin,
            language=book.language,
            explicit=book.explicit,
            cover=book.cover,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting book: {e}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# Error handling
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
