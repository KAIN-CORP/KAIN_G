import React, { useEffect, useState } from 'react';
import { Save, Scissors } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';

interface DbInfo {
  stats: {
    backend?: string;
    sqlite_path: string;
    size_kb: number;
    schema_version: number;
    table_counts: Record<string, number>;
  };
  checkpoints: Array<{
    id: number;
    run_id: string;
    tick: number;
    day: number;
    season: string;
    weather: string;
    alive_count: number;
    max_generation: number;
    created_at: string;
  }>;
  audit_logs: Array<{
    id: number;
    timestamp: string;
    actor: string;
    action: string;
    allowed: boolean;
    details: Record<string, unknown>;
  }>;
}

export const DatabaseView: React.FC<{ onWorldRestored?: () => void; onError?: (msg: string | null) => void }> = ({
  onWorldRestored,
  onError,
}) => {
  const [data, setData] = useState<DbInfo | null>(null);
  const [msg, setMsg] = useState('');

  const load = () => apiGet<DbInfo>('/api/database').then(setData).catch(() => {});

  useEffect(() => {
    load();
  }, []);

  const saveCheckpoint = async () => {
    try {
      onError?.(null);
      const res = await apiPost<{ checkpoint_id: number; tick: number }>('/api/database/checkpoint');
      setMsg(`Saved checkpoint #${res.checkpoint_id} at tick ${res.tick}`);
      load();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const restoreCheckpoint = async (id: number) => {
    try {
      onError?.(null);
      const res = await apiPost<{ restored: boolean; tick: number }>(`/api/database/restore/${id}`);
      setMsg(`Restored checkpoint #${id} (tick ${res.tick})`);
      onWorldRestored?.();
      load();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const pruneCheckpoints = async () => {
    try {
      onError?.(null);
      const res = await apiPost<{ pruned: number; keep_latest: number }>('/api/database/prune');
      setMsg(`Pruned ${res.pruned} old checkpoints (kept latest ${res.keep_latest})`);
      load();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Storage Backend ({(data?.stats.backend ?? 'sqlite').toUpperCase()})</div>
          <div className="kpi-val">{data?.stats.size_kb ?? 0} KB</div>
          <div className="kpi-sub">Schema v{data?.stats.schema_version ?? 1} · {data?.stats.sqlite_path ?? ''}</div>
        </div>
        <div className="card">
          <div className="card-title">Persisted Checkpoints</div>
          <div className="kpi-val" style={{ color: 'var(--accent-cyan)' }}>{data?.stats.table_counts?.checkpoints ?? 0}</div>
          <div className="kpi-sub">Auto-recovery &amp; retention active</div>
        </div>
        <div className="card">
          <div className="card-title">Persisted Organisms</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>{data?.stats.table_counts?.organisms ?? 0}</div>
          <div className="kpi-sub">Lab tasks: {data?.stats.table_counts?.lab_tasks ?? 0} · Dev builds: {data?.stats.table_counts?.dev_history ?? 0}</div>
        </div>
        <div className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 6 }}>
          <div className="card-title">Checkpoint Control</div>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn-primary" style={{ flex: 1 }} onClick={saveCheckpoint}>
              <Save size={14} /> Save Now
            </button>
            <button className="btn" onClick={pruneCheckpoints} title="Prune checkpoints older than retention limit">
              <Scissors size={13} /> Prune
            </button>
          </div>
          {msg && <div style={{ fontSize: 11, color: '#6ee7b7', marginTop: 2 }}>{msg}</div>}
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Saved Checkpoints</div>
          <div style={{ maxHeight: 320, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Tick</th>
                  <th>Alive</th>
                  <th>MaxGen</th>
                  <th>Weather</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {(data?.checkpoints ?? []).map((c) => (
                  <tr key={c.id}>
                    <td>#{c.id}</td>
                    <td>{c.tick}</td>
                    <td>{c.alive_count}</td>
                    <td>G{c.max_generation}</td>
                    <td>{c.weather}</td>
                    <td>
                      <button className="btn btn-cyan" style={{ padding: '3px 7px', fontSize: 11 }} onClick={() => restoreCheckpoint(c.id)}>
                        Restore
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-title">Security &amp; Action Audit Log</div>
          <div style={{ maxHeight: 320, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Result</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {(data?.audit_logs ?? []).map((a) => (
                  <tr key={a.id}>
                    <td>{a.actor}</td>
                    <td>{a.action}</td>
                    <td>
                      <span className={`pill ${a.allowed ? 'ok' : 'bad'}`}>{a.allowed ? 'ALLOW' : 'DENY'}</span>
                    </td>
                    <td style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>{JSON.stringify(a.details)}</td>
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
