import { formatDuration, formatTime } from "../format";
import { LEVELS } from "../risk";
import type { Plan, Route } from "../types";
import { RiskBadge } from "./RiskBadge";
import { RoadStrip } from "./RoadStrip";

interface Props {
  plan: Plan;
  selectedId: string;
  onSelect: (id: string) => void;
}

const riskMiles = (route: Route) =>
  route.milesByLevel
    .map((miles, level) => (level > 0 && miles >= 0.5 ? `${miles.toFixed(0)} mi ${LEVELS[level].name}` : ""))
    .filter(Boolean)
    .join(", ") || "Low risk the whole way";

export function RouteList({ plan, selectedId, onSelect }: Props) {
  const { recommendation, routes } = plan;
  const best = routes.find((r) => r.id === recommendation.routeId)!;
  const name = (route: Route) => `Route ${String.fromCharCode(64 + route.rank)}`;

  return (
    <section>
      {recommendation.doNotTravel ? (
        <div className="sign stop" role="alert">
          <h2>Do not travel at this time</h2>
          <p>Every route crosses No Travel conditions. Choose a later departure.</p>
        </div>
      ) : (
        <div className="sign">
          <h2>Take {name(best)}</h2>
          <p className="sign-figures">
            <span>{best.distanceMiles.toFixed(0)} mi</span>
            <span>{formatDuration(best.travelSeconds)}</span>
            <span>Arrive {formatTime(best.arrival)}</span>
          </p>
          <p>{recommendation.reason}</p>
        </div>
      )}
      {plan.warnings.map((warning) => (
        <p className="notice" key={warning}>
          {warning}
        </p>
      ))}

      <h3>Compare routes</h3>
      <ul className="routes">
        {routes.map((route) => (
          <li key={route.id}>
            <button
              type="button"
              className={route.id === selectedId ? "route selected" : "route"}
              onClick={() => onSelect(route.id)}
              aria-pressed={route.id === selectedId}
            >
              <span className="route-head">
                <strong>{name(route)}</strong>
                <span className="figures">
                  {route.distanceMiles.toFixed(0)} mi, {formatDuration(route.travelSeconds)}
                </span>
                <RiskBadge level={route.worstLevel} />
              </span>
              <RoadStrip route={route} />
              <span className="route-foot">
                <span>{riskMiles(route)}</span>
                <span>Average {route.averageRisk.toFixed(2)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
