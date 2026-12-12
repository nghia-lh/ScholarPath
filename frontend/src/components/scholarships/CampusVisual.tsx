import { useState, type CSSProperties } from "react";
import { resolveCampus } from "../../utils/campusMedia";

type Institution = { university?: string; provider?: string; name?: string };

export function CampusVisual({ institution, hero = false }: { institution: Institution; hero?: boolean }) {
  const campus = resolveCampus(institution);
  const name = institution.university || institution.provider || institution.name || "Scholarship provider";
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const hasPhoto = !!campus && !failed && loaded;
  return <div className={`sp-campus ${hero ? "sp-campus--hero" : "sp-campus--thumbnail"} ${hasPhoto ? "sp-campus--photo" : ""}`} style={{"--campus-color": campus?.color ?? "#304d67"} as CSSProperties} data-campus={campus?.key ?? "unmapped"}>
    {campus && !failed && <img src={`${import.meta.env.BASE_URL}campus/${campus.key}.jpg`} alt={hero ? `${campus.name} campus` : ""} loading={hero ? "eager" : "lazy"} decoding="async" onLoad={() => setLoaded(true)} onError={() => setFailed(true)} />}
    <div className="sp-campus-label"><span>{hero ? "Institution" : ""}</span><strong>{hero ? (campus?.name || name) : (campus?.short || name)}</strong></div>
    {hero && !hasPhoto && <span className="sp-campus-credit sp-campus-fallback" role="status">{campus && !failed ? "Loading campus photo…" : "Campus photo unavailable · institution shown"}</span>}
    {hero && hasPhoto && campus && <a className="sp-campus-credit" href={campus.source} target="_blank" rel="noopener noreferrer" title={`${campus.author} · ${campus.license}; cropped to fit`}>Photo: {campus.author} · {campus.license} ↗</a>}
  </div>;
}

export function DiscoveryIcon({name}: {name: "pin" | "degree" | "funding" | "search" | "bookmark"}) {
  return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {name === "pin" && <><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></>}
    {name === "degree" && <><path d="m2 9 10-5 10 5-10 5L2 9Z"/><path d="M6 11v6c4 3 8 3 12 0v-6M22 9v7"/></>}
    {name === "funding" && <><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18M7 15h3"/></>}
    {name === "search" && <><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></>}
    {name === "bookmark" && <path d="M6 3h12v18l-6-4-6 4V3Z"/>}
  </svg>;
}
