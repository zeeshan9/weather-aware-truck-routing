import { useCallback, useRef, useState } from "react";
import { fetchPlan } from "./api";
import { ForecastSlider } from "./components/ForecastSlider";
import { MapView } from "./components/MapView";
import { RouteList } from "./components/RouteList";
import { TripForm } from "./components/TripForm";
import { TripLog } from "./components/TripLog";
import type { Checkpoint, Plan, PlanRequest } from "./types";

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [hour, setHour] = useState(0);
  const [focus, setFocus] = useState<Checkpoint | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(true);
  const inFlight = useRef<AbortController | null>(null);

  async function submit(request: PlanRequest) {
    inFlight.current?.abort();
    const controller = (inFlight.current = new AbortController());
    setLoading(true);
    setError("");
    try {
      const result = await fetchPlan(request, controller.signal);
      setPlan(result);
      setSelectedId(result.recommendation.routeId);
      setHour(0);
      setFocus(null);
      setEditing(false);
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof Error ? e.message : "Something went wrong.");
    }
    setLoading(false);
  }

  const select = useCallback((id: string) => {
    setSelectedId(id);
    setFocus(null);
  }, []);
  const selected = plan?.routes.find((r) => r.id === selectedId);

  return (
    <div className="app">
      <aside>
        <header>
          <h1>Weather-Aware Truck Routing</h1>
          <p>The safest way there, judged by the weather at the time you arrive.</p>
        </header>
        <TripForm loading={loading} collapsed={!editing} onExpand={() => setEditing(true)} onSubmit={submit} />
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        {plan && <RouteList plan={plan} selectedId={selectedId} onSelect={select} />}
        {selected && <TripLog checkpoints={selected.checkpoints} onFocus={setFocus} />}
      </aside>
      <main>
        <MapView plan={plan} selectedId={selectedId} hour={hour} focus={focus} onSelect={select} />
        {loading && (
          <div className="map-note" role="status">
            <span className="spinner" />
            Comparing routes and forecasts. Long trips can take up to a minute.
          </div>
        )}
        {!plan && !loading && <div className="map-note">Enter a trip to see the routes and the weather around them.</div>}
        {plan && <ForecastSlider start={plan.heatmap.start} hour={hour} maxHour={48} onChange={setHour} />}
      </main>
    </div>
  );
}
