import { useEffect, useState } from "react";

// Perfil longitudinal de un río principal: elevación del DEM (Copernicus 90 m)
// cada 1 km a lo largo del cauce, de la naciente a la desembocadura. Los datos
// los arma pipeline/export_profiles.py en public/perfiles.json.

type Profile = { length_km: number; km: number[]; m: (number | null)[] };

let cache: Record<string, Profile> | null = null;

const W = 300;
const H = 150;
const PAD = { l: 38, r: 8, t: 8, b: 22 };

function ticks(min: number, max: number, n: number): number[] {
  const raw = (max - min) / n;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 5, 10].map((k) => k * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max; v += step) out.push(v);
  return out;
}

type Props = { river: string; onClose: () => void };

export default function ProfilePanel({ river, onClose }: Props) {
  const [profile, setProfile] = useState<Profile | null | undefined>(undefined);

  useEffect(() => {
    let alive = true;
    const load = cache
      ? Promise.resolve(cache)
      : fetch("/perfiles.json").then((r) => r.json()).then((d) => (cache = d));
    load
      .then((d) => alive && setProfile(d[river] ?? null))
      .catch(() => alive && setProfile(null));
    return () => {
      alive = false;
    };
  }, [river]);

  let chart = null;
  if (profile) {
    const pts = profile.km
      .map((k, i) => [k, profile.m[i]] as [number, number | null])
      .filter((p): p is [number, number] => p[1] != null);
    const maxKm = profile.km[profile.km.length - 1] || 1;
    const minM = Math.min(...pts.map((p) => p[1]));
    const maxM = Math.max(...pts.map((p) => p[1]));
    const span = maxM - minM || 1;
    const x = (k: number) => PAD.l + (k / maxKm) * (W - PAD.l - PAD.r);
    const y = (m: number) => H - PAD.b - ((m - minM) / span) * (H - PAD.t - PAD.b);
    const line = pts.map(([k, m], i) => `${i ? "L" : "M"}${x(k).toFixed(1)},${y(m).toFixed(1)}`).join("");
    const area = `${line}L${x(pts[pts.length - 1][0]).toFixed(1)},${H - PAD.b}L${x(pts[0][0]).toFixed(1)},${H - PAD.b}Z`;
    const drop = pts[0][1] - pts[pts.length - 1][1];

    chart = (
      <>
        <svg viewBox={`0 0 ${W} ${H}`} className="profile-chart" role="img"
          aria-label={`Perfil de ${river}: de ${Math.round(pts[0][1])} a ${Math.round(pts[pts.length - 1][1])} m en ${Math.round(maxKm)} km`}>
          {ticks(minM, maxM, 4).map((v) => (
            <g key={v}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="grid" />
              <text x={PAD.l - 4} y={y(v) + 3} textAnchor="end">{Math.round(v)}</text>
            </g>
          ))}
          {ticks(0, maxKm, 4).map((v) => (
            <text key={v} x={x(v)} y={H - 6} textAnchor="middle">{Math.round(v)}</text>
          ))}
          <path d={area} className="area" />
          <path d={line} className="line" />
        </svg>
        <div className="profile-axes">
          <span>m s. n. m.</span>
          <span>km desde la naciente</span>
        </div>
        <table className="panel-table">
          <tbody>
            <tr><td>Tramo continuo cartografiado</td><td className="v">{Math.round(maxKm).toLocaleString("es-AR")} km</td></tr>
            <tr><td>Desnivel</td><td className="v">{Math.round(drop).toLocaleString("es-AR")} m</td></tr>
            <tr><td>Pendiente media</td><td className="v">{(drop / maxKm).toLocaleString("es-AR", { maximumFractionDigits: 2 })} m/km</td></tr>
          </tbody>
        </table>
      </>
    );
  }

  return (
    <div className="panel">
      <button className="close" onClick={onClose} aria-label="Cerrar el perfil del río">×</button>
      <h2>{river}</h2>
      <div className="prov">Perfil longitudinal</div>
      {profile === undefined && <div className="src">Cargando perfil…</div>}
      {profile === null && <div className="src">Sin perfil para este río.</div>}
      {chart}
      <div className="src">
        DEM Copernicus GLO-90 cada 1 km sobre el cauce principal de la red IGN.
        Es un modelo de superficie: sobre ríos anchos mide el espejo de agua.
      </div>
    </div>
  );
}
