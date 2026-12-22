import { formatTime } from "../format";
import type { Checkpoint } from "../types";
import { RiskBadge } from "./RiskBadge";

interface Props {
  checkpoints: Checkpoint[];
  onFocus: (checkpoint: Checkpoint) => void;
}

export function CheckpointTable({ checkpoints, onFocus }: Props) {
  return (
    <section className="checkpoints">
      <h2>Checkpoints on this route</h2>
      <table>
        <thead>
          <tr>
            <th>Mile</th>
            <th>ETA</th>
            <th>Wind / Rain / Snow</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {checkpoints.map((c) => (
            <tr key={c.mile} onClick={() => onFocus(c)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onFocus(c)}>
              <td>{c.mile.toFixed(0)}</td>
              <td>{formatTime(c.eta)}</td>
              <td>
                {c.windMph.toFixed(0)} mph · {c.rainInHr.toFixed(2)}″ · {c.snowInHr.toFixed(1)}″
              </td>
              <td>
                <RiskBadge level={c.level} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
