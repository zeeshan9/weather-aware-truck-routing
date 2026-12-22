import { LEVELS } from "../risk";
import type { Route } from "../types";

/** The route laid flat, origin to destination, coloured where the risk is. */
export function RoadStrip({ route }: { route: Route }) {
  const { checkpoints } = route;
  return (
    <span className="road" aria-hidden="true">
      {checkpoints.map((c, i) => {
        const from = i ? (checkpoints[i - 1].mile + c.mile) / 2 : 0;
        const to = i < checkpoints.length - 1 ? (c.mile + checkpoints[i + 1].mile) / 2 : c.mile;
        return <i key={c.mile} style={{ flexGrow: to - from, background: LEVELS[c.level].color }} />;
      })}
    </span>
  );
}
