import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { DiscoveryItem } from '../../types';

export const DiscoveriesView: React.FC = () => {
  const [data, setData] = useState<{ total_attempts: number; verified_count: number; items: DiscoveryItem[] } | null>(null);

  useEffect(() => {
    const load = () => apiGet<typeof data>('/api/discoveries').then(setData).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Total Lab Attempts</div>
          <div className="kpi-val">{data?.total_attempts ?? 0}</div>
          <div className="kpi-sub">All unverified &amp; verified proposals</div>
        </div>
        <div className="card">
          <div className="card-title">Verified Discoveries</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>{data?.verified_count ?? 0}</div>
          <div className="kpi-sub">Passed deterministic verification</div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Discovery Registry (Origin-Tagged &amp; Reproducibility Verified)</div>
        <div style={{ maxHeight: 500, overflowY: 'auto' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Discovery ID</th>
                <th>Tick</th>
                <th>Task</th>
                <th>Group</th>
                <th>Origin</th>
                <th>Verified</th>
                <th>Shared</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((d) => (
                <tr key={d.discovery_id}>
                  <td style={{ color: 'var(--accent-cyan)' }}>{d.discovery_id}</td>
                  <td>{d.tick}</td>
                  <td>{d.task_id}</td>
                  <td title={(d.discoverer_group ?? []).join(', ')}>
                    {d.discoverer_id}
                    {(d.discoverer_group?.length ?? 0) > 1 ? ` (+${d.discoverer_group.length - 1})` : ''}
                  </td>
                  <td>
                    <span className={`pill ${d.origin === 'evolutionary' ? 'ok' : 'warn'}`}>{d.origin}</span>
                  </td>
                  <td>
                    <span className={`pill ${d.verification_result ? 'ok' : 'bad'}`}>
                      {d.verification_result ? 'PASSED' : 'REJECTED'}
                    </span>
                  </td>
                  <td>{(d.sharing_history ?? []).reduce((acc, s) => acc + (s.to_ids?.length ?? 0), 0)} peers</td>
                  <td style={{ fontFamily: 'var(--font-sans)', color: 'var(--text-muted)' }}>{d.verification_details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
