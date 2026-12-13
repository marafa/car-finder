# Car Finder - Agent Guide

## Project Overview
Car Finder is a local Flask web app that searches for used SUVs against user-defined criteria, ranks them by brand preference, flags risks, and provides listing analysis and VIN checking.

## Running the App
```bash
cd car-finder
python3 -m venv .venv && source .venv/bin/activate    # optional
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 (or LAN IP).

## Environment Configuration
The app uses the Auto.dev API for live search. API key can be provided in three ways (in priority order):

1. **Environment variable**: `AUTODEV_API_KEY=your_key`
2. **`.env` file**: Create `.env` with `AUTODEV_API_KEY=your_key`
3. **SQLite database**: Saved via the UI (stored in `data/cars.db`)

## API Endpoints
- `GET /` - Serve the main UI
- `GET /api/config` - Get default criteria and provider
- `POST /api/search` - Search for listings
- `POST /api/analyze` - Analyze pasted listing text
- `POST /api/vin` - Validate VIN
- `POST /api/carfax` - Salvage/title check
- `GET /api/usage` - Get API call usage
- `GET /api/shortlist` - Get saved shortlist
- `POST /api/shortlist` - Add to shortlist
- `GET /api/hidden` - Get hidden listings
- `POST /api/hidden` - Add to hidden list
- `DELETE /api/hidden/:id` - Remove from hidden list

## Key Files
- `app.py` - Main Flask application
- `providers.py` - Auto.dev and demo data providers
- `scoring.py` - Listing scoring and analysis
- `test_core.py` - Test suite
- `data/cars.db` - SQLite database for settings, shortlist, and hidden listings
- `.env` - API key (created separately, not committed to git)
- `static/index.html` - Frontend UI

## Adding New Features
1. Add API routes in `app.py`
2. Add provider logic in `providers.py` (for Auto.dev searches)
3. Add scoring logic in `scoring.py` (for listing evaluation)
4. Add UI updates in `static/index.html`
5. Add tests in `test_core.py`

## Testing
Run the existing test suite:
```bash
python test_core.py
```