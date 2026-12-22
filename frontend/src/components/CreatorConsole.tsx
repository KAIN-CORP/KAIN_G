import React, { useState } from 'react';
import { Send, TerminalSquare } from 'lucide-react';
import { apiPost } from '../api/client';
import { ConsoleResponse } from '../types';

const EXAMPLES = [
  'Show me the oldest organism.',
  'Show me the most successful resource-gathering strategy.',
  'Compare the genetic characteristics of generations 0 and 1.',
  'Give the civilization a new mathematical challenge.',
  'Show me what they discovered today.',
];

export const CreatorConsole: React.FC<{ onError?: (msg: string | null) => void }> = ({ onError }) => {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ConsoleResponse | null>(null);

  const submit = async (text?: string) => {
    const q = (text ?? query).trim();
    if (!q) return;
    setLoading(true);
    try {
      onError?.(null);
      const res = await apiPost<ConsoleResponse>('/api/console/query', { query: q });
      setResult(res);
      if (!text) setQuery('');
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card" style={{ padding: 10 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <TerminalSquare size={15} color="#38bdf8" />
        <input
          style={{ flex: 1 }}
          placeholder="Creator Console — ask e.g. 'Show me the oldest organism.' or 'Build me an application for stats'"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submit()}
        />
        <button className="btn btn-cyan" onClick={() => submit()} disabled={loading}>
          <Send size={13} /> {loading ? 'Running...' : 'Execute'}
        </button>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 7 }}>
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            className="btn"
            style={{ fontSize: 10.5, padding: '3px 8px', color: 'var(--text-muted)' }}
            onClick={() => submit(ex)}
          >
            {ex}
          </button>
        ))}
      </div>

      {result && (
        <div style={{ marginTop: 9, padding: 9, background: 'rgba(6, 11, 20, 0.9)', borderRadius: 6, border: '1px solid var(--border-subtle)' }}>
          <div style={{ fontSize: 12.5, color: 'var(--text-primary)', marginBottom: 6 }}>{result.answer}</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {result.trace.map((t, idx) => (
              <span key={idx} className="pill" title={t.summary}>
                {t.agent} · {t.tool}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
