# POV — Place of Views

**POV (Place of Views)** is a Python + Streamlit ticket booking web application that aggregates **live cinema, stadium, live event, and activity listings**, maps every seat and stadium zone into interactive **3D WebGL Scenes (Three.js)**, and lets you preview the exact **eye-level Point of View (POV)** from any seat before confirming your booking.

---

## Key Features

### 1. Live Multi-Source Box Office & Events Aggregation
- **All Indian Cities & Locations**: Live city catalog with quick-pick popular cities (Coimbatore, Chennai, Bengaluru, Mumbai, Hyderabad, Delhi-NCR, Kochi, Pune, Kolkata, Madurai, Salem, Tiruchirappalli) plus search across 2,000+ Indian regions.
- **5 Interactive Live Categories**:
  - **🎬 Movies**: Real-time city movie releases merged across live box-office feeds with posters, banners, genres, languages, durations, censor ratings, synopses, and official YouTube trailers.
  - **🏟️ Sports & Stadiums**: Live stadium matches in an interactive daylight 3D stadium with tiered concrete bowls, per-seat bucket chair selection, steel overhead roof trusses, scoreboards, and synchronized aerial stand maps.
  - **🎤 Concerts & Events**: Live concerts and festivals with front-to-back zone platforms, VIP sofas, fanpit barricades, and stage POV previews.
  - **🎭 Plays & Comedy**: Live standup comedy specials, theatre plays, and curated stage experiences.
  - **🎯 Activities & Parks**: Live theme parks, food fests, indoor climbing, and city entertainment experiences.
- **Full Showtime Options**:
  - Format & language switcher (`2D`, `3D`, `IMAX`, `Dolby Atmos`, etc.).
  - Interactive show date strip across upcoming dates.
  - Filters for venue name, time of day (`Morning`, `Afternoon`, `Evening`, `Night`), price range, and Dolby Atmos / M-Ticket availability.
- **Exact Seat Alignment**: Parses and decrypts live theater seat layouts (preserving every price tier, row label, seat number, aisle/gangway gap, spacer rows, and live status).

### 2. Interactive 3D Seat Perspective & Optical Scoring
- **Seat POV vs. Aerial / Hall 3D Toggle**:
  - **👁 Seat Mode**: Places the camera at exact spectator eye height looking cleanly across rows in front toward the screen, pitch, or concert stage, with smooth drag-to-look-around inertia and scroll-to-zoom FOV.
  - **🧊 Hall / Aerial 3D Mode**: 360° orbitable 3D overview of the full auditorium, multi-tier stadium bowl, or concert venue.
- **✨ Clear View / Sightline Mode**: Makes rows strictly in front semi-translucent and projects optical sightline rays to the focal target.
- **🔥 POV Optical Heatmap & Scoring (0–100)**: Scores every seat/zone using horizontal off-axis angle, vertical neck-tilt angle, viewing distance ratio, and tier elevation.

### 3. Seat Quantity & Selected-Seat POV Switching
- **How Many Seats? (1–10)**: Choose ticket count (`1`–`10`) first with zero automatic seat pre-selection.
- **Click-Your-Place Selection**: Click any seat or stand/zone to select your group and fly the 3D POV camera directly to your active seat.
- **Selected-Seats-Only POV Switching**: Switch the 3D camera directly among your chosen seat badges in the HUD or summary panel.

### 4. Customer Accounts & Booking Persistence (MySQL)
- **Sign In / Create Account**: Customer registration and authentication using `bcrypt` password hashing stored in MySQL (`pov_cinema.customers`).
- **Profile & Saved Bookings**: Update customer profile details and inspect booking history saved in `pov_cinema.bookings`.
- **QR E-Ticket Pass**: Generates a downloadable PNG QR reservation pass alongside a direct **Complete Official Booking ↗** partner link.

---

## Project Structure

```text
d:\theattre\
├── app.py                   # Main Streamlit web application (Auth, Discovery, Showtimes, 3D POV, E-Ticket)
├── components/
│   ├── __init__.py
│   ├── arena_3d.py          # Bidirectional Streamlit v2 Three.js 3D Stadium & Event Venue POV + SVG Aerial Map
│   └── theater_3d.py        # Bidirectional Streamlit v2 Three.js 3D Cinema + 2D Seat Map component
├── db/
│   ├── __init__.py
│   └── mysql_client.py      # MySQL persistence & bcrypt auth (customers, bookings tables)
├── scraper/
│   ├── __init__.py
│   ├── bms_client.py        # Primary live movie scraper & seat layout parser
│   ├── bms_events.py        # Stadium, concert & theatre aerial polygon / stand scraper
│   └── district_client.py   # Secondary live movie, comedy, sports, event & activity scraper
├── utils/
│   ├── __init__.py
│   └── pov_math.py          # 3D auditorium geometry & optical POV score engine
├── tests/
│   └── test_pov.py          # Unit & live integration tests
├── .env.example             # Environment variable template for MySQL
└── requirements.txt         # Python dependencies
```

---

## Setup & Installation

### Prerequisites
- Python **3.11+**
- Local **MySQL 8.0+** server running on port `3306`
- Internet access (for live entertainment feeds and Three.js WebGL module loading)

### 1. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Configure MySQL Environment
Copy `.env.example` to `.env` and set your MySQL credentials:
```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=pov_cinema
```
The database (`pov_cinema`) and tables (`customers`, `bookings`) are created automatically on first connection via `init_db()`.

### 3. Run the Application
```powershell
streamlit run app.py --server.port 8501
```
Open **http://localhost:8501** in your browser.

---

## Running Tests

```powershell
python -m pytest tests/test_pov.py -v
```

---

## Disclaimer
Real-time movie listings, showtimes, event zones, pricing, and seat availability are aggregated from live public feeds for preview and 3D seat-perspective visualization. Official ticket payment and issuance take place on the respective official partner checkout page via **Complete Official Booking ↗**.
