import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { DashboardSnapshot } from '../../types';
import { BarChart, MultiLineChart } from '../Charts';

interface EvolutionData {
  max_generation: number;
  total_births: number;
  total_deaths: number;
  generation_distribution: Record<string, number>;
  generation_history: Array<{
    generation: number;
    alive_count: number;
    avg_fitness: number;
    diversity_index: number;
    avg_knowledge: number;
  }>;
  recent_genealogy: Array<{
    tick: number;
    child_id: string;
    parent_ids: string[];
    generation: number;
    mutations: Array<{ trait: string; delta: number }>;
  }>;
}

export const EvolutionView: React.FC<{ summary: DashboardSnapshot | null }> = ({ summary }) => {
  const [data, setData] = useState<EvolutionData | null>(null);
  const [genA, setGenA] = useState(0);
  const [genB, setGenB] = useState(1);
  const [comp, setComp] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    const load = () => apiGet<EvolutionData>('/api/evolution').then(setData).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, []);

  const compare = async () => {
    const res = await apiGet<Record<string, unknown>>(`/api/evolution/compare?gen_a=${genA}&gen_b=${genB}`);
    setComp(res);
  };

  const genBars = Object.entries(data?.generation_distribution ?? {}).map(([g, c]) => ({
    label: `Gen ${g}`,
    value: c,
    color: '#a78bfa',
  }));

  const metricPoints = (summary?.tick_metrics ?? []) as unknown as Array<Record<string, number>>;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="grid-2">
        <MultiLineChart
          title="Population & Biomass Dynamics"
          data={metricPoints}
          xKey="tick"
          series={[
            { key: 'population', label: 'Population', color: '#10b981' },
            { key: 'births', label: 'Births/tick', color: '#38bdf8' },
            { key: 'deaths', label: 'Deaths/tick', color: '#f43f5e' },
          ]}
        />
        <BarChart title="Generation Distribution (Living)" entries={genBars} />
      </div>

      <div className="card">
        <div className="card-title">
          <span>Generational Trait Drift Comparison</span>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <span>Gen A</span>
            <input type="number" min={0} value={genA} onChange={(e) => setGenA(Number(e.target.value))} style={{ width: 64 }} />
            <span>Gen B</span>
            <input type="number" min={0} value={genB} onChange={(e) => setGenB(Number(e.target.value))} style={{ width: 64 }} />
            <button className="btn btn-cyan" onClick={compare}>Compare</button>
          </div>
        </div>
        {comp ? (
          comp.available ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 6 }} className="mono">
              {Object.entries((comp.trait_deltas as Record<string, number>) || {}).map(([k, v]) => (
                <div key={k} style={{ padding: '5px 8px', background: 'rgba(255,255,255,0.03)', borderRadius: 5, fontSize: 11 }}>
                  <span style={{ color: 'var(--text-muted)' }}>{k}: </span>
                  <span style={{ color: v >= 0 ? '#6ee7b7' : '#fda4af' }}>{v >= 0 ? '+' : ''}{v.toFixed(4)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ color: 'var(--text-muted)' }}>
              Requested generations not yet populated. Known generations: {JSON.stringify(comp.known_generations)}
            </div>
          )
        ) : (
          <div style={{ color: 'var(--text-muted)' }}>Select two generations and click Compare to inspect natural-selection trait shifts.</div>
        )}
      </div>

      <div className="card">
        <div className="card-title">Recent Genealogy &amp; Random Mutation Events</div>
        <div style={{ maxHeight: 260, overflowY: 'auto' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Tick</th>
                <th>Offspring</th>
                <th>Gen</th>
                <th>Parents</th>
                <th>Recorded Mutations</th>
              </tr>
            </thead>
            <tbody>
              {(data?.recent_genealogy ?? []).slice().reverse().map((g, i) => (
                <tr key={i}>
                  <td>{g.tick}</td>
                  <td style={{ color: 'var(--accent-cyan)' }}>{g.child_id}</td>
                  <td>G{g.generation}</td>
                  <td>{g.parent_ids.join(' × ')}</td>
                  <td>
                    {g.mutations.length === 0
                      ? 'none'
                      : g.mutations.map((m) => `${m.trait}(${m.delta >= 0 ? '+' : ''}${m.delta})`).join(', ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
