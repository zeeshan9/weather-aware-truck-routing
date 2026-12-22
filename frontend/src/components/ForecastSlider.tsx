import { useEffect, useState } from "react";
import { formatTime } from "../format";
import { LEVELS } from "../risk";

interface Props {
  start: string;
  hour: number;
  maxHour: number;
  onChange: (hour: number) => void;
}

export function ForecastSlider({ start, hour, maxHour, onChange }: Props) {
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setTimeout(() => onChange(hour >= maxHour ? 0 : hour + 1), 250);
    return () => window.clearTimeout(timer);
  }, [playing, hour, maxHour, onChange]);

  return (
    <div className="slider-panel">
      <div className="slider-row">
        <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause" : "Play forecast"}>
          {playing ? "❚❚" : "▶"}
        </button>
        <input
          type="range"
          min={0}
          max={maxHour}
          value={hour}
          aria-label="Forecast hours after departure"
          onChange={(e) => {
            setPlaying(false);
            onChange(Number(e.target.value));
          }}
        />
      </div>
      <div className="ticks" aria-hidden="true">
        {[0, 12, 24, 36, 48].map((h) => (
          <span key={h}>{h ? `+${h} h` : "Departure"}</span>
        ))}
      </div>
      <p>
        Weather heatmap: <strong>+{hour} h</strong> from departure · {formatTime(Date.parse(start) + hour * 3_600_000)}
      </p>
      <ul className="legend">
        {LEVELS.map((level) => (
          <li key={level.name}>
            <i style={{ background: level.color }} />
            {level.name}
          </li>
        ))}
      </ul>
    </div>
  );
}
