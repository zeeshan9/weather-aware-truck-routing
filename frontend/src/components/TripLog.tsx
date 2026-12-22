import { formatTime } from "../format";
import { LEVELS } from "../risk";
import type { Checkpoint } from "../types";

interface Props {
  checkpoints: Checkpoint[];
  onFocus: (checkpoint: Checkpoint) => void;
}

const weather = (c: Checkpoint) =>
  [
    `Wind ${c.windMph.toFixed(0)} mph`,
    c.rainInHr >= 0.005 && `rain ${c.rainInHr.toFixed(2)} in/hr`,
    c.snowInHr >= 0.05 && `snow ${c.snowInHr.toFixed(1)} in/hr`,
  ]
    .filter(Boolean)
    .join(", ");

export function TripLog({ checkpoints, onFocus }: Props) {
  return (
    <section>
      <h3>Weather along the way</h3>
      <ol className="log">
        {checkpoints.map((c) => (
          <li key={c.mile} style={{ "--risk": LEVELS[c.level].color } as React.CSSProperties}>
            <button type="button" onClick={() => onFocus(c)}>
              <span className="mile">Mile {c.mile.toFixed(0)}</span>
              <span>
                <strong>{formatTime(c.eta)}</strong>
                <span>{weather(c)}</span>
              </span>
              <span className="word">{LEVELS[c.level].name}</span>
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
