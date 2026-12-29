function shortModel(name) {
  if (!name) return "CLIP";
  const tail = name.split("/").pop();
  return tail.replace("clip-", "CLIP ").replace(/-patch\d+/, "").replace("vit-", "ViT-").replace("base", "B");
}

export default function Header({ mode, health }) {
  const status =
    mode === "live"
      ? { cls: "pill--live", label: `Live · ${shortModel(health?.model)}` }
      : mode === "demo"
        ? { cls: "pill--demo", label: "Demo data" }
        : { cls: "pill--wait", label: "Connecting…" };

  return (
    <header className="header">
      <div className="header__inner">
        <a className="brand" href="/" aria-label="DecorLens home">
          <span className="brand__mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">
              <circle cx="10.5" cy="10.5" r="6" />
              <path d="M15 15l5 5" />
            </svg>
          </span>
          <span className="brand__text">
            Decor<strong>Lens</strong>
          </span>
        </a>
        <div className={`pill ${status.cls}`} role="status">
          <i className="pill__dot" />
          {status.label}
        </div>
      </div>
    </header>
  );
}
