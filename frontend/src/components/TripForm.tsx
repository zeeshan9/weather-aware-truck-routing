import { useState, type FormEvent } from "react";
import { toLocalInput } from "../format";
import type { PlanRequest } from "../types";

interface Props {
  loading: boolean;
  onSubmit: (request: PlanRequest) => void;
}

export function TripForm({ loading, onSubmit }: Props) {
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

  return (
    <form className="trip-form" onSubmit={submit}>
      <label className="wide">
        Origin
        <input value={origin} onChange={(e) => setOrigin(e.target.value)} required />
      </label>
      <label className="wide">
        Destination
        <input value={destination} onChange={(e) => setDestination(e.target.value)} required />
      </label>
      <label className="wide">
        Departure (your time zone)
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
      <button className="wide" type="submit" disabled={loading}>
        {loading ? "Checking routes and weather…" : "Find safest route"}
      </button>
    </form>
  );
}
