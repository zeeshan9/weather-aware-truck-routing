import { useState, type FormEvent } from "react";
import { formatTime, toLocalInput } from "../format";
import type { PlanRequest } from "../types";

interface Props {
  loading: boolean;
  /** Show a one-line summary instead of the fields. */
  collapsed: boolean;
  onExpand: () => void;
  onSubmit: (request: PlanRequest) => void;
}

/** What this load changes about the wind rules, in the driver's terms. */
function loadHint(load: number): string {
  if (load > 40_000) return "At this weight, wind of 35 mph is Severe and 45 mph means No Travel.";
  if (load > 30_000) return "At this weight, wind of 45 mph means No Travel.";
  return "At this weight, only wind of 55 mph or more means No Travel.";
}

export function TripForm({ loading, collapsed, onExpand, onSubmit }: Props) {
  const [origin, setOrigin] = useState("Denver, CO");
  const [destination, setDestination] = useState("Kansas City, MO");
  const [departure, setDeparture] = useState(() => toLocalInput(new Date(Date.now() + 3_600_000)));
  const [load, setLoad] = useState("42000");
  const [interval, setInterval] = useState(25);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departAt: new Date(departure).toISOString(),
      loadLbs: Number(load),
      intervalMiles: interval,
    });
  }

  if (collapsed) {
    return (
      <div className="trip-summary">
        <p>
          <strong>
            {origin} to {destination}
          </strong>
          <span>
            Leaving {formatTime(new Date(departure).toISOString())} with {Number(load).toLocaleString()} lb
          </span>
        </p>
        <button type="button" className="secondary" onClick={onExpand}>
          Edit trip
        </button>
      </div>
    );
  }

  return (
    <form className="trip-form" onSubmit={submit}>
      <div className="endpoints wide">
        <label>
          Origin
          <input value={origin} onChange={(e) => setOrigin(e.target.value)} placeholder="City, ST or address" required />
        </label>
        <label>
          Destination
          <input value={destination} onChange={(e) => setDestination(e.target.value)} placeholder="City, ST or address" required />
        </label>
        <button
          type="button"
          className="swap"
          aria-label="Swap origin and destination"
          title="Swap origin and destination"
          onClick={() => {
            setOrigin(destination);
            setDestination(origin);
          }}
        >
          ⇅
        </button>
      </div>
      <label className="wide">
        Departure, in your time zone
        <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} required />
      </label>
      <label>
        Load weight (lb)
        <input type="number" min={0} max={60000} step={1} value={load} onChange={(e) => setLoad(e.target.value)} required />
      </label>
      <label>
        Check weather every
        <select value={interval} onChange={(e) => setInterval(Number(e.target.value))}>
          {[10, 25, 50].map((miles) => (
            <option key={miles} value={miles}>
              {miles} miles
            </option>
          ))}
        </select>
      </label>
      <p className="hint wide">{loadHint(Number(load))}</p>
      <button className="primary wide" type="submit" disabled={loading}>
        {loading ? "Checking routes and weather…" : "Find safest route"}
      </button>
    </form>
  );
}
