import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { DashboardSnapshot } from '../../types';
import { BarChart, MultiLineChart } from '../Charts';

interface GeneticsResponse {
  diversity: {
    diversity_index: number;
    trait_means: Record<string, number>;
    trait_stds: Record<string, number>;
  };
  sample_scatter: Array<{
    id: string;
    generation: number;
    movement_speed: number;
    energy_efficiency: number;
    cooperation_tendency: number;
    risk_preference: number;
    learning_rate: number;
    fitness: number;
  }>;
}

export const GeneticsView: React.FC<{ summary: DashboardSnapshot | null }> = ({ summary }) => {
  const [data, setData] = useState<GeneticsResponse | null>(null);

  useEffect(() => {
    const load = () => apiGet<GeneticsResponse>('/api/genetics').then(setData).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, []);

  const means = Object.entries(data?.diversity.trait_means ?? {}).map(([label, value]) => ({
    label,
    value,
    color: '#38bdf8',
  }));
  const stds = Object.entries(data?.diversity.trait_stds ?? {}).map(([label, value]) => ({
    label,
    value,
    color: '#f59e0b',
  }));
  const metrics = (summary?.tick_metrics ?? []) as unknown as Array<Record<string, number>>;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Population Genetic Diversity</div>
          <div className="kpi-val" style={{ color: 'var(--accent-cyan)' }}>
            {(data?.diversity.diversity_index ?? 0).toFixed(4)}
          </div>
          <div className="kpi-sub">Normalized multi-locus std index [0..1]</div>
        </div>
        <div className="card">
          <div className="card-title">Mean Energy Efficiency</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>
            {(data?.diversity.trait_means?.energy_efficiency ?? 0).toFixed(3)}
          </div>
          <div className="kpi-sub">Reduces basal metabolic cost</div>
        </div>
        <div className="card">
          <div className="card-title">Mean Cooperation</div>
          <div className="kpi-val" style={{ color: 'var(--accent-violet)' }}>
            {(data?.diversity.trait_means?.cooperation_tendency ?? 0).toFixed(3)}
          </div>
          <div className="kpi-sub">Drives mutual resource synergy</div>
        </div>
      </div>

      <div className="grid-2">
        <BarChart title="Population Mean Genetic Traits" entries={means} height={250} />
        <BarChart title="Genetic Variance (Std Dev per Locus)" entries={stds} height={250} />
      </div>

      <div className="grid-2">
        <MultiLineChart
          title="Genetic Diversity Index Over Time"
          data={metrics}
          xKey="tick"
          series={[{ key: 'diversity_index', label: 'Diversity', color: '#38bdf8' }]}
        />
        <div className="card">
          <div className="card-title">Trade-Off Space: Movement Speed vs Energy Efficiency (n={data?.sample_scatter.length ?? 0})</div>
          <svg viewBox="0 0 360 170" style={{ width: '100%', height: 170 }}>
            <line x1="32" y1="145" x2="345" y2="145" stroke="rgba(255,255,255,0.18)" />
            <line x1="32" y1="12" x2="32" y2="145" stroke="rgba(255,255,255,0.18)" />
            {(data?.sample_scatter ?? []).map((p) => {
              const cx = 32 + p.movement_speed * 305;
              const cy = 145 - p.energy_efficiency * 125;
              const col = p.fitness > 0.45 ? '#10b981' : p.fitness > 0.3 ? '#38bdf8' : '#f59e0b';
              return <circle key={p.id} cx={cx} cy={cy} r={2.6} fill={col} fillOpacity={0.78} />;
            })}
            <text x="180" y="164" textAnchor="middle" fill="#8b9bb4" fontSize="9">movement_speed →</text>
            <text x="12" y="80" fill="#8b9bb4" fontSize="9" transform="rotate(-90 12 80)">efficiency →</text>
          </svg>
        </div>
      </div>
    </div>
  );
};
