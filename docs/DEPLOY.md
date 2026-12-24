# Free hosting on Render

## Vercel (free Hobby plan)

`vercel.json` defines two services: the Vite frontend and the Django backend (`/api/*`).

1. In Vercel, import the GitHub repository and keep the root directory as `./`.
2. Add the `TOMTOM_API_KEY` environment variable.
3. Deploy.

The forecast and rate-limit caches are per instance, so they are not reliably kept between requests.

## Render (alternative)

One web service: Django serves the API and, through WhiteNoise, the built React app. Same origin, so no CORS setup.

1. Push the repository to GitHub (check that `.env` is not in it: `git ls-files .env` prints nothing).
2. In [Render](https://render.com): **New → Blueprint**, pick the repository. It reads `render.yaml`.
3. Enter `TOMTOM_API_KEY` when asked.
4. After the deploy, check `https://<your-service>.onrender.com/api/health`, then plan a trip.

## Things to know

- A free service sleeps after 15 minutes without traffic and takes about a minute to wake. Open the app just before recording or sharing it.
- Open-Meteo limits by IP address, and free hosts share IPs. If the hosted app reports rate limiting while local runs work, this is the likely cause.
- The API allows 20 requests per minute per visitor to protect the TomTom quota. The cache and this counter live in one process, hence `--workers 1`.

## Any other host

Build command: `pip install -r backend/requirements.txt && cd frontend && npm ci && npm run build`

Start command: `gunicorn config.wsgi --chdir backend`

Environment: `TOMTOM_API_KEY`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`.
