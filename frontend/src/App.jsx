/** App.jsx */

import { useCallback, useEffect, useMemo, useState } from "react";
import Header from "./components/Header.jsx";
import SearchBar from "./components/SearchBar.jsx";
import ResultGrid from "./components/ResultGrid.jsx";
import EmbeddingMap from "./components/EmbeddingMap.jsx";
import EvaluationPanel from "./components/EvaluationPanel.jsx";
import { HAS_BACKEND_URL, checkHealth, fetchCatalog, fetchEvaluation, searchLive, similarLive } from "./api.js";
import {
  demoSearchColor,
  demoSearchKeyword,
  demoSearchText,
  demoSimilar,
  dominantColorFromFile,
  loadDemoCatalog,
} from "./demo.js";

const SUGGESTIONS = ["a cozy grey sofa", "modern navy chair", "rustic wooden table", "scandinavian floor lamp", "round mirror"];
const TABS = [
  { id: "results", label: "Results" },
  { id: "map", label: "Embedding map" },
  { id: "evaluation", label: "Evaluation" },
];

/** A varied starter selection: round-robin across categories. */
function pickFeatured(items, count) {
  const byCategory = new Map();
  for (const item of items) {
    if (!byCategory.has(item.category)) byCategory.set(item.category, []);
    byCategory.get(item.category).push(item);
  }
  const lists = [...byCategory.values()];
  const picked = [];
  for (let round = 0; picked.length < count && round < 50; round += 1) {
    for (const list of lists) {
      if (list[round] && picked.length < count) picked.push(list[round]);
    }
  }
  return picked;
}

function describe(response, query) {
  if (!response) return "";
  if (response.anchor) return `Similar to “${response.anchor.title}”`;
  if (response.query_type === "hybrid") return `Photo + “${query}”`;
  if (response.query_type === "image") return "Matches for your photo";
  return `Results for “${query}”`;
}

export default function App() {
  const [mode, setMode] = useState("connecting"); // connecting | live | demo
  const [health, setHealth] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [evaluation, setEvaluation] = useState(null);

  const [query, setQuery] = useState("");
  const [file, setFile] = useState(null);
  const [k, setK] = useState(12);
  const [compare, setCompare] = useState(false);

  const [tab, setTab] = useState("results");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [semantic, setSemantic] = useState(null);
  const [keyword, setKeyword] = useState(null);
  const [searchId, setSearchId] = useState(0);
  const [submitted, setSubmitted] = useState({ query: "", file: null });

  // Connect to the backend if one is configured; otherwise (or on failure) fall back to demo mode.
  const bootstrap = useCallback(async () => {
    setMode("connecting");
    setError("");
    setSemantic(null);
    setKeyword(null);

    const healthy = await checkHealth();
    if (healthy) {
      try {
        const data = await fetchCatalog();
        setCatalog(data.items);
        setHealth(healthy);
        setMode("live");
        fetchEvaluation().then(setEvaluation);
        return;
      } catch {
        /* fall through to demo mode */
      }
    }

    try {
      const demo = await loadDemoCatalog();
      setCatalog(demo.items);
    } catch (err) {
      setError(err.message || "Could not load the demo catalog.");
    }
    setMode("demo");
  }, []);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const featured = useMemo(() => pickFeatured(catalog, 12), [catalog]);

  const finish = (response, extra = {}) => {
    setSemantic({ ...response, ...extra });
    setSearchId((n) => n + 1);
  };

  const runSearch = useCallback(
    async (override) => {
      const text = (override && "query" in override ? override.query : query).trim();
      const photo = override && "file" in override ? override.file : file;
      if (!text && !photo) {
        setError("Type a description or add a photo first.");
        return;
      }

      setLoading(true);
      setError("");
      setTab("results");
      setSubmitted({ query: text, file: photo });
      try {
        if (mode === "live") {
          const main = await searchLive({ query: text, file: photo, k });
          finish(main);
          if (compare && text && !photo) setKeyword(await searchLive({ query: text, k, mode: "keyword" }));
          else setKeyword(null);
        } else {
          const response =
            photo && !text
              ? demoSearchColor(catalog, await dominantColorFromFile(photo), k)
              : demoSearchText(catalog, text, k);
          finish(response);
          setKeyword(compare && text && !photo ? demoSearchKeyword(catalog, text, k) : null);
        }
      } catch (err) {
        setError(err.message || "Something went wrong. Please try again.");
      } finally {
        setLoading(false);
      }
    },
    [mode, query, file, k, compare, catalog]
  );

  const findSimilar = useCallback(
    async (item) => {
      setLoading(true);
      setError("");
      setTab("results");
      setQuery("");
      setFile(null);
      setKeyword(null);
      try {
        const response = mode === "live" ? await similarLive(item.id, k) : demoSimilar(catalog, item.id, k);
        finish(response, { anchor: item });
        window.scrollTo({ top: 0, behavior: "smooth" });
      } catch (err) {
        setError(err.message || "Could not load similar items.");
      } finally {
        setLoading(false);
      }
    },
    [mode, k, catalog]
  );

  // Flipping the switch applies to the search that is already on screen, not just the next one.
  const toggleCompare = useCallback(
    async (next) => {
      setCompare(next);
      if (!next) {
        setKeyword(null);
        return;
      }
      const text = submitted.query;
      if (!semantic || !text || submitted.file || semantic.anchor) return;
      try {
        setKeyword(
          mode === "live" ? await searchLive({ query: text, k, mode: "keyword" }) : demoSearchKeyword(catalog, text, k)
        );
      } catch (err) {
        setError(err.message || "Could not run the keyword baseline.");
      }
    },
    [mode, semantic, submitted, k, catalog]
  );

  const runSuggestion = (text) => {
    setQuery(text);
    setFile(null);
    runSearch({ query: text, file: null });
  };

  const showCompare = compare && keyword;
  const results = semantic ? semantic.results : [];
  const scoreLabel = semantic && semantic.method === "keyword" ? "BM25" : "Match";

  return (
    <div className="app">
      <Header mode={mode} health={health} />

      <main>
        <section className="hero">
          <div className="hero__glow hero__glow--a" />
          <div className="hero__glow hero__glow--b" />
          <div className="container hero__inner">
            <p className="eyebrow">Semantic visual search</p>
            <h1>
              Find furniture by <span>how it looks</span>, not what it&apos;s tagged.
            </h1>
            <p className="lede">
              Describe a style in plain words or drop in a photo. DecorLens matches meaning, so “couch” finds sofas
              and a snapshot finds its look-alikes.
            </p>
            <SearchBar
              query={query}
              setQuery={setQuery}
              file={file}
              setFile={setFile}
              onSubmit={() => runSearch()}
              loading={loading}
              k={k}
              setK={setK}
              compare={compare}
              setCompare={toggleCompare}
              suggestions={SUGGESTIONS}
              onSuggestion={runSuggestion}
            />
            {error && (
              <div className="alert" role="alert">
                {error}
              </div>
            )}
          </div>
        </section>

        <div className="container">
          {mode === "demo" && (
            <div className="banner">
              <div>
                <strong>Demo mode.</strong> Showing a small sample catalog with simple synonym matching, not the CLIP
                model.{" "}
                {HAS_BACKEND_URL
                  ? "The AI backend couldn’t be reached (free hosts can take a minute to wake up)."
                  : "Set VITE_API_URL to connect the real backend."}
              </div>
              {HAS_BACKEND_URL && (
                <button type="button" className="btn btn--small" onClick={bootstrap}>
                  Retry connection
                </button>
              )}
            </div>
          )}
          {mode === "connecting" && (
            <div className="banner banner--wait">
              <div className="spinner" />
              <div>Connecting to the AI backend… free hosts can take up to a minute to wake up.</div>
            </div>
          )}

          <nav className="tabs" aria-label="Sections">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={tab === item.id ? "is-active" : ""}
                onClick={() => setTab(item.id)}
              >
                {item.label}
              </button>
            ))}
          </nav>

          {tab === "results" && (
            <section className="results">
              <div className="results__head">
                <div>
                  <h2>{semantic ? describe(semantic, submitted.query) : "Featured pieces"}</h2>
                  <p className="muted">
                    {semantic
                      ? `${results.length} result${results.length === 1 ? "" : "s"} · ${semantic.latency_ms} ms · ${
                          semantic.method === "clip" ? "CLIP + FAISS" : semantic.method === "keyword" ? "keyword" : "demo matching"
                        }`
                      : "Search above, or hover a tile and choose “Find similar”."}
                  </p>
                </div>
              </div>

              {showCompare ? (
                <div className="compare">
                  <div className="compare__col">
                    <div className="compare__title compare__title--semantic">
                      {mode === "live" ? "CLIP semantic search" : "Demo semantic matching"}
                    </div>
                    <ResultGrid items={results} animKey={searchId} dense scoreLabel="Match" onSimilar={findSimilar} emptyMessage="No results." />
                  </div>
                  <div className="compare__col">
                    <div className="compare__title">Keyword baseline (BM25)</div>
                    <ResultGrid
                      items={keyword.results}
                      animKey={searchId}
                      dense
                      scoreLabel="BM25"
                      onSimilar={findSimilar}
                      emptyMessage="No keyword matches. None of the words in your query appear in any listing."
                    />
                  </div>
                </div>
              ) : (
                <ResultGrid
                  items={semantic ? results : featured}
                  animKey={semantic ? searchId : 0}
                  loading={loading || mode === "connecting"}
                  scoreLabel={scoreLabel}
                  onSimilar={findSimilar}
                  emptyMessage="No matches found. Try different words or another photo."
                />
              )}
            </section>
          )}

          {tab === "map" && (
            <EmbeddingMap
              items={catalog}
              results={results}
              queryPoint={semantic ? semantic.query_point : null}
              onSimilar={findSimilar}
              isDemo={mode !== "live"}
            />
          )}

          {tab === "evaluation" && <EvaluationPanel data={evaluation} mode={mode} />}
        </div>
      </main>

      <footer className="footer">
        <div className="container">
          Built with CLIP · FAISS · UMAP · FastAPI · React · D3. Final-year project, MS Data Science.
        </div>
      </footer>
    </div>
  );
}
