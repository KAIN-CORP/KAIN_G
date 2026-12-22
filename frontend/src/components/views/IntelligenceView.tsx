import React, { useEffect, useState } from 'react';
import { apiGet } from '../../api/client';
import { MultiLineChart } from '../Charts';

interface IntelligenceData {
  avg_knowledge: number;
  avg_reward: number;
  total_memories: number;
  total_q_states: number;
  learning_curve: Array<Record<string, number>>;
  top_learners: Array<{
    id: string;
    generation: number;
    knowledge_score: number;
    learning_rate: number;
    memory_capacity: number;
    memory_used: number;
    recent_reward: number;
    tasks_solved: number;
  }>;
}

export const IntelligenceView: React.FC = () => {
  const [data, setData] = useState<IntelligenceData | null>(null);

  useEffect(() => {
    const load = () => apiGet<IntelligenceData>('/api/intelligence').then(setData).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="kpi-grid">
        <div className="card">
          <div className="card-title">Mean Knowledge Score</div>
          <div className="kpi-val" style={{ color: 'var(--accent-violet)' }}>{(data?.avg_knowledge ?? 0).toFixed(3)}</div>
          <div className="kpi-sub">Learned policy + spots + verified tasks</div>
        </div>
        <div className="card">
          <div className="card-title">Mean RL Reward</div>
          <div className="kpi-val" style={{ color: 'var(--accent-emerald)' }}>{(data?.avg_reward ?? 0).toFixed(4)}</div>
          <div className="kpi-sub">TD Q-learning signal</div>
        </div>
        <div className="card">
          <div className="card-title">Episodic Memories Stored</div>
          <div className="kpi-val">{data?.total_memories ?? 0}</div>
          <div className="kpi-sub">Bounded per-organism capacity</div>
        </div>
        <div className="card">
          <div className="card-title">Learned Q-States</div>
          <div className="kpi-val" style={{ color: 'var(--accent-cyan)' }}>{data?.total_q_states ?? 0}</div>
          <div className="kpi-sub">Separated from genetic traits</div>
        </div>
      </div>

      <div className="grid-2">
        <MultiLineChart
          title="Knowledge Accumulation Curve"
          data={data?.learning_curve ?? []}
          xKey="tick"
          series={[{ key: 'avg_knowledge', label: 'Avg Knowledge', color: '#a78bfa' }]}
        />
        <MultiLineChart
          title="Mean Reinforcement Reward Curve"
          data={data?.learning_curve ?? []}
          xKey="tick"
          series={[{ key: 'avg_reward', label: 'Avg Reward', color: '#10b981' }]}
        />
      </div>

      <div className="card">
        <div className="card-title">Top Learning Organisms (Individual + Social + Intergenerational)</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Organism</th>
              <th>Gen</th>
              <th>Knowledge</th>
              <th>Learning Rate</th>
              <th>Memory Used / Cap</th>
              <th>Recent Reward</th>
              <th>Tasks Solved</th>
            </tr>
          </thead>
          <tbody>
            {(data?.top_learners ?? []).map((l) => (
              <tr key={l.id}>
                <td style={{ color: 'var(--accent-cyan)' }}>{l.id}</td>
                <td>G{l.generation}</td>
                <td>{l.knowledge_score.toFixed(3)}</td>
                <td>{l.learning_rate.toFixed(3)}</td>
                <td>{l.memory_used} / {l.memory_capacity}</td>
                <td>{l.recent_reward.toFixed(4)}</td>
                <td>{l.tasks_solved}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
