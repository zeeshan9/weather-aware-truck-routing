/** GeoJSON builders and paint expressions for the map. */
import type { ExpressionSpecification } from "maplibre-gl";
import { LEVELS } from "../risk";
import type { Heatmap, Route } from "../types";

type Lines = GeoJSON.FeatureCollection<GeoJSON.LineString>;
type Points = GeoJSON.FeatureCollection<GeoJSON.Point>;

export const collection = <G extends GeoJSON.Geometry>(features: GeoJSON.Feature<G>[]): GeoJSON.FeatureCollection<G> => ({
  type: "FeatureCollection",
  features,
});

const line = (coordinates: [number, number][], properties: object): GeoJSON.Feature<GeoJSON.LineString> => ({
  type: "Feature",
  properties,
  geometry: { type: "LineString", coordinates },
});

export const alternativeRoutes = (routes: Route[], selectedId: string): Lines =>
  collection(routes.filter((r) => r.id !== selectedId).map((r) => line(r.geometry, { id: r.id })));

/** The selected route cut into pieces, each coloured by its nearest checkpoint. */
export function riskSegments({ geometry, checkpoints, distanceMiles }: Route): Lines {
  // Flat-earth distance is fine here: it only decides where colours change.
  const along = [0];
  for (let i = 1; i < geometry.length; i++) {
    const [x1, y1] = geometry[i - 1];
    const [x2, y2] = geometry[i];
    along.push(along[i - 1] + Math.hypot((x2 - x1) * Math.cos((y1 * Math.PI) / 180), y2 - y1));
  }
  const toMiles = distanceMiles / (along[along.length - 1] || 1);

  // A checkpoint's colour runs until halfway to the next one.
  const nearest = (mile: number, from: number) => {
    let i = from;
    while (i + 1 < checkpoints.length && mile >= (checkpoints[i].mile + checkpoints[i + 1].mile) / 2) i++;
    return i;
  };

  const features: GeoJSON.Feature<GeoJSON.LineString>[] = [];
  let checkpoint = 0;
  let piece: [number, number][] = [geometry[0]];
  for (let i = 1; i < geometry.length; i++) {
    piece.push(geometry[i]);
    const next = nearest(along[i] * toMiles, checkpoint);
    if (next !== checkpoint || i === geometry.length - 1) {
      features.push(line(piece, { level: checkpoints[checkpoint].level }));
      piece = [geometry[i]];
      checkpoint = next;
    }
  }
  return collection(features);
}

export const checkpointPoints = (route: Route): Points =>
  collection(
    route.checkpoints.map((c, index) => ({
      type: "Feature",
      properties: { index, level: c.level },
      geometry: { type: "Point", coordinates: [c.lon, c.lat] },
    })),
  );

/** All 49 hours are loaded once, as properties h0…h48 on each point. */
export const heatPoints = (heatmap: Heatmap): Points =>
  collection(
    heatmap.points.map((p) => ({
      type: "Feature",
      properties: Object.fromEntries(p.levels.map((level, hour) => [`h${hour}`, level])),
      geometry: { type: "Point", coordinates: [p.lon, p.lat] },
    })),
  );

export const levelColor: ExpressionSpecification = [
  "match",
  ["get", "level"],
  1, LEVELS[1].color,
  2, LEVELS[2].color,
  3, LEVELS[3].color,
  4, LEVELS[4].color,
  LEVELS[0].color,
];

// Low keeps a faint weight so the covered corridor stays visible.
export const heatWeight = (hour: number): ExpressionSpecification => [
  "interpolate",
  ["linear"],
  ["get", `h${hour}`],
  0, 0.07,
  1, 0.25,
  4, 1,
];

/*
 * A heatmap sums overlapping points. With points on an even grid, a radius of
 * 1.8 x the spacing and intensity 1.11, the summed density comes out close to
 * the weight of the points underneath, so the colour stops below line up with
 * the risk levels (0.25 Moderate, 0.5 High, 0.75 Severe, 1 No Travel).
 */
const RADIUS_PER_SPACING = 1.8;
export const HEAT_INTENSITY = 1.11;

export function heatRadius(spacingMiles: number, latitude: number): ExpressionSpecification {
  const metersPerPixelZoom0 = 78271.5 * Math.cos((latitude * Math.PI) / 180);
  const atZoom0 = (RADIUS_PER_SPACING * spacingMiles * 1609.344) / metersPerPixelZoom0;
  // Doubling per zoom level keeps the same size on the ground.
  return ["interpolate", ["exponential", 2], ["zoom"], 0, atZoom0, 11, atZoom0 * 2 ** 11];
}

export const heatColor: ExpressionSpecification = [
  "interpolate",
  ["linear"],
  ["heatmap-density"],
  0, "rgba(46,158,91,0)",
  0.05, "rgba(46,158,91,0.35)",
  0.25, LEVELS[1].color,
  0.5, LEVELS[2].color,
  0.75, LEVELS[3].color,
  1, LEVELS[4].color,
];
