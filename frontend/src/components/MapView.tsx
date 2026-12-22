import {
  LngLatBounds,
  Map as MapLibre,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import { formatTime } from "../format";
import * as layers from "../map/layers";
import { LEVELS } from "../risk";
import type { Checkpoint, Plan } from "../types";

setWorkerUrl(workerUrl);

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";

interface Props {
  plan: Plan | null;
  selectedId: string;
  hour: number;
  focus: Checkpoint | null;
  onSelect: (routeId: string) => void;
}

function popupContent(c: Checkpoint): HTMLElement {
  const node = document.createElement("div");
  const lines = [
    `Mile ${c.mile.toFixed(0)} · ${LEVELS[c.level].name}`,
    `ETA ${formatTime(c.eta)}`,
    `Wind ${c.windMph.toFixed(0)} mph (gusts ${c.gustMph.toFixed(0)})`,
    `Rain ${c.rainInHr.toFixed(2)} in/hr · Snow ${c.snowInHr.toFixed(1)} in/hr`,
  ];
  for (const text of lines) node.appendChild(document.createElement("div")).textContent = text;
  return node;
}

export function MapView({ plan, selectedId, hour, focus, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const popupRef = useRef<Popup | null>(null);
  const [ready, setReady] = useState(false);

  // Read by map event handlers, which are bound only once.
  const latest = useRef({ plan, selectedId, onSelect });
  latest.current = { plan, selectedId, onSelect };

  function showPopup(c: Checkpoint) {
    popupRef.current?.remove();
    popupRef.current = new Popup({ offset: 10 })
      .setLngLat([c.lon, c.lat])
      .setDOMContent(popupContent(c))
      .addTo(mapRef.current!);
  }

  // Create the map and its empty layers once.
  useEffect(() => {
    const map = new MapLibre({ container: container.current!, style: STYLE_URL, center: [-97, 39], zoom: 3.6 });
    mapRef.current = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    map.on("load", () => {
      const empty = layers.collection([]);
      for (const id of ["heat", "alternatives", "selected", "checkpoints"]) {
        map.addSource(id, { type: "geojson", data: empty });
      }
      // Draw weather and roads beneath place names.
      const labels = map.getStyle().layers.find((l) => l.type === "symbol")?.id;
      map.addLayer(
        {
          id: "heat",
          type: "heatmap",
          source: "heat",
          paint: {
            "heatmap-color": layers.heatColor,
            "heatmap-intensity": layers.HEAT_INTENSITY,
            "heatmap-opacity": 0.6,
          },
        },
        labels,
      );
      const rounded = { "line-cap": "round", "line-join": "round" } as const;
      map.addLayer({
        id: "alternatives",
        type: "line",
        source: "alternatives",
        layout: rounded,
        paint: { "line-color": "#64748b", "line-width": 4, "line-opacity": 0.8 },
      });
      map.addLayer({
        id: "selected-casing",
        type: "line",
        source: "selected",
        layout: rounded,
        paint: { "line-color": "#0f172a", "line-width": 9 },
      });
      map.addLayer({
        id: "selected",
        type: "line",
        source: "selected",
        layout: rounded,
        paint: { "line-color": layers.levelColor, "line-width": 5 },
      });
      map.addLayer({
        id: "checkpoints",
        type: "circle",
        source: "checkpoints",
        paint: {
          "circle-radius": 5,
          "circle-color": layers.levelColor,
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2,
        },
      });

      map.on("click", "alternatives", (e: MapLayerMouseEvent) => latest.current.onSelect(e.features![0].properties.id));
      map.on("click", "checkpoints", (e: MapLayerMouseEvent) => {
        const { plan, selectedId } = latest.current;
        const route = plan?.routes.find((r) => r.id === selectedId);
        if (route) showPopup(route.checkpoints[e.features![0].properties.index]);
      });
      for (const id of ["alternatives", "checkpoints"]) {
        map.on("mouseenter", id, () => (map.getCanvas().style.cursor = "pointer"));
        map.on("mouseleave", id, () => (map.getCanvas().style.cursor = ""));
      }
      setReady(true);
    });

    return () => {
      setReady(false);
      map.remove();
    };
  }, []);

  const setData = (id: string, data: GeoJSON.FeatureCollection) =>
    (mapRef.current!.getSource(id) as GeoJSONSource).setData(data);

  // New plan: load heatmap data (all hours), add end markers, zoom to fit.
  useEffect(() => {
    if (!ready || !plan) return;
    const map = mapRef.current!;
    setData("heat", layers.heatPoints(plan.heatmap));
    map.setPaintProperty("heat", "heatmap-radius", layers.heatRadius(plan.heatmap.spacingMiles, plan.origin.lat));

    const markers = [plan.origin, plan.destination].map((place, i) =>
      new Marker({ color: i ? "#b91c1c" : "#15803d" }).setLngLat([place.lon, place.lat]).addTo(map),
    );
    const bounds = new LngLatBounds();
    plan.routes.forEach((route) => route.geometry.forEach((point) => bounds.extend(point)));
    // On wide screens the forecast slider floats over the bottom of the map.
    const narrow = map.getContainer().clientWidth < 600;
    const padding = narrow ? 30 : { top: 60, bottom: 190, left: 60, right: 60 };
    map.fitBounds(bounds, { padding, duration: 800 });
    return () => markers.forEach((marker) => marker.remove());
  }, [ready, plan]);

  useEffect(() => {
    const route = plan?.routes.find((r) => r.id === selectedId);
    if (!ready || !plan || !route) return;
    popupRef.current?.remove();
    setData("alternatives", layers.alternativeRoutes(plan.routes, selectedId));
    setData("selected", layers.riskSegments(route));
    setData("checkpoints", layers.checkpointPoints(route));
  }, [ready, plan, selectedId]);

  // The slider only swaps which property is read; the data stays loaded.
  useEffect(() => {
    if (ready) mapRef.current!.setPaintProperty("heat", "heatmap-weight", layers.heatWeight(hour));
  }, [ready, hour]);

  useEffect(() => {
    if (!ready || !focus) return;
    mapRef.current!.easeTo({ center: [focus.lon, focus.lat], zoom: Math.max(mapRef.current!.getZoom(), 7) });
    showPopup(focus);
  }, [ready, focus]);

  return <div className="map" ref={container} />;
}
