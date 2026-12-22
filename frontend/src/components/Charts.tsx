import React from 'react';

interface SeriesChartProps {
  title: string;
  data: Array<Record<string, number>>;
  xKey: string;
  series: Array<{ key: string; label: string; color: string }>;
  height?: number;
}

export const MultiLineChart: React.FC<SeriesChartProps> = ({
  title,
  data,
  xKey,
  series,
  height = 165,
}) => {
  const width = 460;
  const pad = { top: 14, right: 16, bottom: 24, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  if (!data || data.length < 2) {
    return (
      <div className="card">
        <div className="card-title">{title}</div>
        <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
          Collecting telemetry samples...
        </div>
      </div>
    );
  }

  const allVals = series.flatMap((s) => data.map((d) => Number(d[s.key] ?? 0)));
  const minY = Math.min(...allVals);
  const maxY = Math.max(...allVals);
  const spanY = maxY - minY || 1;

  return (
    <div className="card">
      <div className="card-title">
        <span>{title}</span>
        <span style={{ display: 'flex', gap: 10 }}>
          {series.map((s) => (
            <span key={s.key} style={{ color: s.color, fontSize: 10.5 }}>
              ● {s.label} ({Number(data[data.length - 1]?.[s.key] ?? 0).toFixed(2)})
            </span>
          ))}
        </span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: '100%', height }}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = pad.top + plotH * (1 - t);
          const v = minY + spanY * t;
          return (
            <g key={t}>
              <line x1={pad.left} y1={y} x2={width - pad.right} y2={y} stroke="rgba(255,255,255,0.07)" strokeWidth="1" />
              <text x={pad.left - 6} y={y + 3} textAnchor="end" fill="#8b9bb4" fontSize="9" fontFamily="monospace">
                {v >= 100 ? v.toFixed(0) : v.toFixed(2)}
              </text>
            </g>
          );
        })}
        {series.map((s) => {
          const pts = data
            .map((d, i) => {
              const x = pad.left + (i / (data.length - 1)) * plotW;
              const y = pad.top + plotH - ((Number(d[s.key] ?? 0) - minY) / spanY) * plotH;
              return `${x.toFixed(1)},${y.toFixed(1)}`;
            })
            .join(' ');
          return <polyline key={s.key} fill="none" stroke={s.color} strokeWidth="2" points={pts} />;
        })}
        <text x={pad.left} y={height - 6} fill="#8b9bb4" fontSize="9" fontFamily="monospace">
          t={data[0]?.[xKey]}
        </text>
        <text x={width - pad.right} y={height - 6} textAnchor="end" fill="#8b9bb4" fontSize="9" fontFamily="monospace">
          t={data[data.length - 1]?.[xKey]}
        </text>
      </svg>
    </div>
  );
};

interface BarChartProps {
  title: string;
  entries: Array<{ label: string; value: number; color?: string }>;
  height?: number;
}

export const BarChart: React.FC<BarChartProps> = ({ title, entries, height = 165 }) => {
  const maxV = Math.max(1e-6, ...entries.map((e) => e.value));
  return (
    <div className="card">
      <div className="card-title">{title}</div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: height, overflowY: 'auto' }}>
        {entries.length === 0 ? (
          <div style={{ color: 'var(--text-muted)' }}>No data recorded yet.</div>
        ) : (
          entries.map((e) => (
            <div key={e.label} style={{ display: 'grid', gridTemplateColumns: '125px 1fr 56px', alignItems: 'center', gap: 8 }}>
              <span className="mono" style={{ fontSize: 11, color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {e.label}
              </span>
              <div style={{ height: 9, background: 'rgba(255,255,255,0.06)', borderRadius: 4, overflow: 'hidden' }}>
                <div
                  style={{
                    height: '100%',
                    width: `${Math.min(100, (e.value / maxV) * 100)}%`,
                    background: e.color || 'var(--accent-cyan)',
                    borderRadius: 4,
                  }}
                />
              </div>
              <span className="mono" style={{ fontSize: 11, textAlign: 'right' }}>
                {Number.isInteger(e.value) ? e.value : e.value.toFixed(3)}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
