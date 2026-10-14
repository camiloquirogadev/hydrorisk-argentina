import { useEffect, useMemo, useState } from "react";

// Mapa de ubicación: el país con sus provincias y un recuadro con la zona que
// muestra el mapa principal. Solo aparece al acercarse, cuando ya no se ve el
// país entero. Es un SVG propio (sin un segundo mapa de MapLibre): con una
// equirectangular ajustada por la latitud media alcanza a esta escala.

type Bounds = [number, number, number, number]; // oeste, sur, este, norte

const EXTENT: Bounds = [-74, -56, -53, -21.5]; // continente, sin el sector antártico
const WIDTH = 110;
const COS = Math.cos((((EXTENT[1] + EXTENT[3]) / 2) * Math.PI) / 180);
const SCALE = WIDTH / ((EXTENT[2] - EXTENT[0]) * COS);
const HEIGHT = (EXTENT[3] - EXTENT[1]) * SCALE;

const px = (lon: number) => (lon - EXTENT[0]) * COS * SCALE;
const py = (lat: number) => (EXTENT[3] - lat) * SCALE;

function ringPath(ring: number[][]): string {
  return ring.map(([x, y], i) => `${i ? "L" : "M"}${px(x).toFixed(1)},${py(y).toFixed(1)}`).join("") + "Z";
}

function geomPath(g: { type: string; coordinates: any }): string {
  const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
  return polys.map((p: number[][][]) => p.map(ringPath).join("")).join("");
}

type Props = { view: Bounds | null; visible: boolean };

export default function LocatorMap({ view, visible }: Props) {
  const [paths, setPaths] = useState<string[]>([]);

  useEffect(() => {
    fetch("/provincias.geojson")
      .then((r) => r.json())
      .then((fc) => setPaths(fc.features.map((f: any) => geomPath(f.geometry))))
      .catch(() => setPaths([]));
  }, []);

  const rect = useMemo(() => {
    if (!view) return null;
    const [w, s, e, n] = view;
    const x = Math.max(0, px(w));
    const y = Math.max(0, py(n));
    return { x, y, w: Math.max(3, Math.min(WIDTH, px(e)) - x), h: Math.max(3, Math.min(HEIGHT, py(s)) - y) };
  }, [view]);

  if (!visible || paths.length === 0) return null;

  return (
    <div className="locator" aria-label="Mapa de ubicación">
      <svg width={WIDTH} height={HEIGHT} viewBox={`0 0 ${WIDTH} ${HEIGHT}`}>
        {paths.map((d, i) => (
          <path key={i} d={d} className="locator-prov" />
        ))}
        {rect && <rect x={rect.x} y={rect.y} width={rect.w} height={rect.h} className="locator-view" />}
      </svg>
    </div>
  );
}
