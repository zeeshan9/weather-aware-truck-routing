# Loom walkthrough (about 8 minutes)

Before recording: open the hosted app a minute early, and pick a trip with real weather on it. Check a windy corridor first, for example Cheyenne, WY → Salt Lake City, UT.

## 1. The problem (0:30)
"A driver has several ways to get there. The safest one depends on the weather at the time they reach each point, and on how heavy the load is."

## 2. Demo (2:30)
- Enter the trip, 42,000 lb, 25 miles. Submit.
- Show the three routes, the recommended one, and the sentence saying *why*.
- Click another route: the line is coloured by risk, checkpoints show ETA and weather.
- Click a table row to jump to that checkpoint.
- Drag the heatmap slider, then press play. "No request is made; only a paint property changes." Open the Network tab to prove it.
- Change the load from 42,000 to 25,000 lb and submit again. If there is wind of 35 mph or more, levels drop.

## 3. Architecture (1:00)
React → `POST /api/plan` → Django → TomTom and Open-Meteo. Nothing is stored. The key never reaches the browser.

## 4. Risk and ranking code (2:00)
- `backend/planner/domain/risk.py`: all thresholds in one file; load rules change wind only; worst factor wins.
- `ranking.py`: criteria as an ordered list. Explain why No Travel is compared first.
- `geo.py` → `sample_path`: each checkpoint stands for a stretch of road, so "Severe miles" is real distance.
- `forecast.py`: rain and snow are totals for the preceding hour, wind is instantaneous.

## 5. Data flow and performance (1:00)
- `services.py`: one forecast window, one batched weather fetch for checkpoints and grid, cached.
- `frontend/src/map/layers.ts`: 49 hours loaded once; how radius and intensity are set so colours match the legend.

## 6. Tests and trade-offs (1:00)
- Run the tests. Point out the boundary cases (30,000 lb vs 30,001 lb).
- Trade-offs: sustained wind not gusts, no hours-of-service breaks, free-tier limits.
- With more time: gust scoring, "best departure time" suggestion, shared cache.
