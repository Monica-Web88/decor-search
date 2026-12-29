import { useEffect, useMemo, useRef, useState } from "react";
import * as d3 from "d3";
import { imageUrl } from "../api.js";

const PALETTE = [
  "#0B1F4B", "#1D4ED8", "#38BDF8", "#0E7490", "#6366F1", "#7DD3FC",
  "#2563EB", "#164E63", "#93C5FD", "#4338CA", "#0EA5E9", "#1E3A8A",
];
const HEIGHT = 560;
const PAD = 28;
const COLOR_MODES = [
  { id: "category", label: "Category" },
  { id: "color", label: "Detected color" },
  { id: "style", label: "Style" },
];

export default function EmbeddingMap({ items, results, queryPoint, onSimilar, isDemo }) {
  const wrapRef = useRef(null);
  const svgRef = useRef(null);
  const zoomRef = useRef(null);
  const zoomLevel = useRef(1);
  const applyScale = useRef(() => {});
  const onSimilarRef = useRef(onSimilar);
  onSimilarRef.current = onSimilar;

  const [width, setWidth] = useState(900);
  const [colorBy, setColorBy] = useState("category");
  const [hover, setHover] = useState(null);

  // Keep the SVG as wide as its container.
  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return undefined;
    const observer = new ResizeObserver(([entry]) => {
      setWidth(Math.max(320, Math.floor(entry.contentRect.width)));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const legend = useMemo(() => {
    if (colorBy === "color") return [];
    const keys = [...new Set(items.map((item) => item[colorBy] || "unspecified"))].sort();
    return keys.map((key, n) => ({ key, color: PALETTE[n % PALETTE.length] }));
  }, [items, colorBy]);

  const colorOf = useMemo(() => {
    if (colorBy === "color") return (d) => d.color_hex;
    const lookup = new Map(legend.map((entry) => [entry.key, entry.color]));
    return (d) => lookup.get(d[colorBy] || "unspecified");
  }, [legend, colorBy]);

  const scales = useMemo(
    () => ({
      x: d3.scaleLinear().domain([0, 1]).range([PAD, width - PAD]),
      y: d3.scaleLinear().domain([0, 1]).range([HEIGHT - PAD, PAD]),
    }),
    [width]
  );

  // 1) Base layer: one dot per product, plus zoom / pan.
  useEffect(() => {
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();
    const { x, y } = scales;

    const root = svg.append("g").attr("class", "zoom-layer");
    const place = (event, d) => {
      const box = wrapRef.current.getBoundingClientRect();
      setHover({ item: d, x: event.clientX - box.left, y: event.clientY - box.top });
    };

    root
      .append("g")
      .attr("class", "dots")
      .selectAll("circle")
      .data(items, (d) => d.id)
      .join("circle")
      .attr("class", "dot")
      .attr("cx", (d) => x(d.x))
      .attr("cy", (d) => y(d.y))
      .attr("r", 4)
      .attr("fill", colorOf)
      .on("mouseenter", place)
      .on("mousemove", place)
      .on("mouseleave", () => setHover(null))
      .on("click", (event, d) => onSimilarRef.current(d));

    root.append("g").attr("class", "overlay");

    applyScale.current = (k) => {
      const s = 1 / Math.sqrt(k);
      svg.selectAll(".dot").attr("r", 4 * s);
      svg.selectAll(".hit-ring").attr("r", 9 * s);
      svg.selectAll(".q-core").attr("r", 7 * s);
      svg.selectAll(".q-pulse").attr("r", 16 * s);
    };

    const behavior = d3
      .zoom()
      .scaleExtent([1, 12])
      .translateExtent([[0, 0], [width, HEIGHT]])
      .extent([[0, 0], [width, HEIGHT]])
      .on("zoom", (event) => {
        root.attr("transform", event.transform);
        zoomLevel.current = event.transform.k;
        applyScale.current(event.transform.k);
      });
    svg.call(behavior);
    zoomRef.current = behavior;
    zoomLevel.current = 1;
  }, [items, scales, colorOf, width]);

  // 2) Overlay: highlight the results and where the query lands.
  useEffect(() => {
    const svg = d3.select(svgRef.current);
    const { x, y } = scales;
    const resultIds = new Set(results.map((r) => r.id));
    const hasResults = resultIds.size > 0;

    svg.selectAll(".dot").attr("opacity", (d) => (!hasResults ? 0.85 : resultIds.has(d.id) ? 1 : 0.16));
    svg.selectAll(".dot").filter((d) => resultIds.has(d.id)).raise();

    const overlay = svg.select(".overlay");
    overlay.selectAll("*").remove();

    if (hasResults) {
      const byId = new Map(items.map((item) => [item.id, item]));
      const hits = results.map((r) => byId.get(r.id)).filter(Boolean);

      if (queryPoint) {
        overlay
          .append("g")
          .selectAll("line")
          .data(hits)
          .join("line")
          .attr("class", "link")
          .attr("x1", x(queryPoint.x))
          .attr("y1", y(queryPoint.y))
          .attr("x2", (d) => x(d.x))
          .attr("y2", (d) => y(d.y));
      }

      overlay
        .append("g")
        .selectAll("circle")
        .data(hits)
        .join("circle")
        .attr("class", "hit-ring")
        .attr("cx", (d) => x(d.x))
        .attr("cy", (d) => y(d.y));

      if (queryPoint) {
        overlay.append("circle").attr("class", "q-pulse").attr("cx", x(queryPoint.x)).attr("cy", y(queryPoint.y));
        overlay.append("circle").attr("class", "q-core").attr("cx", x(queryPoint.x)).attr("cy", y(queryPoint.y));
      }
    }
    applyScale.current(zoomLevel.current);
  }, [items, results, queryPoint, scales, colorOf, width]);

  const resetZoom = () => {
    if (!zoomRef.current) return;
    d3.select(svgRef.current).transition().duration(450).call(zoomRef.current.transform, d3.zoomIdentity);
  };

  const tooltipSide = hover && hover.x > width - 230 ? "left" : "right";

  return (
    <section className="map-card">
      <div className="map-card__head">
        <div>
          <h2>Embedding map</h2>
          <p>
            Every dot is a product. Items that look alike sit close together.
            {queryPoint ? " The pulsing marker shows where your query lands." : " Run a search to see where it lands."}
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Color dots by">
          {COLOR_MODES.map((option) => (
            <button
              key={option.id}
              type="button"
              className={colorBy === option.id ? "is-active" : ""}
              onClick={() => setColorBy(option.id)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="map-wrap" ref={wrapRef}>
        <svg ref={svgRef} width={width} height={HEIGHT} viewBox={`0 0 ${width} ${HEIGHT}`} role="img" aria-label="2D map of all products" />
        <button type="button" className="map-reset" onClick={resetZoom}>
          Reset view
        </button>

        {hover && (
          <div className={`map-tip map-tip--${tooltipSide}`} style={{ left: hover.x, top: hover.y }}>
            <img src={imageUrl(hover.item.image)} alt="" />
            <div>
              <strong>{hover.item.title}</strong>
              <span>
                {hover.item.category} · {hover.item.color}
                {hover.item.style ? ` · ${hover.item.style}` : ""}
              </span>
              <em>Click to find similar</em>
            </div>
          </div>
        )}
      </div>

      <div className="map-card__foot">
        {colorBy === "color" ? (
          <span className="muted">Dot color = the item&apos;s detected dominant color.</span>
        ) : (
          <ul className="legend">
            {legend.map((entry) => (
              <li key={entry.key}>
                <i style={{ background: entry.color }} />
                {entry.key}
              </li>
            ))}
          </ul>
        )}
        <span className="muted">Scroll to zoom · drag to pan{isDemo ? " · demo layout (hand-placed clusters, not UMAP)" : ""}</span>
      </div>
    </section>
  );
}
