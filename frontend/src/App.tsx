import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { fillColorExpression, RiskLevel } from "./map/riskColors";
import { ensoColorExpression, ensoTier } from "./data/ensoSusceptibility";
import { geoColorExpression, GeoEntry, GeoFile, popRadiusExpression } from "./data/geoSusceptibility";
import LayersMenu from "./components/LayersMenu";
import InfoModal from "./components/InfoModal";
import DepartmentPanel, { SelectedDept } from "./components/DepartmentPanel";
import LocatorMap from "./components/LocatorMap";
import ProfilePanel from "./components/ProfilePanel";

const API_URL = import.meta.env.VITE_API_URL ?? "";

type DataMode = "sample" | "live";

export default function App() {
  const mapContainer = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [ready, setReady] = useState(false);
  const [selected, setSelected] = useState<SelectedDept | null>(null);
  const [mode, setMode] = useState<DataMode>("sample");
  const [coverage, setCoverage] = useState<{ withData: number; total: number } | null>(null);
  const [showRisk, setShowRisk] = useState(false);
  const [showEnso, setShowEnso] = useState(true);
  const [showGeo, setShowGeo] = useState(false);
  const [showRivers, setShowRivers] = useState(false);
  const [showPop, setShowPop] = useState(false);
  const [river, setRiver] = useState<string | null>(null);
  const [geo, setGeo] = useState<Record<string, GeoEntry>>({});
  const [showBorders, setShowBorders] = useState(true);
  const [showProvinces, setShowProvinces] = useState(true);
  const [opacity, setOpacity] = useState(0.65);
  const [infoOpen, setInfoOpen] = useState(false);
  const [view, setView] = useState<{ bounds: [number, number, number, number]; zoom: number } | null>(null);
  const [geoDate, setGeoDate] = useState<string | null>(null);

  useEffect(() => {
    if (!mapContainer.current) return;

    const map = new maplibregl.Map({
      container: mapContainer.current,
      // Basemap oficial del IGN (Argenmap): Malvinas, Antártida e Islas del
      // Atlántico Sur como territorio argentino, con toponimia oficial.
      // Variante gris: el color queda reservado para el dato temático.
      style: {
        version: 8,
        sources: {
          argenmap: {
            type: "raster",
            tiles: [
              "https://wms.ign.gob.ar/geoserver/gwc/service/tms/1.0.0/mapabase_gris@EPSG:3857@png/{z}/{x}/{y}.png",
            ],
            tileSize: 256,
            scheme: "tms",
            attribution:
              '<a href="https://www.ign.gob.ar/">Instituto Geográfico Nacional</a>',
          },
        },
        layers: [{ id: "argenmap", type: "raster", source: "argenmap" }],
      },
      center: [-62, -40],
      zoom: 3.4,
      // Créditos de los datos que se dibujan (las licencias CC BY piden
      // citarlos donde se muestran; Open-Meteo pide además el enlace).
      attributionControl: {
        compact: true,
        customAttribution: [
          '<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>',
          '<a href="https://doi.org/10.5270/ESA-c5d3d65">Copernicus DEM © DLR/Airbus, ESA</a>',
          '<a href="https://hub.worldpop.org/">WorldPop</a>',
          '<a href="https://argentina.mapbiomas.org/">MapBiomas Argentina</a>',
          '<a href="https://www.worldclim.org/">WorldClim</a>',
        ],
      },
    });
    mapRef.current = map;
    // Acceso desde la consola para depurar; Vite lo elimina en producción.
    if (import.meta.env.DEV) (window as any).__map = map;
    map.addControl(new maplibregl.NavigationControl(), "top-left");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }), "bottom-left");
    const syncView = () => {
      const b = map.getBounds();
      setView({ bounds: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], zoom: map.getZoom() });
    };
    map.on("moveend", syncView);

    map.on("load", async () => {
      const geo = await (await fetch("/departamentos.geojson")).json();

      // Cada departamento lleva su nivel de susceptibilidad a El Niño: es una
      // capa de contexto, estática y cualitativa, independiente del índice.
      for (const f of geo.features) {
        f.properties.enso_tier = ensoTier(f.properties.department_id);
      }

      // Susceptibilidad geográfica: archivo estático, no depende del backend.
      try {
        const gf: GeoFile = await (await fetch("/geo-susceptibility.json")).json();
        for (const f of geo.features) {
          const g = gf.departments[String(f.properties.department_id)];
          if (g && g.score != null) f.properties.geo_score = g.score;
        }
        setGeo(gf.departments);
        setGeoDate(gf.generated);
        // Un punto por departamento para los símbolos proporcionales.
        map.addSource("pob", {
          type: "geojson",
          data: {
            type: "FeatureCollection",
            features: Object.entries(gf.departments)
              .filter(([, g]) => g.pt && g.raw.population)
              .map(([id, g]) => ({
                type: "Feature" as const,
                properties: { id: Number(id), pop: g.raw.population as number },
                geometry: { type: "Point" as const, coordinates: g.pt as [number, number] },
              }))
              // Los grandes abajo: así los chicos no quedan tapados.
              .sort((a, b) => b.properties.pop - a.properties.pop),
          },
        });
      } catch {
        /* sin archivo: la capa queda en "sin dato" */
      }

      let live = false;
      if (API_URL) {
        try {
          const rows = await (await fetch(`${API_URL}/api/risk/departments`)).json();
          if (Array.isArray(rows) && rows.length > 0) {
            const byId = new Map(rows.map((r: any) => [r.department_id, r]));
            let withData = 0;
            for (const f of geo.features) {
              const r: any = byId.get(f.properties.department_id);
              if (r && r.total_score != null) {
                f.properties.total_score = r.total_score;
                f.properties.risk_level = r.risk_level;
                withData++;
              }
              // Un departamento sin índice queda "sin dato": el geojson no trae
              // puntajes, así que nunca se muestra un número inventado.
            }
            setCoverage({ withData, total: geo.features.length });
            live = true;
          }
        } catch {
          /* backend no disponible: la capa de riesgo queda sin datos */
        }
      }
      setMode(live ? "live" : "sample");

      map.addSource("deptos", { type: "geojson", data: geo });

      // La capa de El Niño va debajo de la de riesgo: si están las dos
      // prendidas, manda el índice.
      map.addLayer({
        id: "enso-fill",
        type: "fill",
        source: "deptos",
        layout: { visibility: "none" },
        paint: { "fill-color": ensoColorExpression as any, "fill-opacity": 0.72 },
      });
      map.addLayer({
        id: "geo-fill",
        type: "fill",
        source: "deptos",
        layout: { visibility: "none" },
        paint: { "fill-color": geoColorExpression as any, "fill-opacity": 0.8 },
      });
      map.addLayer({
        id: "risk-fill",
        type: "fill",
        source: "deptos",
        paint: { "fill-color": fillColorExpression as any, "fill-opacity": 0.65 },
      });
      map.addLayer({
        id: "risk-line",
        type: "line",
        source: "deptos",
        paint: { "line-color": "#0d1117", "line-width": 0.4 },
      });
      // Provincias: unión de los mismos departamentos, así los bordes calzan.
      map.addSource("provincias", { type: "geojson", data: "/provincias.geojson" });
      map.addLayer({
        id: "prov-line",
        type: "line",
        source: "provincias",
        paint: {
          "line-color": "#0d1117",
          "line-width": ["interpolate", ["linear"], ["zoom"], 3, 1.2, 7, 2.2],
        },
      });

      if (map.getSource("pob")) {
        map.addLayer({
          id: "pob-circles",
          type: "circle",
          source: "pob",
          layout: { visibility: "none" },
          paint: {
            "circle-radius": popRadiusExpression as any,
            "circle-color": "#1b2a33",
            "circle-opacity": 0.32,
            "circle-stroke-color": "#fbfaf5",
            "circle-stroke-width": 0.8,
          },
        });
      }

      const pick = (e: maplibregl.MapLayerMouseEvent) => {
        const f = e.features?.[0];
        if (!f) return;
        // MapLibre dispara los clics por orden de registro, no de dibujo: si
        // debajo del cursor hay un río principal, el clic es del río.
        const onRiver = map.getLayer("rios-major") &&
          map.getLayoutProperty("rios-major", "visibility") !== "none" &&
          map.queryRenderedFeatures(e.point, { layers: ["rios-major"] }).length > 0;
        if (onRiver) return;
        setRiver(null);
        const p = f.properties as Record<string, unknown>;
        setSelected({
          department_id: Number(p.department_id),
          name: String(p.name ?? ""),
          province: String(p.province ?? ""),
          total_score: p.total_score == null ? null : Number(p.total_score),
          risk_level: (p.risk_level as RiskLevel) ?? null,
        });
      };
      map.on("click", "risk-fill", pick);
      map.on("click", "enso-fill", pick);
      map.on("click", "geo-fill", pick);

      const hand = (on: boolean) => () =>
        (map.getCanvas().style.cursor = on ? "pointer" : "");
      for (const id of ["risk-fill", "geo-fill", "enso-fill"]) {
        map.on("mouseenter", id, hand(true));
        map.on("mouseleave", id, hand(false));
      }

      setReady(true);
      syncView();
    });

    return () => map.remove();
  }, []);

  // Al abrir/cerrar la columna, el contenedor cambia de tamaño: reajustar el mapa.
  useEffect(() => {
    const m = mapRef.current;
    if (!m) return;
    const t = setTimeout(() => m.resize(), 60);
    return () => clearTimeout(t);
  }, [infoOpen]);

  useEffect(() => {
    const m = mapRef.current;
    if (!m || !ready) return;
    const vis = (id: string, on: boolean) =>
      m.getLayer(id) && m.setLayoutProperty(id, "visibility", on ? "visible" : "none");
    vis("risk-fill", showRisk);
    vis("enso-fill", showEnso);
    vis("geo-fill", showGeo);
    vis("risk-line", showBorders);
    vis("prov-line", showProvinces);

    // Los ríos (~4 MB) se bajan recién la primera vez que se prende la capa.
    if (showRivers && !m.getSource("rios")) {
      m.addSource("rios", { type: "geojson", data: "/rios.geojson" });
      m.addLayer({
        id: "rios-minor",
        type: "line",
        source: "rios",
        minzoom: 6,
        filter: ["!", ["get", "major"]],
        paint: { "line-color": "#2c6fae", "line-width": 0.7, "line-opacity": 0.8 },
      });
      m.addLayer({
        id: "rios-major",
        type: "line",
        source: "rios",
        filter: ["get", "major"],
        paint: {
          "line-color": "#1d5a94",
          "line-width": ["interpolate", ["linear"], ["zoom"], 3, 1, 7, 2.2, 10, 3.5],
        },
      });
      // Tocar un río principal abre su perfil longitudinal.
      m.on("click", "rios-major", (e) => {
        const name = e.features?.[0]?.properties?.name;
        if (!name) return;
        setSelected(null);
        setRiver(String(name));
      });
      m.on("mouseenter", "rios-major", () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", "rios-major", () => (m.getCanvas().style.cursor = ""));
    }
    vis("rios-minor", showRivers);
    vis("rios-major", showRivers);
    vis("pob-circles", showPop);
    // Los círculos siempre arriba de todo, también de los ríos que se agregan tarde.
    if (m.getLayer("pob-circles")) m.moveLayer("pob-circles");
  }, [showRisk, showEnso, showGeo, showRivers, showPop, showBorders, showProvinces, ready]);

  useEffect(() => {
    const m = mapRef.current;
    if (!m || !ready || !m.getLayer("risk-fill")) return;
    m.setPaintProperty("risk-fill", "fill-opacity", opacity);
  }, [opacity, ready]);

  const sinDato = coverage ? coverage.total - coverage.withData : 0;

  return (
    <div className="app">
      <div className="banner">
        <h1 className="wordmark"><b>Riesgo Hídrico</b> <span>Argentina</span></h1>
        <span className="tag">PROTOTIPO</span>
        <span className="note">
          {mode === "sample"
            ? "Índice sin conectar"
            : `Datos en vivo${sinDato > 0 ? ` · ${sinDato} sin dato` : ""}`}
          {" · Proyecto personal y académico, no oficial · No reemplaza alertas oficiales"}
        </span>
        <span className="spacer" />
        <button
          className={"infobtn" + (infoOpen ? " active" : "")}
          onClick={() => setInfoOpen(!infoOpen)}
          aria-expanded={infoOpen}
        >
          Información
        </button>
      </div>

      <div className="body">
        <div className="map-area">
          <div className="map" ref={mapContainer} />

          <LocatorMap view={view?.bounds ?? null} visible={(view?.zoom ?? 0) >= 5} />

          <div className="cartouche" hidden={Boolean(selected || river)}>
            <div><span>Autor</span> Camilo Sol Quiroga · TUSIGyT</div>
            <div><span>Fuentes</span> IGN · Copernicus DEM · WorldPop · WorldClim · MapBiomas · Open-Meteo</div>
            <div><span>SRC</span> WGS 84, visualización Web Mercator (EPSG:3857)</div>
            <div><span>Datos</span> factores {geoDate ?? "—"} · modelo v0.1</div>
          </div>

          <LayersMenu
            showRisk={showRisk}
            setShowRisk={setShowRisk}
            showEnso={showEnso}
            setShowEnso={setShowEnso}
            showGeo={showGeo}
            setShowGeo={setShowGeo}
            showRivers={showRivers}
            setShowRivers={setShowRivers}
            showPop={showPop}
            setShowPop={setShowPop}
            zoom={view?.zoom ?? 3.4}
            showBorders={showBorders}
            setShowBorders={setShowBorders}
            showProvinces={showProvinces}
            setShowProvinces={setShowProvinces}
            opacity={opacity}
            setOpacity={setOpacity}
            hasNoData
          />

          {river && <ProfilePanel river={river} onClose={() => setRiver(null)} />}

          {selected && (
            <DepartmentPanel
              dept={selected}
              geo={geo[String(selected.department_id)] ?? null}
              apiUrl={API_URL}
              live={mode === "live"}
              onClose={() => setSelected(null)}
            />
          )}
        </div>

        <InfoModal open={infoOpen} onClose={() => setInfoOpen(false)} mode={mode} />
      </div>
    </div>
  );
}
