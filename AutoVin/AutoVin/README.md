# AutoVin - Free VIN Decoder

## Overview
AutoVin is a free Vehicle Identification Number (VIN) decoder that uses the official NHTSA (National Highway Traffic Safety Administration) API to decode vehicle information.

## Features
- Decode VIN numbers using the official NHTSA vPIC API
- Display vehicle make, model, year, trim, and body class
- Show engine type and plant country
- Identify potential risk flags (salvage, flood, lien history)
- Responsive design - works on mobile and desktop

## How to Use
1. Enter a 17-character VIN in the input field
2. Click "Check VIN" button
3. View decoded vehicle information and any risk flags

## API Usage
This project uses the [NHTSA vPIC API](https://vpic.nhtsa.dot.gov/api/) which is free and doesn't require an API key.

The main endpoint used:
```
https://vpic.nhtsa.dot.gov/api/vehicles/decodevinvalues/{VIN}?format=json
```

## Development
```bash
# Open index.html in your browser
# No build step required - pure HTML/JS
```

## License
This project is open source. Feel free to fork and modify.

## Credits
- Data provided by NHTSA vPIC API
- Built with HTML, CSS, and vanilla JavaScript