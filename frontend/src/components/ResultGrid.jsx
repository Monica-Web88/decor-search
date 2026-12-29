import { imageUrl } from "../api.js";

function Tile({ item, index, topScore, scoreLabel, onSimilar }) {
  const hasScore = typeof item.score === "number";
  const pct = hasScore && topScore > 0 ? Math.max(4, Math.round((item.score / topScore) * 100)) : null;

  return (
    <article className="tile" style={{ "--i": index }} tabIndex={0}>
      <div className="tile__media">
        <img src={imageUrl(item.image)} alt={item.title} loading="lazy" draggable="false" />
        {hasScore && <span className="tile__rank">#{index + 1}</span>}
        <div className="tile__overlay">
          <button type="button" className="btn btn--light" onClick={() => onSimilar(item)}>
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="6.5" />
              <path d="M20 20l-4-4" />
            </svg>
            Find similar
          </button>
        </div>
      </div>
      <div className="tile__body">
        <h3 className="tile__title" title={item.title}>
          {item.title}
        </h3>
        <div className="tile__chips">
          <span className="chip">{item.category}</span>
          <span className="chip chip--color">
            <i style={{ background: item.color_hex }} />
            {item.color}
          </span>
          {item.style && <span className="chip chip--soft">{item.style}</span>}
        </div>
        {hasScore && (
          <div className="tile__score" title={`${scoreLabel} ${item.score.toFixed(3)}`}>
            <div className="bar">
              <span style={{ width: `${pct}%` }} />
            </div>
            <span className="tile__pct">{pct}%</span>
          </div>
        )}
      </div>
    </article>
  );
}

function SkeletonTile({ index }) {
  return (
    <div className="tile tile--skeleton" style={{ "--i": index }} aria-hidden="true">
      <div className="tile__media shimmer" />
      <div className="tile__body">
        <div className="shimmer line line--lg" />
        <div className="shimmer line" />
      </div>
    </div>
  );
}

export default function ResultGrid({
  items,
  animKey = 0,
  loading = false,
  dense = false,
  scoreLabel = "Match",
  emptyMessage = "No results.",
  onSimilar,
}) {
  if (loading && !items.length) {
    return (
      <div className={`grid ${dense ? "grid--dense" : ""}`}>
        {Array.from({ length: dense ? 4 : 8 }, (_, n) => (
          <SkeletonTile key={n} index={n} />
        ))}
      </div>
    );
  }

  if (!items.length) {
    return <div className="empty">{emptyMessage}</div>;
  }

  const topScore = items.reduce((max, item) => (typeof item.score === "number" ? Math.max(max, item.score) : max), 0);

  return (
    <div className={`grid ${dense ? "grid--dense" : ""}`}>
      {items.map((item, index) => (
        <Tile
          key={`${animKey}-${item.id}`}
          item={item}
          index={index}
          topScore={topScore}
          scoreLabel={scoreLabel}
          onSimilar={onSimilar}
        />
      ))}
    </div>
  );
}
