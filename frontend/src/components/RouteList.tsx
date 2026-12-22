import { formatDuration, formatTime } from "../format";
import { LEVELS } from "../risk";
import type { Plan } from "../types";
import { RiskBadge } from "./RiskBadge";

interface Props {
  plan: Plan;
  selectedId: string;
  onSelect: (id: string) => void;
}

export function RouteList({ plan, selectedId, onSelect }: Props) {
  const { recommendation } = plan;
  return (
    <section>
      {recommendation.doNotTravel && (
        <p className="alert" role="alert">
          <strong>Do not travel at this time.</strong> Every route crosses No Travel conditions. Try a later departure.
        </p>
      )}
      {plan.warnings.map((warning) => (
        <p className="notice" key={warning}>
          {warning}
        </p>
      ))}
      <p className="resolved">
        {plan.origin.label} → {plan.destination.label}
      </p>
      <ul className="routes">
        {plan.routes.map((route) => {
          const recommended = route.id === recommendation.routeId && !recommendation.doNotTravel;
          return (
            <li key={route.id}>
              <button
                type="button"
                className={route.id === selectedId ? "route selected" : "route"}
                onClick={() => onSelect(route.id)}
                aria-pressed={route.id === selectedId}
              >
                <span className="route-head">
                  <strong>
                    #{route.rank} {recommended && <em>Recommended</em>}
                  </strong>
                  <RiskBadge level={route.worstLevel} />
                </span>
                <span>
                  {route.distanceMiles.toFixed(0)} mi · {formatDuration(route.travelSeconds)} · avg risk{" "}
                  {route.averageRisk.toFixed(2)}
                </span>
                <span>Arrives {formatTime(route.arrival)}</span>
                <span className="risk-bar" aria-hidden="true">
                  {route.milesByLevel.map((miles, level) => (
                    <i key={level} style={{ flexGrow: miles, background: LEVELS[level].color }} />
                  ))}
                </span>
                <span className="miles">
                  {route.milesByLevel.map((miles, level) =>
                    level > 0 && miles > 0 ? `${LEVELS[level].name} ${miles.toFixed(0)} mi  ` : "",
                  )}
                </span>
                {route.id === recommendation.routeId && <span className="reason">{recommendation.reason}</span>}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
