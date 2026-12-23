import { useEffect, useRef } from "react";
import L from "leaflet";

export default function Map({ places }) {
  const box = useRef(null);
  const state = useRef({});

  useEffect(() => {
    const map = L.map(box.current).setView([16.854, 74.581], 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    state.current = { map, layer: L.layerGroup().addTo(map) };
    return () => map.remove();
  }, []);

  useEffect(() => {
    const { layer } = state.current;
    layer.clearLayers();
    places.forEach((p) => {
      const label = document.createElement("span");
      label.textContent = p.label; // plain text, so names cannot inject HTML
      L.circleMarker([p.lat, p.lng], {
        radius: p.type === "bank" ? 10 : 6,
        color: p.type === "bank" ? "#be123c" : "#1d4ed8",
        fillOpacity: 0.7,
      }).bindPopup(label).addTo(layer);
    });
  }, [places]);

  return (
    <div className="card">
      <h2 className="title">Map</h2>
      <div ref={box} className="relative z-0 h-72 rounded-lg" />
      <p className="mt-2 text-xs text-slate-500">Red: blood banks. Blue: approximate donor areas (coordinator only).</p>
    </div>
  );
}
