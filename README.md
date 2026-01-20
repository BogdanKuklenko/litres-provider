# Litres Metadata Provider for Audiobookshelf

Custom metadata provider for [Audiobookshelf](https://github.com/advplyr/audiobookshelf) that fetches audiobook information from [Litres.ru](https://www.litres.ru) - the largest Russian audiobook platform.

## Features

- Search audiobooks by title and author
- Fetch full metadata: title, author, narrator, series, genres, description, cover image
- Works by parsing the public Litres search page
- Enriches data using Litres public API
- Compatible with Audiobookshelf Custom Metadata Provider specification

## Quick Start

### Using Docker Compose

1. Clone the repository:
```bash
git clone https://github.com/YOUR_USERNAME/litres-provider.git
cd litres-provider
```

2. Start the service:
```bash
docker-compose up -d --build
```

The provider will be available at `http://localhost:8000`.

### Standalone (for development)

```bash
cd litres-provider
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Configuration in Audiobookshelf

1. Open Audiobookshelf web interface
2. Go to **Settings** → **Item Metadata Utils** → **Custom Metadata Providers**
3. Click **Add Custom Metadata Provider**
4. Fill in the fields:
   - **Name**: `Литрес` (or any name you prefer)
   - **URL**: `http://litres-provider:8000` (if using Docker Compose with Audiobookshelf) or `http://localhost:8000` (if running standalone)
   - **Authorization**: leave empty
5. Click **Submit**

Now when searching for book metadata, you can select "Литрес" as the source.

## Docker Compose with Audiobookshelf

If you want to run both Audiobookshelf and Litres Provider together:

```yaml
services:
  audiobookshelf:
    image: ghcr.io/advplyr/audiobookshelf:latest
    container_name: audiobookshelf
    restart: unless-stopped
    ports:
      - "13378:80"
    volumes:
      - ./audiobooks:/audiobooks
      - ./config:/config
      - ./metadata:/metadata

  litres-provider:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: litres-provider
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      TZ: "Europe/Moscow"
    healthcheck:
      test: ["CMD", "python", "-c", "import httpx; httpx.get('http://localhost:8000/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s
```

## API Endpoints

### `GET /search`

Search for audiobooks.

**Parameters:**
- `query` (required) - search query (book title)
- `author` (optional) - author name
- `title` (optional) - alternative parameter for book title

**Example:**
```
GET /search?query=Извлечение+троих&author=Стивен+Кинг
```

**Response:**
```json
{
  "matches": [
    {
      "id": "40946325",
      "title": "Извлечение троих",
      "author": "Стивен Кинг",
      "authors": [{"name": "Стивен Кинг"}],
      "narrators": ["Александр Чернов"],
      "series": [{"series": "Тёмная Башня", "sequence": "2"}],
      "genres": ["Фантастика", "Ужасы"],
      "description": "...",
      "cover": "https://...",
      "language": "ru"
    }
  ]
}
```

### `GET /book/{id}`

Get detailed book information.

**Example:**
```
GET /book/40946325
```

### `GET /health`

Health check endpoint.

## Project Structure

```
litres-provider/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application
│   ├── models.py         # Pydantic models
│   ├── litres_client.py  # Litres client
│   └── parser.py         # HTML parser
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## How It Works

1. Audiobookshelf sends a request with book title and author
2. Provider builds Litres search URL: `https://www.litres.ru/search/?q=...&type=4`
3. HTML search page is fetched and parsed
4. `initialState` object with search data is extracted from HTML
5. Results are parsed and filtered for audiobooks only
6. For each book, full metadata is requested via API: `https://api.litres.ru/foundation/api/arts/{id}`
7. Data is returned in Audiobookshelf-compatible format

## Limitations

- Provider only works with Russian-language books on Litres
- Some books may not be found if they are unavailable on the website
- Litres API may change, which would require parser updates

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Related Projects

- [Audiobookshelf](https://github.com/advplyr/audiobookshelf) - Self-hosted audiobook and podcast server
- [Audiobookshelf Custom Metadata Provider Specification](https://github.com/advplyr/audiobookshelf/blob/master/custom-metadata-provider-specification.yaml)
