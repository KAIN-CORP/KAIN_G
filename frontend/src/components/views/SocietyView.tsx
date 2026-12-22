import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';

interface SocietyData {
  total_messages: number;
  active_edge_count: number;
  active_groups: Array<{ group_id: string; members: string[]; purpose: string; formed_tick: number }>;
  nodes: string[];
  edges: Array<{ source: string; target: string; weight: number }>;
  recent_messages: Array<{
    id: string;
    tick: number;
    sender_id: string;
    receiver_ids: string[];
    topic: string;
    convention_token: string;
  }>;
  conventions: Record<string, Record<string, number>>;
}

export const SocietyView: React.FC = () => {
  const [data, setData] = useState<SocietyData | null>(null);

  useEffect(() => {
    const load = () => apiGet<SocietyData>('/api/society').then(setData).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, []);

  // Deterministic circular layout for top social nodes
  const nodes = (data?.nodes ?? []).slice(0, 60);
  const posMap = new Map<string, { x: number; y: number }>();
  nodes.forEach((n, idx) => {
    const angle = (idx / Math.max(1, nodes.length)) * Math.PI * 2;
    const r = 105 + (idx % 3) * 24;
    posMap.set(n, { x: 210 + Math.cos(angle) * r, y: 170 + Math.sin(angle) * r });
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Structured Messages</div>
          <div className="kpi-val" style={{ color: 'var(--accent-cyan)' }}>{data?.total_messages ?? 0}</div>
          <div className="kpi-sub">Discrete topic/token signaling</div>
        </div>
        <div className="card">
          <div className="card-title">Social Affinity Edges</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>{data?.active_edge_count ?? 0}</div>
          <div className="kpi-sub">Weighted by cooperation &amp; signaling</div>
        </div>
        <div className="card">
          <div className="card-title">Active Temporary Groups</div>
          <div className="kpi-val" style={{ color: 'var(--accent-amber)' }}>{data?.active_groups.length ?? 0}</div>
          <div className="kpi-sub">Task-based cooperation clusters</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Social Interaction Graph (Top {nodes.length} Nodes)</div>
          <svg viewBox="0 0 420 340" style={{ width: '100%', height: 300, background: 'rgba(6,11,20,0.6)', borderRadius: 6 }}>
            {(data?.edges ?? []).map((e, i) => {
              const p1 = posMap.get(e.source);
              const p2 = posMap.get(e.target);
              if (!p1 || !p2) return null;
              return (
                <line
                  key={i}
                  x1={p1.x}
                  y1={p1.y}
                  x2={p2.x}
                  y2={p2.y}
                  stroke="#38bdf8"
                  strokeOpacity={Math.min(0.8, 0.15 + e.weight * 0.15)}
                  strokeWidth={Math.min(3, 0.7 + e.weight * 0.35)}
                />
              );
            })}
            {nodes.map((n) => {
              const p = posMap.get(n)!;
              return <circle key={n} cx={p.x} cy={p.y} r={3.5} fill="#10b981" />;
            })}
          </svg>
        </div>

        <div className="card">
          <div className="card-title">Recent Communication Log</div>
          <div style={{ maxHeight: 300, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Tick</th>
                  <th>Sender</th>
                  <th>Topic</th>
                  <th>Token</th>
                  <th>Receivers</th>
                </tr>
              </thead>
              <tbody>
                {(data?.recent_messages ?? []).slice().reverse().map((m) => (
                  <tr key={m.id}>
                    <td>{m.tick}</td>
                    <td style={{ color: 'var(--accent-cyan)' }}>{m.sender_id}</td>
                    <td>{m.topic}</td>
                    <td>{m.convention_token}</td>
                    <td>{m.receiver_ids.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
