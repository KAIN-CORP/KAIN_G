import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { DashboardSnapshot, OrganismSummary } from '../../types';
import { BarChart } from '../Charts';
import { OrganismInspector } from '../OrganismInspector';

interface PopulationProps {
  summary: DashboardSnapshot | null;
  selectedOrganismId: string | null;
  onSelectOrganism: (id: string | null) => void;
}

export const PopulationView: React.FC<PopulationProps> = ({ summary, selectedOrganismId, onSelectOrganism }) => {
  const [items, setItems] = useState<OrganismSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('age');
  const [statusFilter, setStatusFilter] = useState('');

  useEffect(() => {
    const load = () => {
      const qs = new URLSearchParams({ sort_by: sortBy, limit: '60' });
      if (search.trim()) qs.set('search', search.trim());
      if (statusFilter) qs.set('status', statusFilter);
      apiGet<{ total: number; items: OrganismSummary[] }>(`/api/organisms?${qs}`)
        .then((d) => {
          setTotal(d.total);
          setItems(d.items);
        })
        .catch(() => {});
    };
    load();
    const id = setInterval(load, 2000);
    return () => clearInterval(id);
  }, [search, sortBy, statusFilter]);

  const statusBars = Object.entries(summary?.population.status_breakdown ?? {}).map(([label, value]) => ({
    label,
    value,
    color: '#10b981',
  }));
  const behaviourBars = Object.entries(summary?.population.behaviour_breakdown ?? {}).map(([label, value]) => ({
    label,
    value,
    color: '#38bdf8',
  }));

  return (
    <div>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Living Population</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>{summary?.population.alive ?? 0}</div>
          <div className="kpi-sub">Tracked records: {summary?.population.total_tracked ?? 0}</div>
        </div>
        <div className="card">
          <div className="card-title">Cumulative Births</div>
          <div className="kpi-val" style={{ color: '#6ee7b7' }}>{summary?.population.births ?? 0}</div>
          <div className="kpi-sub">Max generation: {summary?.population.max_generation ?? 0}</div>
        </div>
        <div className="card">
          <div className="card-title">Cumulative Deaths</div>
          <div className="kpi-val" style={{ color: '#fda4af' }}>{summary?.population.deaths ?? 0}</div>
          <div className="kpi-sub">Selection + senescence</div>
        </div>
        <div className="card">
          <div className="card-title">Spatial Grid Occupancy</div>
          <div className="kpi-val">{summary?.spatial.occupied_cells ?? 0}</div>
          <div className="kpi-sub">Avg {summary?.spatial.avg_per_occupied_cell ?? 0} orgs/cell</div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 12 }}>
        <BarChart title="Organism Status Distribution" entries={statusBars} />
        <BarChart title="Active Behaviour Distribution" entries={behaviourBars} />
      </div>

      <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
        <div className="card" style={{ flex: 1 }}>
          <div className="card-title">
            <span>Organism Registry ({total} matching)</span>
            <div style={{ display: 'flex', gap: 8 }}>
              <input placeholder="Search ID / lineage / trait" value={search} onChange={(e) => setSearch(e.target.value)} />
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                <option value="">All Living</option>
                <option value="active">Active</option>
                <option value="foraging">Foraging</option>
                <option value="resting">Resting</option>
                <option value="cooperating">Cooperating</option>
                <option value="experimenting">Experimenting</option>
                <option value="deceased">Deceased</option>
              </select>
              <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                <option value="age">Sort: Oldest</option>
                <option value="fitness">Sort: Fitness</option>
                <option value="energy">Sort: Energy</option>
                <option value="generation">Sort: Generation</option>
                <option value="knowledge">Sort: Knowledge</option>
              </select>
            </div>
          </div>
          <div style={{ maxHeight: 420, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Gen</th>
                  <th>Age</th>
                  <th>Status</th>
                  <th>Objective</th>
                  <th>Trait</th>
                  <th>Energy</th>
                  <th>Health</th>
                  <th>Knowledge</th>
                  <th>Fitness</th>
                </tr>
              </thead>
              <tbody>
                {items.map((o) => (
                  <tr
                    key={o.id}
                    onClick={() => onSelectOrganism(o.id)}
                    style={{ cursor: 'pointer', background: selectedOrganismId === o.id ? 'rgba(56,189,248,0.12)' : undefined }}
                  >
                    <td style={{ color: 'var(--accent-cyan)' }}>{o.id}</td>
                    <td>G{o.generation}</td>
                    <td>{o.age}</td>
                    <td>{o.status}</td>
                    <td>{o.current_objective}</td>
                    <td>{o.dominant_trait}</td>
                    <td>{(o.energy * 100).toFixed(0)}%</td>
                    <td>{(o.health * 100).toFixed(0)}%</td>
                    <td>{o.knowledge_score.toFixed(2)}</td>
                    <td>{o.fitness_estimate.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <OrganismInspector
          organismId={selectedOrganismId}
          followSelected={false}
          onToggleFollow={() => {}}
          onClose={() => onSelectOrganism(null)}
        />
      </div>
    </div>
  );
};
