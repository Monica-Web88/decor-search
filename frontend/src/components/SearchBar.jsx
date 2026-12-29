import { useEffect, useRef, useState } from "react";

const K_OPTIONS = [6, 12, 24, 36];

export default function SearchBar({
  query,
  setQuery,
  file,
  setFile,
  onSubmit,
  loading,
  k,
  setK,
  compare,
  setCompare,
  suggestions,
  onSuggestion,
}) {
  const fileInput = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [preview, setPreview] = useState("");

  // Show a thumbnail of the chosen photo and clean up the object URL afterwards.
  useEffect(() => {
    if (!file) {
      setPreview("");
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const acceptFile = (candidate) => {
    if (candidate && candidate.type && candidate.type.startsWith("image/")) setFile(candidate);
  };

  // Allow pasting a screenshot / copied image straight into the page.
  useEffect(() => {
    const onPaste = (event) => {
      const item = [...(event.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
      if (item) acceptFile(item.getAsFile());
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <form
      className={`search ${dragging ? "search--drag" : ""}`}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        acceptFile(event.dataTransfer.files?.[0]);
      }}
    >
      <div className="search__row">
        <span className="search__icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-3.5-3.5" />
          </svg>
        </span>

        <input
          className="search__input"
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={file ? "Add words to refine, e.g. “but in navy blue”" : "Describe what you’re looking for…"}
          aria-label="Search description"
          autoComplete="off"
        />

        {preview && (
          <div className="search__thumb">
            <img src={preview} alt="Your query" />
            <button type="button" aria-label="Remove image" onClick={() => setFile(null)}>
              ×
            </button>
          </div>
        )}

        <button type="button" className="btn btn--ghost" onClick={() => fileInput.current?.click()}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
            <circle cx="12" cy="13" r="3.5" />
          </svg>
          <span className="btn__label">Photo</span>
        </button>
        <input
          ref={fileInput}
          type="file"
          accept="image/*"
          hidden
          onChange={(event) => {
            acceptFile(event.target.files?.[0]);
            event.target.value = "";
          }}
        />

        <button type="submit" className="btn btn--primary" disabled={loading}>
          {loading ? "Searching…" : "Search"}
        </button>
      </div>

      <div className="search__meta">
        <div className="chips" aria-label="Try a search">
          <span className="chips__label">Try</span>
          {suggestions.map((text) => (
            <button key={text} type="button" className="chip chip--button" onClick={() => onSuggestion(text)}>
              {text}
            </button>
          ))}
        </div>

        <div className="options">
          <label className="select">
            <span>Show</span>
            <select value={k} onChange={(event) => setK(Number(event.target.value))}>
              {K_OPTIONS.map((n) => (
                <option key={n} value={n}>
                  {n} results
                </option>
              ))}
            </select>
          </label>
          <label className="switch" title="Run the plain keyword (BM25) baseline next to semantic search">
            <input type="checkbox" checked={compare} onChange={(event) => setCompare(event.target.checked)} />
            <span className="switch__track" />
            <span>Compare with keyword search</span>
          </label>
        </div>
      </div>

      {dragging && <div className="search__drop">Drop an image to search by photo</div>}
    </form>
  );
}
