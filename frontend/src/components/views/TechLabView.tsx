import React, { useEffect, useState } from 'react';
import { apiGet, apiPost } from '../../api/client';

interface LabTask {
  task_id: string;
  task_type: string;
  title: string;
  difficulty: number;
  description: string;
  conditions: Record<string, unknown>;
}

export const TechLabView: React.FC<{ onError?: (msg: string | null) => void }> = ({ onError }) => {
  const [tasks, setTasks] = useState<LabTask[]>([]);
  const [selectedTask, setSelectedTask] = useState<string>('res_opt_01');
  const [solutionText, setSolutionText] = useState('[0.0, 1.0, 0.0]');
  const [attemptResult, setAttemptResult] = useState<Record<string, unknown> | null>(null);

  const [appPrompt, setAppPrompt] = useState('Build me a statistical telemetry analyzer app');
  const [appName, setAppName] = useState('telemetry_analyzer');
  const [devResult, setDevResult] = useState<Record<string, unknown> | null>(null);
  const [devHistory, setDevHistory] = useState<Array<{ app_name: string; test_passed: boolean; files: string[]; timestamp: string }>>([]);
  const [building, setBuilding] = useState(false);

  const [newTitle, setNewTitle] = useState('Custom Quadratic Sequence');
  const [newSeq, setNewSeq] = useState('3, 8, 15, 24, 35, 48');
  const [chalMsg, setChalMsg] = useState('');

  const loadTasks = () => apiGet<{ tasks: LabTask[] }>('/api/lab/tasks').then((d) => setTasks(d.tasks)).catch(() => {});
  const loadDevHistory = () => apiGet<{ items: typeof devHistory }>('/api/dev/history').then((d) => setDevHistory(d.items)).catch(() => {});

  useEffect(() => {
    loadTasks();
    loadDevHistory();
  }, []);

  const submitTask = async () => {
    let parsed: unknown = solutionText;
    try {
      parsed = JSON.parse(solutionText);
    } catch {
      parsed = solutionText;
    }
    try {
      onError?.(null);
      const res = await apiPost<Record<string, unknown>>('/api/lab/attempt', {
        task_id: selectedTask,
        discoverer_id: 'lab_researcher',
        proposed_solution: parsed,
        origin: 'user_guided',
      });
      setAttemptResult(res);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const createSequenceChallenge = async () => {
    const nums = newSeq.split(',').map((s) => Number(s.trim())).filter((n) => !Number.isNaN(n));
    if (nums.length < 4) {
      setChalMsg('Enter at least 4 comma-separated numbers.');
      return;
    }
    try {
      onError?.(null);
      const res = await apiPost<LabTask>('/api/lab/challenges', {
        task_type: 'pattern_recognition',
        title: newTitle || 'Custom Pattern Challenge',
        description: `Predict the next 2 numbers in [${nums.join(', ')}].`,
        conditions: { sequence: nums },
        difficulty: 2,
      });
      setChalMsg(`Added challenge ${res.task_id}`);
      setSelectedTask(res.task_id);
      loadTasks();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const runDevAgents = async () => {
    setBuilding(true);
    try {
      onError?.(null);
      const res = await apiPost<Record<string, unknown>>('/api/dev/build-app', {
        prompt: appPrompt,
        app_name: appName,
      });
      setDevResult(res);
      loadDevHistory();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    } finally {
      setBuilding(false);
    }
  };

  const cur = tasks.find((t) => t.task_id === selectedTask);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="grid-2">
        <div className="card">
          <div className="card-title">Virtual Laboratory — Verifiable Challenges</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <select value={selectedTask} onChange={(e) => setSelectedTask(e.target.value)}>
              {tasks.map((t) => (
                <option key={t.task_id} value={t.task_id}>
                  [{t.task_type}] {t.title} (Diff {t.difficulty})
                </option>
              ))}
            </select>
            {cur && (
              <div style={{ fontSize: 12, color: 'var(--text-muted)', padding: 8, background: 'rgba(255,255,255,0.03)', borderRadius: 6 }}>
                <div style={{ color: 'var(--text-primary)', marginBottom: 4 }}>{cur.description}</div>
                <div className="mono" style={{ fontSize: 10.5 }}>Conditions: {JSON.stringify(cur.conditions)}</div>
              </div>
            )}
            <textarea
              rows={5}
              className="mono"
              value={solutionText}
              onChange={(e) => setSolutionText(e.target.value)}
              placeholder="JSON value/array or Python function for programming_exercise"
            />
            <button className="btn btn-primary" onClick={submitTask}>Verify &amp; Submit to Discovery Registry</button>
            {attemptResult && (
              <pre className="mono" style={{ fontSize: 11, background: '#070c16', padding: 8, borderRadius: 6, overflow: 'auto', margin: 0 }}>
                {JSON.stringify(attemptResult, null, 2)}
              </pre>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-title">Development-Agent Subsystem (Isolated App Builder)</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <input value={appName} onChange={(e) => setAppName(e.target.value)} placeholder="App identifier" />
            <textarea rows={3} value={appPrompt} onChange={(e) => setAppPrompt(e.target.value)} placeholder="Describe the application to build..." />
            <button className="btn btn-cyan" onClick={runDevAgents} disabled={building}>
              {building ? 'Orchestrating 5 Dev Agents...' : 'Build & Test App in Isolated Sandbox'}
            </button>
            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              Agents: Research → Architecture → Programming → Testing (isolated) → Documentation. Tagged as <code>user_guided_dev_agent</code>.
            </div>
            {devResult && (
              <pre className="mono" style={{ fontSize: 11, background: '#070c16', padding: 8, borderRadius: 6, maxHeight: 240, overflow: 'auto', margin: 0 }}>
                {JSON.stringify(devResult, null, 2)}
              </pre>
            )}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Publish New Autonomous Lab Challenge</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="Challenge title" />
            <input className="mono" value={newSeq} onChange={(e) => setNewSeq(e.target.value)} placeholder="Comma-separated integer sequence" />
            <button className="btn btn-primary" onClick={createSequenceChallenge}>Register Sequence Challenge</button>
            {chalMsg && <div className="mono" style={{ fontSize: 11, color: '#6ee7b7' }}>{chalMsg}</div>}
          </div>
        </div>

        <div className="card">
          <div className="card-title">Recent Dev-Agent Workspace Builds ({devHistory.length})</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 160, overflowY: 'auto' }}>
            {devHistory.length === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>No applications generated in this session yet.</div>
            ) : (
              devHistory.map((h, idx) => (
                <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11.5, padding: '4px 6px', background: 'rgba(255,255,255,0.03)', borderRadius: 5 }}>
                  <span className="mono">{h.app_name} ({h.files.join(', ')})</span>
                  <span className={`pill ${h.test_passed ? 'ok' : 'bad'}`}>{h.test_passed ? 'TESTS PASS' : 'FAILED'}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
