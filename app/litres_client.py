"""
Client for working with Litres API and website
"""
import logging
import re
from typing import Optional
from urllib.parse import quote_plus

import httpx

from .parser import (
    extract_initial_state,
    extract_search_data,
    parse_audiobooks_from_search,
)
from .models import BookMetadata, AuthorModel, SeriesModel

logger = logging.getLogger(__name__)

# Settings
LITRES_BASE_URL = "https://www.litres.ru"
LITRES_API_URL = "https://api.litres.ru"
DEFAULT_TIMEOUT = 30.0

# Headers to mimic browser
# Important: Do NOT include 'br' (brotli) in Accept-Encoding, as httpx without brotli library
# won't be able to decompress such content
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "max-age=0",
}


class LitresClient:
    """Client for working with Litres"""
    
    def __init__(self, timeout: float = DEFAULT_TIMEOUT):
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    async def get_client(self) -> httpx.AsyncClient:
        """Gets or creates HTTP client"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                headers=DEFAULT_HEADERS,
                follow_redirects=True,
            )
        return self._client
    
    async def close(self):
        """Closes HTTP client"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    async def search_audiobooks(
        self,
        query: str,
        author: Optional[str] = None,
        limit: int = 20,
    ) -> list[BookMetadata]:
        """
        Search for audiobooks on Litres by parsing the search page.
        
        Args:
            query: Search string (book title)
            author: Author name (optional)
            limit: Maximum number of results
            
        Returns:
            List of BookMetadata with found audiobooks
        """
        try:
            # Build search query
            search_query = query
            if author:
                search_query = f"{query} {author}"
            
            encoded_query = quote_plus(search_query)
            
            # Search URL with audiobook filter
            # type=4 - audiobooks in Litres
            search_url = f"{LITRES_BASE_URL}/search/?q={encoded_query}&type=4"
            
            logger.info(f"Search: {search_url}")
            
            client = await self.get_client()
            response = await client.get(search_url)
            response.raise_for_status()
            
            html = response.text
            
            # Extract initialState
            initial_state = extract_initial_state(html)
            if not initial_state:
                logger.warning("Failed to extract initialState")
                return []
            
            # Extract search data
            search_data = extract_search_data(initial_state)
            if not search_data:
                logger.warning("Failed to extract search data")
                return []
            
            # Parse audiobooks
            audiobooks = parse_audiobooks_from_search(search_data)
            
            # Convert to BookMetadata
            results = []
            for book in audiobooks[:limit]:
                metadata = await self._convert_to_metadata(book)
                if metadata:
                    results.append(metadata)
            
            return results
            
        except httpx.HTTPError as e:
            logger.error(f"HTTP error during search: {e}")
            return []
        except Exception as e:
            logger.error(f"Error during search: {e}")
            return []
    
    async def get_book_details(self, book_id: str) -> Optional[BookMetadata]:
        """
        Gets full book metadata via Litres API.
        
        Args:
            book_id: Book ID in Litres
            
        Returns:
            BookMetadata with full book information
        """
        try:
            api_url = f"{LITRES_API_URL}/foundation/api/arts/{book_id}"
            
            logger.info(f"Metadata request: {api_url}")
            
            client = await self.get_client()
            response = await client.get(api_url)
            response.raise_for_status()
            
            data = response.json()
            
            return self._parse_api_response(book_id, data)
            
        except httpx.HTTPError as e:
            logger.error(f"HTTP error getting metadata for book {book_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error getting metadata for book {book_id}: {e}")
            return None
    
    async def _convert_to_metadata(self, book: dict) -> Optional[BookMetadata]:
        """
        Converts search data to BookMetadata.
        Enriches with data from API if available.
        """
        try:
            book_id = book.get('id')
            if not book_id:
                return None
            
            # First try to get full data via API
            full_metadata = await self.get_book_details(book_id)
            if full_metadata:
                return full_metadata
            
            # If API unavailable, use search data
            authors = [AuthorModel(name=name) for name in book.get('authors', [])]
            
            # Series processing
            series_list = []
            for s in book.get('series', []):
                if isinstance(s, dict):
                    series_name = s.get('name', '') or s.get('title', '')
                    sequence = s.get('order') or s.get('sequence') or s.get('position')
                    if series_name:
                        series_list.append(SeriesModel(
                            series=series_name,
                            sequence=str(sequence) if sequence else None
                        ))
                elif isinstance(s, str):
                    series_list.append(SeriesModel(series=s))
            
            # Build cover URL
            cover_url = book.get('cover', '')
            if cover_url and not cover_url.startswith('http'):
                cover_url = f"{LITRES_BASE_URL}{cover_url}"
            
            return BookMetadata(
                id=str(book_id),
                title=book.get('title', ''),
                authors=authors,
                author=', '.join(book.get('authors', [])) if book.get('authors') else None,
                narrators=book.get('narrators', []),
                narrator=', '.join(book.get('narrators', [])) if book.get('narrators') else None,
                series=series_list,
                cover=cover_url or None,
                language="ru",
            )
            
        except Exception as e:
            logger.error(f"Error converting to BookMetadata: {e}")
            return None
    
    def _parse_api_response(self, book_id: str, data: dict) -> Optional[BookMetadata]:
        """
        Parses Litres API response and creates BookMetadata.
        Response structure: { status, error, payload: { data: { ... } } }
        """
        try:
            # Extract data from payload.data (new API structure)
            payload = data.get('payload', {})
            if isinstance(payload, dict) and 'data' in payload:
                payload = payload['data']
            if not payload:
                payload = data
            
            # Title
            title = payload.get('title', '') or payload.get('name', '')
            if not title:
                return None
            
            # Subtitle
            subtitle = payload.get('subtitle', '')
            
            # Authors
            authors = []
            author_names = []
            persons = payload.get('persons', [])
            for person in persons:
                role = person.get('role', '')
                # role='author' or numeric code 1
                if role in ['author', 'writer', 1, '1'] or person.get('is_author'):
                    name = person.get('full_name', '') or person.get('name', '')
                    if name:
                        authors.append(AuthorModel(name=name))
                        author_names.append(name)
            
            # Narrators
            narrators = []
            for person in persons:
                role = person.get('role', '')
                if role in ['reader', 'narrator', 3, '3'] or person.get('is_reader'):
                    name = person.get('full_name', '') or person.get('name', '')
                    if name:
                        narrators.append(name)
            
            # Series
            series_list = []
            sequences = payload.get('sequences', []) or payload.get('series', [])
            for seq in sequences:
                if isinstance(seq, dict):
                    series_name = seq.get('name', '') or seq.get('title', '')
                    order = seq.get('order') or seq.get('position') or seq.get('sequence')
                    if series_name:
                        series_list.append(SeriesModel(
                            series=series_name,
                            sequence=str(order) if order else None
                        ))
            
            # Genres/tags
            genres = []
            tags = payload.get('tags', []) or payload.get('genres', [])
            for tag in tags:
                if isinstance(tag, dict):
                    tag_name = tag.get('name', '') or tag.get('title', '')
                    if tag_name:
                        genres.append(tag_name)
                elif isinstance(tag, str):
                    genres.append(tag)
            
            # Description
            description = payload.get('annotation', '') or payload.get('description', '')
            # Clean HTML tags
            if description:
                description = re.sub(r'<[^>]+>', '', description)
                description = description.strip()
            
            # Publisher
            publisher = payload.get('publisher', {})
            if isinstance(publisher, dict):
                publisher = publisher.get('name', '')
            
            # Publication year
            published_year = None
            date_written = payload.get('date_written_at') or payload.get('year')
            if date_written:
                # Extract year from date
                year_match = re.search(r'\d{4}', str(date_written))
                if year_match:
                    published_year = year_match.group()
            
            # ISBN
            isbn = payload.get('isbn', '')
            
            # Cover
            cover_url = None
            # New API uses cover_url directly
            cover_url = payload.get('cover_url', '')
            if not cover_url:
                # Old format with nested cover object
                cover = payload.get('cover', {})
                if isinstance(cover, dict):
                    cover_url = cover.get('url', '') or cover.get('file_url', '')
                elif isinstance(cover, str):
                    cover_url = cover
            
            # Build full cover URL
            if cover_url:
                if not cover_url.startswith('http'):
                    # Litres uses different CDNs for covers
                    if cover_url.startswith('/'):
                        cover_url = f"https://www.litres.ru{cover_url}"
                    else:
                        cover_url = f"https://www.litres.ru/{cover_url}"
            
            return BookMetadata(
                id=str(book_id),
                title=title,
                subtitle=subtitle or None,
                authors=authors,
                author=', '.join(author_names) if author_names else None,
                narrators=narrators,
                narrator=', '.join(narrators) if narrators else None,
                series=series_list,
                genres=genres,
                publishedYear=published_year,
                publisher=publisher or None,
                description=description or None,
                isbn=isbn or None,
                language="ru",
                cover=cover_url,
            )
            
        except Exception as e:
            logger.error(f"Error parsing API response: {e}")
            return None


# Global client instance
_client: Optional[LitresClient] = None


def get_litres_client() -> LitresClient:
    """Gets global Litres client instance"""
    global _client
    if _client is None:
        _client = LitresClient()
    return _client
