"""
Litres search page parser
Extracts data from __NEXT_DATA__ and parses book information
"""
import json
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def extract_next_data(html: str) -> Optional[dict]:
    """
    Extracts __NEXT_DATA__ object from Litres HTML page.
    Litres uses Next.js, data is stored in script tag with id="__NEXT_DATA__".
    """
    try:
        # Patterns to find __NEXT_DATA__
        patterns = [
            r'<script\s+id="__NEXT_DATA__"\s+type="application/json">(.*?)</script>',
            r"<script\s+id='__NEXT_DATA__'\s+type='application/json'>(.*?)</script>",
            r'<script[^>]+id=["\']?__NEXT_DATA__["\']?[^>]*>(.*?)</script>',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, html, re.DOTALL | re.IGNORECASE)
            if match:
                json_str = match.group(1).strip()
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse __NEXT_DATA__ JSON: {e}")
                    continue
        
        logger.warning("__NEXT_DATA__ not found in HTML")
        return None
        
    except Exception as e:
        logger.error(f"Error extracting __NEXT_DATA__: {e}")
        return None


def extract_initial_state(html: str) -> Optional[dict]:
    """
    Extracts initialState from Litres HTML page.
    In the new site version, data is in __NEXT_DATA__ -> props -> pageProps -> initialState.
    """
    try:
        next_data = extract_next_data(html)
        if not next_data:
            return None
        
        # Path: props -> pageProps -> initialState
        props = next_data.get('props', {})
        page_props = props.get('pageProps', {})
        initial_state_str = page_props.get('initialState', '')
        
        if not initial_state_str:
            logger.warning("initialState not found in pageProps")
            return None
        
        # initialState is a JSON string, need to parse it
        if isinstance(initial_state_str, str):
            try:
                return json.loads(initial_state_str)
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse initialState JSON: {e}")
                return None
        elif isinstance(initial_state_str, dict):
            return initial_state_str
        
        return None
        
    except Exception as e:
        logger.error(f"Error extracting initialState: {e}")
        return None


def extract_search_data(initial_state: dict) -> Optional[list]:
    """
    Extracts search data (getSearchData) from initialState.
    Data is in rtkqApi -> queries -> key with 'getSearchData' -> data -> data
    """
    try:
        rtkq_api = initial_state.get('rtkqApi', {})
        queries = rtkq_api.get('queries', {})
        
        # Find key containing getSearchData
        for key, value in queries.items():
            if 'getSearchData' in key:
                data = value.get('data', {})
                # data may contain: data, extra, facets, fast_facets
                search_results = data.get('data', [])
                if search_results:
                    logger.info(f"Found {len(search_results)} search results")
                    return search_results
        
        logger.warning("getSearchData not found in queries")
        return None
        
    except Exception as e:
        logger.error(f"Error extracting search data: {e}")
        return None


def parse_audiobooks_from_search(search_data: list) -> list[dict]:
    """
    Extracts list of audiobooks from search data.
    Each item has structure: { type: 'audiobook', instance: {...} }
    """
    audiobooks = []
    
    if not search_data:
        return []
    
    try:
        for item in search_data:
            if not isinstance(item, dict):
                continue
            
            item_type = item.get('type', '')
            instance = item.get('instance', {})
            
            # Check type - we're only interested in audiobooks
            is_audiobook = item_type == 'audiobook' or 'audio' in str(item_type).lower()
            
            if is_audiobook and instance:
                book_info = extract_book_info_from_instance(instance)
                if book_info and book_info.get('id'):
                    audiobooks.append(book_info)
        
        logger.info(f"Found {len(audiobooks)} audiobooks from {len(search_data)} results")
        return audiobooks
        
    except Exception as e:
        logger.error(f"Error parsing audiobooks: {e}")
        return []


def extract_book_info_from_instance(instance: dict) -> Optional[dict]:
    """
    Extracts book information from instance object.
    Instance fields: id, uuid, cover_url, url, title, cover_ratio, is_draft, art_type, prices, etc.
    """
    try:
        book_id = instance.get('id')
        if not book_id:
            return None
        
        book_info = {
            'id': str(book_id),
            'title': instance.get('title', ''),
            'url': instance.get('url', ''),
            'cover': instance.get('cover_url', ''),
            'art_type': instance.get('art_type', ''),
            'uuid': instance.get('uuid', ''),
        }
        
        # Authors and narrators are usually not included in search instance,
        # they need to be fetched via API by ID
        book_info['authors'] = []
        book_info['narrators'] = []
        book_info['series'] = []
        
        return book_info
        
    except Exception as e:
        logger.error(f"Error extracting info from instance: {e}")
        return None


# For backwards compatibility - old functions
def extract_book_info(item: dict) -> Optional[dict]:
    """
    Extracts book information from search result item.
    Supports both old format and new format with instance.
    """
    # If instance exists - use new format
    if 'instance' in item:
        return extract_book_info_from_instance(item.get('instance', {}))
    
    # Old format
    try:
        book_id = item.get('id') or item.get('art_id') or item.get('hub_id')
        if not book_id:
            return None
        
        book_info = {
            'id': str(book_id),
            'title': item.get('title', '') or item.get('name', ''),
            'url': item.get('url', ''),
            'type': item.get('type', ''),
        }
        
        # Authors
        authors = []
        persons = item.get('persons', []) or item.get('authors', [])
        if isinstance(persons, list):
            for person in persons:
                if isinstance(person, dict):
                    role = person.get('role', '') or person.get('type', '')
                    if role in ['author', 'writer', '1', 1] or not role:
                        name = person.get('full_name') or person.get('name', '')
                        if name:
                            authors.append(name)
        book_info['authors'] = authors
        
        # Narrators
        narrators = []
        if isinstance(persons, list):
            for person in persons:
                if isinstance(person, dict):
                    role = person.get('role', '') or person.get('type', '')
                    if role in ['reader', 'narrator', '3', 3]:
                        name = person.get('full_name') or person.get('name', '')
                        if name:
                            narrators.append(name)
        book_info['narrators'] = narrators
        
        # Cover
        cover = item.get('cover', '') or item.get('cover_url', '')
        if isinstance(cover, dict):
            cover = cover.get('url', '') or cover.get('file_url', '')
        book_info['cover'] = cover
        
        # Series
        series = item.get('series', []) or item.get('sequences', [])
        book_info['series'] = series
        
        return book_info
        
    except Exception as e:
        logger.error(f"Error extracting book info: {e}")
        return None
