# Weather-Aware Truck Routing

Helps a truck driver pick the safest of up to three routes, based on the weather they will meet **at the time they will be there**, the load weight, and travel time.

React + TypeScript + MapLibre GL on the front, Django REST Framework on the back.

**Live app:** https://weather-aware-truck-routing-two-zeta.vercel.app
(It uses a free weather service. If you see a rate-limit message, wait a minute and try again.)

![Three truck routes compared, with risk along each route and the weather heatmap](docs/screenshots/results.png)

![Trip form: origin, destination, departure time, load weight and check interval](docs/screenshots/trip-form.png)

## Run it locally

Needs Python 3.12+ and Node 20.19+ (tested with 3.13 and 22), plus a free [TomTom API key](https://developer.tomtom.com/).

```bash
cp .env.example .env    # then put your key after TOMTOM_API_KEY=
```

Backend (terminal 1):

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py runserver
```

Frontend (terminal 2):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Tests (no key or network needed):

```bash
cd backend && DJANGO_DEBUG=true .venv/bin/python manage.py test planner
```

## How a request works

`POST /api/plan` with `origin`, `destination`, `departAt` (ISO 8601), `loadLbs`, `intervalMiles` (10, 25 or 50).

1. **Geocode** both ends (TomTom).
2. **Route**: up to 3 truck routes, timed with traffic for the departure time (TomTom).
3. **Sample** each route every N miles, plus origin and destination. Each checkpoint's ETA comes from TomTom's per-point travel times, not an average speed.
4. **Weather**: all checkpoints and heatmap grid points are fetched together (Open-Meteo, batches of 100), once, then cached for 30 minutes.
5. **Score** each checkpoint at its ETA and **rank** the routes.

## Risk rules

| Level | Wind (mph) | Rain (in/hr) | Snow (in/hr) |
|---|---|---|---|
| Low | < 25 | < 0.10 | < 0.5 |
| Moderate | 25 – < 35 | 0.10 – < 0.25 | 0.5 – < 1.0 |
| High | 35 – < 45 | 0.25 – < 0.50 | 1.0 – < 2.0 |
| Severe | 45 – < 55 | 0.50 – 1.00 | 2.0 – 3.0 |
| No Travel | ≥ 55 | > 1.00 | > 3.0 |

A checkpoint takes the worst of the three. Load upgrades wind only: 45–54 mph with more than 30,000 lb is No Travel; 35–44 mph with more than 40,000 lb is Severe.

**Recommendation order:** fewest No Travel miles → fewest Severe miles → fewest High miles → lowest average risk → shortest travel time. Each checkpoint represents the road halfway to its neighbours, so these are real miles, and average risk is weighted by distance (Low = 0 … No Travel = 4). Miles are compared to the nearest mile and average risk to 2 decimals.

## API choices

| Need | Choice | Why |
|---|---|---|
| Routing, geocoding | TomTom | Truck mode with vehicle weight and departure time, alternatives, travel time along the route |
| Weather | Open-Meteo | No key, hourly, many locations in one request |
| Map | MapLibre GL + [OpenFreeMap](https://openfreemap.org) tiles | Open source, GPU heatmap, no tile key in the browser |

The TomTom key stays on the server and is stripped from all error messages.

## Heatmap

The server returns a grid covering a corridor around the routes, with a risk level (load rules included) for each hour from +0 to +48 after departure. The browser loads it once. The slider only changes the layer's `heatmap-weight` paint property to read another hour, so nothing is refetched. Grid spacing is even (about 25 miles, coarser on long trips) so that colour reflects risk rather than point density.

## Assumptions

- **Sampling interval** is selectable: 10, 25 (default) or 50 miles.
- **Spec bands** are integers but forecasts are decimals, so each band runs up to the next one's start.
- **No Travel** is ranked above Severe miles, although the spec's list starts at Severe: a route you must not drive should never win.
- **Wind** means sustained 10 m wind. Gusts are shown but not scored.
- **Rain/snow** use the hourly total for the hour containing the ETA; wind uses the nearest hour.
- **Truck weight** sent to TomTom is load + 35,000 lb for tractor and trailer. Load is limited to 0–60,000 lb.
- **Departure** is entered and shown in the browser's time zone, up to 10 days ahead.
- **Drive time** excludes hours-of-service breaks and fuel stops.
- **Locations** are searched in the US, Canada and Mexico.

## Limitations

- TomTom sometimes has fewer than 3 distinct truck routes. The app tries other route types, then says how many it found.
- Forecasts are shared between points within about 0.2° (~14 miles).
- Open-Meteo's free tier is for non-commercial use and is rate limited. Very long trips at a 10-mile interval can hit the per-minute limit. A commercial product would need a paid plan.
- Cross-country trips take about 40 seconds, almost all of it TomTom computing the routes.
- The cache is in memory, so it resets on restart.

Weather data by [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Deployment: see [docs/DEPLOY.md](docs/DEPLOY.md).
