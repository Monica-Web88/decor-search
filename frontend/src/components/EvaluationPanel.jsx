const pct = (value) => `${(value * 100).toFixed(1)}%`;

function EmptyState({ title, children }) {
  return (
    <div className="panel panel--empty">
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

function MetricChart({ title, subtitle, ks, semantic, keyword }) {
  const values = ks.flatMap((k) => [semantic[String(k)], keyword[String(k)]]);
  const max = Math.max(...values, 0.0001);

  return (
    <div className="panel">
      <h3>{title}</h3>
      <p className="muted">{subtitle}</p>
      <div className="metric">
        {ks.map((k) => (
          <div className="metric__group" key={k}>
            <span className="metric__k">@{k}</span>
            <div className="metric__bars">
              {[
                { label: "Semantic (CLIP)", value: semantic[String(k)], cls: "bar-fill--semantic" },
                { label: "Keyword (BM25)", value: keyword[String(k)], cls: "bar-fill--keyword" },
              ].map((row) => (
                <div className="metric__row" key={row.label} title={row.label}>
                  <div className="metric__track">
                    <span className={`metric__fill ${row.cls}`} style={{ width: `${(row.value / max) * 100}%` }} />
                  </div>
                  <b>{pct(row.value)}</b>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function EvaluationPanel({ data, mode }) {
  if (mode !== "live") {
    return (
      <EmptyState title="Evaluation needs the live backend">
        Precision@k and recall@k are computed against the real CLIP index. Connect the FastAPI backend (set{" "}
        <code>VITE_API_URL</code>) and run <code>python -m scripts.evaluate</code> to see the comparison here.
      </EmptyState>
    );
  }
  if (!data || !data.available) {
    return (
      <EmptyState title="No evaluation results yet">
        Run <code>python -m scripts.evaluate</code> in the backend folder, then redeploy or restart the API. The results
        will appear here automatically.
      </EmptyState>
    );
  }

  const { ks, semantic, keyword } = data;
  const bestK = String(ks[ks.length - 1]);
  const recallDelta = (semantic.recall[bestK] - keyword.recall[bestK]) * 100;
  const precisionDelta = (semantic.precision[bestK] - keyword.precision[bestK]) * 100;
  const sign = (n) => (n >= 0 ? "+" : "−");

  return (
    <div className="eval">
      <div className="kpis">
        <div className="kpi">
          <span>Recall@{bestK}</span>
          <strong>
            {pct(keyword.recall[bestK])} <i>→</i> {pct(semantic.recall[bestK])}
          </strong>
          <em className={recallDelta >= 0 ? "up" : "down"}>
            {sign(recallDelta)}
            {Math.abs(recallDelta).toFixed(1)} pts vs keyword
          </em>
        </div>
        <div className="kpi">
          <span>Precision@{bestK}</span>
          <strong>
            {pct(keyword.precision[bestK])} <i>→</i> {pct(semantic.precision[bestK])}
          </strong>
          <em className={precisionDelta >= 0 ? "up" : "down"}>
            {sign(precisionDelta)}
            {Math.abs(precisionDelta).toFixed(1)} pts vs keyword
          </em>
        </div>
        <div className="kpi">
          <span>Test set</span>
          <strong>{data.num_queries} queries</strong>
          <em className="neutral">{data.catalog_size} products</em>
        </div>
      </div>

      <div className="eval__charts">
        <MetricChart title="Precision@k" subtitle="Of the top k results, how many were correct?" ks={ks} semantic={semantic.precision} keyword={keyword.precision} />
        <MetricChart title="Recall@k" subtitle="Of all correct items, how many appeared in the top k?" ks={ks} semantic={semantic.recall} keyword={keyword.recall} />
      </div>

      <div className="panel">
        <h3>Where semantic search helps most</h3>
        <p className="muted">Queries with the biggest recall@10 gain over the keyword baseline.</p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Query</th>
                <th>Relevant items</th>
                <th>Keyword recall@10</th>
                <th>Semantic recall@10</th>
              </tr>
            </thead>
            <tbody>
              {(data.per_query || []).slice(0, 10).map((row) => (
                <tr key={row.query}>
                  <td>{row.query}</td>
                  <td>{row.relevant}</td>
                  <td>{pct(row.keyword["recall@10"])}</td>
                  <td>
                    <b>{pct(row.semantic["recall@10"])}</b>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <p className="muted eval__note">
        {data.notes} Model: <code>{data.model}</code>. Generated {new Date(data.generated_at).toLocaleDateString()}.
      </p>
    </div>
  );
}
