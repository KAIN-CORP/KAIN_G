import React, { useState } from 'react';
import { Eye, Gamepad2, MessageCircle } from 'lucide-react';
import { CompactOrganism, DashboardSnapshot, DynamicWorldSnapshot, TerrainSnapshot } from '../../types';
import { World3D } from '../World3D';
import { OrganismInspector } from '../OrganismInspector';
import { CreatorConsole } from '../CreatorConsole';
import { apiPost } from '../../api/client';

interface LivingWorldProps {
  terrain: TerrainSnapshot | null;
  world: DynamicWorldSnapshot | null;
  organisms: CompactOrganism[];
  summary: DashboardSnapshot | null;
  selectedOrganismId: string | null;
  onSelectOrganism: (id: string | null) => void;
  onError?: (msg: string | null) => void;
}

export const LivingWorldView: React.FC<LivingWorldProps> = ({
  terrain,
  world,
  organisms,
  summary,
  selectedOrganismId,
  onSelectOrganism,
  onError,
}) => {
  const [followSelected, setFollowSelected] = useState(false);
  const [avatarMode, setAvatarMode] = useState(false);
  const [playerStatus, setPlayerStatus] = useState<string | null>(null);

  const perturb = async (payload: Record<string, unknown>) => {
    try {
      onError?.(null);
      await apiPost('/api/world/perturb', payload);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const chatter = world?.npc_chatter ?? [];

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <World3D
        terrain={terrain}
        world={world}
        organisms={organisms}
        selectedOrganismId={selectedOrganismId}
        followSelected={followSelected}
        avatarMode={avatarMode}
        onSelectOrganism={onSelectOrganism}
        onPlayerAction={(msg) => setPlayerStatus(msg)}
      />

      <div className="hud-overlay" style={{ padding: 12, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        {/* Top HUD Strip: 10 Core Dashboard Telemetry Metrics */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
          <div className="card" style={{ padding: '10px 12px', maxWidth: 820 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, minmax(120px, 1fr))', gap: '8px 14px', fontSize: 11.5 }}>
              <div>
                <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>POPULATION / ACTIVE</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: 'var(--accent-emerald)' }}>
                  {summary?.population.alive ?? 0} <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>/ {summary?.population.total_tracked ?? 0}</span>
                </div>
              </div>
              <div>
                <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>BIRTHS / DEATHS</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>
                  <span style={{ color: '#6ee7b7' }}>+{summary?.population.births ?? 0}</span>{' '}
                  <span style={{ color: '#fda4af' }}>-{summary?.population.deaths ?? 0}</span>
                </div>
              </div>
              <div>
                <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>MAX GEN / DIVERSITY</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: 'var(--accent-cyan)' }}>
                  G{summary?.population.max_generation ?? 0} · {summary?.genetics.diversity_index?.toFixed(3) ?? '0.000'}
                </div>
              </div>
              <div>
                <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>LEARNING / REWARD</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: 'var(--accent-violet)' }}>
                  {summary?.learning.avg_knowledge_score?.toFixed(2) ?? '0.00'} · {summary?.learning.avg_recent_reward?.toFixed(3) ?? '0.000'}
                </div>
              </div>
              <div>
                <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>SOCIAL / DISCOVERIES</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: 'var(--accent-amber)' }}>
                  {summary?.society.social_edges ?? 0} links · {summary?.discoveries.verified_count ?? 0} disc
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 8, paddingTop: 7, borderTop: '1px solid var(--border-subtle)', fontSize: 11, alignItems: 'center' }}>
              <span className="mono" style={{ color: 'var(--text-muted)' }}>
                Runtime: {summary?.runtime_seconds ?? 0}s · Biomass: {summary?.resources.biomass ?? 0} · Crystal: {summary?.resources.energy_crystal ?? 0} · Water: {summary?.resources.water ?? 0}
              </span>
              <span style={{ marginLeft: 'auto', display: 'flex', gap: 6, alignItems: 'center' }}>
                <button
                  type="button"
                  className={`btn ${!avatarMode ? 'btn-cyan' : ''}`}
                  style={{ padding: '3px 8px', fontSize: 11 }}
                  onClick={() => setAvatarMode(false)}
                >
                  <Eye size={12} /> Observer
                </button>
                <button
                  type="button"
                  className={`btn ${avatarMode ? 'btn-cyan' : ''}`}
                  style={{ padding: '3px 8px', fontSize: 11 }}
                  onClick={() => setAvatarMode(true)}
                >
                  <Gamepad2 size={12} /> Avatar Mode
                </button>
                <select
                  value={summary?.weather ?? 'clear'}
                  onChange={(e) => perturb({ weather: e.target.value })}
                  style={{ fontSize: 11, padding: '3px 6px' }}
                >
                  <option value="clear">Weather: Clear</option>
                  <option value="rain">Weather: Rain</option>
                  <option value="storm">Weather: Storm</option>
                  <option value="drought">Weather: Drought</option>
                  <option value="heatwave">Weather: Heatwave</option>
                  <option value="cold_snap">Weather: Cold Snap</option>
                </select>
                <select
                  value={summary?.selection_pressure ?? 'standard'}
                  onChange={(e) => perturb({ selection_pressure: e.target.value })}
                  style={{ fontSize: 11, padding: '3px 6px' }}
                >
                  <option value="standard">Pressure: Standard</option>
                  <option value="resource_scarcity">Pressure: Scarcity</option>
                  <option value="harsh_climate">Pressure: Harsh Climate</option>
                  <option value="high_cooperation_yield">Pressure: Coop Yield</option>
                  <option value="exploration_bounty">Pressure: Exploration</option>
                </select>
              </span>
            </div>
          </div>

          <OrganismInspector
            organismId={selectedOrganismId}
            followSelected={followSelected}
            onToggleFollow={() => setFollowSelected((v) => !v)}
            onClose={() => onSelectOrganism(null)}
          />
        </div>

        {/* Bottom HUD: Avatar Controls Hint + Live NPC Chatter + Trait Legend + Creator Console */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {(avatarMode || chatter.length > 0) && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
              {avatarMode ? (
                <div className="card" style={{ padding: '7px 11px', fontSize: 11, background: 'rgba(6,11,20,0.88)', borderColor: 'rgba(34,211,238,0.4)' }}>
                  <div className="mono" style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>
                    AVATAR MODE ACTIVE
                    {world?.player_avatar ? ` · Credits: ${world.player_avatar.credits.toFixed(0)}` : ''}
                  </div>
                  <div style={{ color: 'var(--text-muted)', marginTop: 2 }}>
                    <b style={{ color: 'var(--text-primary)' }}>WASD / Arrows</b> to move ·{' '}
                    <b style={{ color: 'var(--text-primary)' }}>E</b> to interact with nearest NPC
                  </div>
                  {playerStatus && (
                    <div className="mono" style={{ color: 'var(--accent-emerald)', marginTop: 3, fontSize: 10.5 }}>
                      {playerStatus}
                    </div>
                  )}
                </div>
              ) : (
                <div />
              )}

              {chatter.length > 0 && (
                <div className="card" style={{ padding: '8px 10px', maxWidth: 380, fontSize: 11, background: 'rgba(6,11,20,0.86)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 5, color: 'var(--accent-cyan)', fontWeight: 700, marginBottom: 4, fontSize: 10.5 }}>
                    <MessageCircle size={12} /> LIVE NPC CHATTER
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 110, overflowY: 'auto' }}>
                    {chatter.slice(-4).map((c, idx) => (
                      <div key={c.id ?? idx} style={{ lineHeight: 1.3 }}>
                        <span className="mono" style={{ color: 'var(--accent-emerald)', fontWeight: 700 }}>
                          {c.npc_name || c.speaker || c.npc_id || 'NPC'}
                        </span>
                        {c.role && (
                          <span className="mono" style={{ color: 'var(--text-muted)', fontSize: 10 }}> ({c.role})</span>
                        )}
                        {': '}
                        <span style={{ color: 'var(--text-primary)' }}>{c.message || c.text || ''}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {[
              ['explorer', '#38bdf8'],
              ['cooperator', '#10b981'],
              ['learner', '#a78bfa'],
              ['sprinter', '#f59e0b'],
              ['risk_taker', '#f43f5e'],
              ['efficient', '#84cc16'],
            ].map(([lbl, col]) => (
              <span key={lbl} className="pill" style={{ background: 'rgba(6,11,20,0.8)' }}>
                <span style={{ width: 8, height: 8, borderRadius: '50%', background: col, marginRight: 5 }} />
                {lbl}
              </span>
            ))}
          </div>
          <CreatorConsole onError={onError} />
        </div>
      </div>
    </div>
  );
};
