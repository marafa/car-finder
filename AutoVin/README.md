# AutoVin - Free VIN Decoder

## Overview
AutoVin is a free, open-source Vehicle Identification Number (VIN) decoder that uses the official NHTSA (National Highway Traffic Safety Administration) vPIC API to decode vehicle information.

## ✨ Features
- **Decode VIN numbers** using the official NHTSA API (free, no API key required)
- **Display vehicle details**: Make, Model, Year, Trim, Body Class, Engine, Fuel Type, Plant Country, Drive Type
- **Risk flag detection**: Salvage title, Flood damage, Lien history, VIN format validation
- **Responsive design**: Works on mobile phones, tablets, and desktops
- **Clean UI**: Modern dark theme with clear visual hierarchy

## 🚀 How to Use
1. Visit: `https://yourusername.github.io/AutoVin/`
2. Enter a 17-character VIN in the input field
3. Click "Check VIN" button
4. View decoded vehicle information and any risk flags

## 🔧 Technical Details
- **API**: [NHTSA vPIC API](https://vpic.nhtsa.dot.gov/api/) - completely free
- **No backend required** - all processing happens in the browser
- **Vanilla JavaScript** - no frameworks or dependencies
- **Responsive**: Mobile-first design

## 🛠️ Development
```bash
# Open index.html in your browser - no build step required
open index.html

# Or run a local server:
npx serve index.html
```

## 📊 Data Fields Decoded
The following fields are retrieved from the NHTSA API:
- **Make** - Vehicle manufacturer
- **Model** - Vehicle model
- **Year** - Model year
- **Trim** - Trim level
- **Series** - Series/line
- **Body Class** - Vehicle body type
- **Engine** - Engine type/details
- **Fuel Type** - Fuel type
- **Plant Country** - Manufacturing country
- **Plant State** - Manufacturing state
- **Drive Type** - FWD/RWD/AWD/4WD

## ⚠️ Risk Flags Detected
AutoVin checks for these common issues:
- **Salvage/Rebuilt Title** - Indicates previous total loss
- **Flood Damage** - Water damage history
- **Lien History** - Outstanding financial interests
- **VIN Format** - 17-character validation

## 📦 Deployment to GitHub Pages
1. Create a new repo on GitHub: `AutoVin`
2. Push these files:
   - `index.html`
   - `README.md`
3. Enable GitHub Pages:
   - Settings → Pages
   - Branch: `main` / Folder: `/ (root)`
4. Site URL: `https://yourusername.github.io/AutoVin/`

## 🔗 Integration with Car Finder
In the Car Finder app, add this link to the navigation:
```html
<a href="https://yourusername.github.io/AutoVin/" target="_blank" class="nav-link">AutoVin</a>
```

## 📜 License
This project is open source. Feel free to fork and modify.

## 🙏 Credits
- Data provided by NHTSA vPIC API
- Built with HTML5, CSS3, and vanilla JavaScript
- Inspired by the need for accessible vehicle history checking