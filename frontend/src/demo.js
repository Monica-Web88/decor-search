// Demo mode: lets the site work on Vercel with no backend at all.
// It searches the small bundled sample catalog with simple synonym matching - it does NOT use
// CLIP. The UI labels this clearly so nobody mistakes it for the real model.
/** demo.js */

const CATEGORY_WORDS = {
  sofa: ["sofa", "couch", "settee", "loveseat", "sectional"],
  chair: ["chair", "armchair", "seat", "stool"],
  table: ["table", "desk", "tabletop"],
  lamp: ["lamp", "lighting", "lantern"],
  bed: ["bed", "bedframe", "mattress"],
  bookshelf: ["bookshelf", "bookcase", "shelf", "shelves", "shelving"],
  rug: ["rug", "carpet", "mat", "runner"],
  mirror: ["mirror"],
};
const COLOR_WORDS = {
  grey: ["grey", "gray", "charcoal", "silver"],
  beige: ["beige", "cream", "tan", "sand", "neutral"],
  brown: ["brown", "wood", "wooden", "walnut", "oak"],
  blue: ["blue", "sky", "azure"],
  navy: ["navy", "indigo", "midnight"],
  green: ["green", "olive", "sage", "emerald"],
  black: ["black", "ebony"],
  white: ["white", "ivory"],
};
const STYLE_WORDS = {
  modern: ["modern", "contemporary", "minimal", "minimalist", "sleek"],
  rustic: ["rustic", "farmhouse", "country", "cabin"],
  scandinavian: ["scandinavian", "nordic", "scandi", "hygge"],
};
const WEIGHTS = { category: 0.5, color: 0.3, style: 0.2 };

const LOOKUP = new Map();
for (const [field, table] of [
  ["category", CATEGORY_WORDS],
  ["color", COLOR_WORDS],
  ["style", STYLE_WORDS],
]) {
  for (const [value, words] of Object.entries(table)) {
    for (const word of words) LOOKUP.set(word, { field, value });
  }
}

function lookupWord(word) {
  return LOOKUP.get(word) || (word.endsWith("s") ? LOOKUP.get(word.slice(0, -1)) : undefined);
}

export async function loadDemoCatalog() {
  const response = await fetch("/demo/catalog.json");
  if (!response.ok) throw new Error("Could not load the demo catalog.");
  return response.json();
}

function queryPointOf(results) {
  const top = results.slice(0, 5);
  if (!top.length) return null;
  const weights = top.map((r) => Math.max(r.score, 0.001));
  const total = weights.reduce((a, b) => a + b, 0);
  return {
    x: top.reduce((sum, r, i) => sum + r.x * weights[i], 0) / total,
    y: top.reduce((sum, r, i) => sum + r.y * weights[i], 0) / total,
  };
}

function pack(results, queryType) {
  return {
    query_type: queryType,
    method: "demo",
    latency_ms: 1,
    results,
    query_point: queryPointOf(results),
  };
}

export function demoSearchText(items, query, k) {
  const wanted = {};
  for (const word of query.toLowerCase().split(/[^a-z]+/).filter(Boolean)) {
    const hit = lookupWord(word);
    if (hit) (wanted[hit.field] ||= new Set()).add(hit.value);
  }

  const fields = Object.keys(wanted);
  if (!fields.length) {
    const needle = query.toLowerCase().trim();
    const results = items
      .filter((item) => item.title.toLowerCase().includes(needle))
      .slice(0, k)
      .map((item) => ({ ...item, score: 0.5 }));
    return pack(results, "text");
  }

  const totalWeight = fields.reduce((sum, f) => sum + WEIGHTS[f], 0);
  const results = items
    .map((item) => {
      const earned = fields.reduce((sum, f) => sum + (wanted[f].has(item[f]) ? WEIGHTS[f] : 0), 0);
      return { ...item, score: earned / totalWeight };
    })
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id))
    .slice(0, k);
  return pack(results, "text");
}

// ---- Keyword baseline (demo) ---------------------------------------------------------------
// Mirrors the backend's BM25 baseline: it only sees the literal words in a listing's title, so
// "couch" never finds a "Sofa". The "Compare" switch shows it next to the demo matcher.
const STOPWORDS = new Set("a an the of for with and or in on to by at from is it this that photo picture image".split(" "));
const tokenize = (text) => (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter((t) => !STOPWORDS.has(t));

export function demoSearchKeyword(items, query, k) {
  const K1 = 1.5;
  const B = 0.75;
  const docs = items.map((item) => tokenize(item.title));
  const avgLen = docs.reduce((sum, doc) => sum + doc.length, 0) / (docs.length || 1);
  const docFreq = new Map();
  for (const doc of docs) for (const term of new Set(doc)) docFreq.set(term, (docFreq.get(term) || 0) + 1);

  const terms = [...new Set(tokenize(query))];
  const scored = [];
  docs.forEach((doc, i) => {
    let score = 0;
    for (const term of terms) {
      const tf = doc.filter((t) => t === term).length;
      if (!tf) continue;
      const df = docFreq.get(term);
      const idf = Math.log(1 + (docs.length - df + 0.5) / (df + 0.5));
      score += (idf * tf * (K1 + 1)) / (tf + K1 * (1 - B + (B * doc.length) / avgLen));
    }
    if (score > 0) scored.push({ ...items[i], score });
  });
  scored.sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
  return { ...pack(scored.slice(0, k), "text"), method: "keyword" };
}

function hexToRgb(hex) {
  const value = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16));
}

/** Average colour of the non-background pixels of an uploaded photo. */
export async function dominantColorFromFile(file) {
  const bitmap = await createImageBitmap(file);
  const size = 48;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(bitmap, 0, 0, size, size);
  const { data } = ctx.getImageData(0, 0, size, size);

  let r = 0;
  let g = 0;
  let b = 0;
  let n = 0;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] < 128) continue;
    if (data[i] > 235 && data[i + 1] > 235 && data[i + 2] > 235) continue; // white background
    r += data[i];
    g += data[i + 1];
    b += data[i + 2];
    n += 1;
  }
  return n ? [r / n, g / n, b / n] : [240, 240, 240];
}

export function demoSearchColor(items, rgb, k) {
  const maxDistance = Math.sqrt(3 * 255 * 255);
  const results = items
    .map((item) => {
      const [r, g, b] = hexToRgb(item.color_hex);
      const distance = Math.hypot(r - rgb[0], g - rgb[1], b - rgb[2]);
      return { ...item, score: 1 - distance / maxDistance };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, k);
  return pack(results, "image");
}

export function demoSimilar(items, id, k) {
  const target = items.find((item) => item.id === id);
  if (!target) return pack([], "similar");
  const results = items
    .filter((item) => item.id !== id)
    .map((item) => {
      const shared =
        (item.category === target.category ? WEIGHTS.category : 0) +
        (item.color === target.color ? WEIGHTS.color : 0) +
        (item.style === target.style ? WEIGHTS.style : 0);
      const closeness = 1 - Math.min(Math.hypot(item.x - target.x, item.y - target.y) / 0.8, 1);
      return { ...item, score: 0.85 * shared + 0.15 * closeness };
    })
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id))
    .slice(0, k);
  return { ...pack(results, "similar"), query_point: { x: target.x, y: target.y } };
}
