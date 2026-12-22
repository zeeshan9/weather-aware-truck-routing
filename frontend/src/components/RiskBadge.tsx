import { LEVELS } from "../risk";

export function RiskBadge({ level }: { level: number }) {
  return (
    <span className={`badge level-${level}`} style={{ background: LEVELS[level].color }}>
      {LEVELS[level].name}
    </span>
  );
}
