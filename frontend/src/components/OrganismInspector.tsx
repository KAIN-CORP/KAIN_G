import React, { useEffect, useState } from 'react';
import { Crosshair, MessageSquareText, Send, X } from 'lucide-react';
import { apiGet, apiPost } from '../api/client';
import { OrganismDetail } from '../types';

interface InspectorProps {
  organismId: string | null;
  followSelected: boolean;
  onToggleFollow: () => void;
  onClose: () => void;
}

interface TalkEntry {
  sender: 'user' | 'npc';
  text: string;
}

export const OrganismInspector: React.FC<InspectorProps> = ({
  organismId,
  followSelected,
  onToggleFollow,
  onClose,
}) => {
  const [detail, setDetail] = useState<OrganismDetail | null>(null);
  const [narration, setNarration] = useState<{ mode: string; narration: string } | null>(null);
  const [narrating, setNarrating] = useState(false);
  const [talkInput, setTalkInput] = useState('');
  const [talking, setTalking] = useState(false);
  const [talkHistory, setTalkHistory] = useState<TalkEntry[]>([]);

  useEffect(() => {
    setNarration(null);
    setTalkHistory([]);
    setTalkInput('');
    if (!organismId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    const load = () => {
      apiGet<OrganismDetail>(`/api/organisms/${organismId}`)
        .then((d) => !cancelled && setDetail(d))
        .catch(() => {});
    };
    load();
    const id = setInterval(load, 1000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [organismId]);

  const requestNarration = async () => {
    if (!organismId) return;
    setNarrating(true);
    try {
      const res = await apiPost<{ mode: string; narration: string }>(`/api/organisms/${organismId}/narrate`, {});
      setNarration(res);
    } catch {
      setNarration({ mode: 'error', narration: 'Unable to narrate organism state.' });
    } finally {
      setNarrating(false);
    }
  };

  const sendTalk = async (e: React.FormEvent) => {
    e.preventDefault();
    const msg = talkInput.trim();
    if (!organismId || !msg || talking) return;
    setTalkInput('');
    setTalkHistory((prev) => [...prev, { sender: 'user', text: msg }]);
    setTalking(true);
    try {
      const res = await apiPost<{ reply?: string; response?: string; message?: string }>(
        `/api/organisms/${organismId}/talk`,
        { message: msg }
      );
      const replyText = res.reply ?? res.response ?? res.message ?? '...';
      setTalkHistory((prev) => [...prev, { sender: 'npc', text: replyText }]);
    } catch {
      setTalkHistory((prev) => [...prev, { sender: 'npc', text: 'Unable to reach NPC dialogue endpoint.' }]);
    } finally {
      setTalking(false);
    }
  };

  if (!organismId || !detail) return null;

  const qEntries = Object.entries(detail.learned_q_summary || {}).slice(0, 4);
  const hasCivic = Boolean(
    detail.npc_name ||
      detail.role ||
      detail.mood ||
      detail.credits !== undefined ||
      detail.autonomy_score !== undefined
  );

  return (
    <div className="card" style={{ width: 340, maxHeight: '78vh', overflowY: 'auto', fontSize: 12 }}>
      <div className="card-title">
        <div>
          {detail.npc_name ? (
            <>
              <span style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>{detail.npc_name}</span>{' '}
              <span className="mono" style={{ fontSize: 10.5, color: 'var(--text-muted)' }}>({detail.id})</span>
            </>
          ) : (
            <span className="mono" style={{ color: 'var(--accent-cyan)' }}>{detail.id}</span>
          )}
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          <button className={`btn ${followSelected ? 'btn-cyan' : ''}`} style={{ padding: '3px 7px' }} onClick={onToggleFollow}>
            <Crosshair size={12} /> {followSelected ? 'Following' : 'Follow'}
          </button>
          <button className="btn" style={{ padding: '3px 7px' }} onClick={onClose}>
            <X size={12} />
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
        <span className="pill ok">Gen {detail.generation}</span>
        <span className="pill">{detail.status}</span>
        <span className="pill warn">{detail.dominant_trait}</span>
        <span className="pill">Age {detail.age}</span>
      </div>

      {hasCivic && (
        <div style={{ padding: '6px 8px', marginBottom: 8, background: 'rgba(16,185,129,0.08)', border: '1px solid rgba(16,185,129,0.22)', borderRadius: 6 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 4 }}>
            {detail.role && <span className="pill ok">Role: {detail.role}</span>}
            {detail.mood && <span className="pill">Mood: {detail.mood}</span>}
          </div>
          <div className="mono" style={{ display: 'flex', gap: 12, fontSize: 11, color: 'var(--text-muted)' }}>
            {detail.credits !== undefined && (
              <span>Credits: <b style={{ color: 'var(--accent-amber)' }}>{detail.credits.toFixed(0)}</b></span>
            )}
            {detail.autonomy_score !== undefined && (
              <span>Autonomy: <b style={{ color: 'var(--accent-cyan)' }}>{detail.autonomy_score.toFixed(2)}</b></span>
            )}
          </div>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, marginBottom: 10 }} className="mono">
        <div>Energy: {(detail.energy * 100).toFixed(0)}%</div>
        <div>Health: {(detail.health * 100).toFixed(0)}%</div>
        <div>Hunger: {(detail.hunger * 100).toFixed(0)}%</div>
        <div>Fitness: {detail.fitness_estimate.toFixed(3)}</div>
        <div>Knowledge: {detail.knowledge_score.toFixed(2)}</div>
        <div>Offspring: {detail.offspring_count}</div>
        <div>Tasks: {detail.tasks_solved}</div>
        <div>Coop: {detail.cooperation_count} · Gath: {detail.resources_gathered}</div>
      </div>

      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6 }}>
        Objective: <b style={{ color: 'var(--text-primary)' }}>{detail.current_objective}</b> · Biome:{' '}
        <b style={{ color: 'var(--text-primary)' }}>{String(detail.observations?.biome ?? '-')}</b>
      </div>

      <div style={{ marginBottom: 8 }}>
        <button className="btn btn-cyan" style={{ width: '100%', justifyContent: 'center', fontSize: 11 }} onClick={requestNarration} disabled={narrating}>
          <MessageSquareText size={12} /> {narrating ? 'Narrating Telemetry...' : 'Narrate Grounded State'}
        </button>
        {narration && (
          <div style={{ marginTop: 6, padding: 7, background: 'rgba(56,189,248,0.08)', border: '1px solid rgba(56,189,248,0.25)', borderRadius: 5, fontSize: 11 }}>
            <div className="mono" style={{ fontSize: 9.5, color: 'var(--accent-cyan)', marginBottom: 3 }}>
              VOICE LAYER ({narration.mode})
            </div>
            <div>{narration.narration}</div>
          </div>
        )}
      </div>

      {/* Talk to NPC */}
      <div style={{ marginBottom: 10 }}>
        <div className="card-title" style={{ marginBottom: 6 }}>Talk to NPC</div>
        {talkHistory.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 110, overflowY: 'auto', marginBottom: 6 }}>
            {talkHistory.map((entry, idx) => (
              <div
                key={idx}
                style={{
                  padding: '5px 7px',
                  borderRadius: 5,
                  fontSize: 11,
                  background: entry.sender === 'user' ? 'rgba(56,189,248,0.12)' : 'rgba(16,185,129,0.10)',
                  border: `1px solid ${entry.sender === 'user' ? 'rgba(56,189,248,0.25)' : 'rgba(16,185,129,0.25)'}`,
                }}
              >
                <span className="mono" style={{ fontSize: 9.5, color: entry.sender === 'user' ? 'var(--accent-cyan)' : 'var(--accent-emerald)', fontWeight: 700 }}>
                  {entry.sender === 'user' ? 'YOU' : detail.npc_name || detail.id}:
                </span>{' '}
                <span>{entry.text}</span>
              </div>
            ))}
          </div>
        )}
        <form onSubmit={sendTalk} style={{ display: 'flex', gap: 5 }}>
          <input
            type="text"
            aria-label="Talk to NPC"
            placeholder="Say something to this NPC..."
            value={talkInput}
            onChange={(e) => setTalkInput(e.target.value)}
            style={{ flex: 1, fontSize: 11, padding: '5px 7px' }}
          />
          <button type="submit" className="btn btn-cyan" style={{ padding: '4px 8px', fontSize: 11 }} disabled={talking || !talkInput.trim()}>
            <Send size={12} /> {talking ? '...' : 'Talk'}
          </button>
        </form>
      </div>

      <div className="card-title" style={{ marginTop: 8 }}>Genetic Profile</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4, fontSize: 11 }} className="mono">
        <div>explore: {detail.genetics.exploration_tendency.toFixed(2)}</div>
        <div>speed: {detail.genetics.movement_speed.toFixed(2)}</div>
        <div>vision: {detail.genetics.vision_range.toFixed(2)}</div>
        <div>effic: {detail.genetics.energy_efficiency.toFixed(2)}</div>
        <div>learn_r: {detail.genetics.learning_rate.toFixed(2)}</div>
        <div>mem_cap: {detail.genetics.memory_capacity}</div>
        <div>coop: {detail.genetics.cooperation_tendency.toFixed(2)}</div>
        <div>risk: {detail.genetics.risk_preference.toFixed(2)}</div>
      </div>

      {qEntries.length > 0 && (
        <>
          <div className="card-title" style={{ marginTop: 10 }}>Learned Q-Policy (Top Contexts)</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            {qEntries.map(([ctx, acts]) => {
              const best = Object.entries(acts).sort((a, b) => b[1] - a[1])[0];
              return (
                <div key={ctx} className="mono" style={{ fontSize: 10, color: 'var(--text-muted)' }}>
                  {ctx} → <b style={{ color: 'var(--accent-emerald)' }}>{best?.[0]}</b> ({best?.[1]?.toFixed(2)})
                </div>
              );
            })}
          </div>
        </>
      )}

      {detail.social_connections?.length > 0 && (
        <>
          <div className="card-title" style={{ marginTop: 10 }}>Social Links ({detail.social_connections.length})</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {detail.social_connections.slice(0, 6).map((c) => (
              <span key={c.peer_id} className="pill mono" style={{ fontSize: 10 }}>
                {c.peer_id} ({c.weight.toFixed(2)})
              </span>
            ))}
          </div>
        </>
      )}

      <div className="card-title" style={{ marginTop: 10 }}>Recent Episodic Memories ({detail.memory_count})</div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {detail.recent_memories.slice(-5).reverse().map((m, idx) => (
          <div key={idx} className="mono" style={{ fontSize: 10.5, padding: '4px 6px', background: 'rgba(255,255,255,0.03)', borderRadius: 4 }}>
            t={m.tick} <b>{m.action}</b> → {m.outcome} (r={m.reward >= 0 ? '+' : ''}{m.reward.toFixed(3)})
          </div>
        ))}
      </div>
    </div>
  );
};
