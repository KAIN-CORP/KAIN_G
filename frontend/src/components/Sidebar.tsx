import React from 'react';
import {
  Activity,
  Brain,
  Cpu,
  Database,
  Dna,
  FlaskConical,
  Globe,
  Network,
  Settings,
  Sparkles,
  Terminal,
  Users,
} from 'lucide-react';
import { NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelect: (tab: NavTab) => void;
  aliveCount: number;
  verifiedDiscoveries: number;
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: React.ReactNode }> = [
  { id: 'living_world', label: 'Living World', icon: <Globe size={15} /> },
  { id: 'population', label: 'Population', icon: <Users size={15} /> },
  { id: 'evolution', label: 'Evolution', icon: <Activity size={15} /> },
  { id: 'genetics', label: 'Genetics', icon: <Dna size={15} /> },
  { id: 'intelligence', label: 'Intelligence', icon: <Brain size={15} /> },
  { id: 'society', label: 'Society', icon: <Network size={15} /> },
  { id: 'discoveries', label: 'Discoveries', icon: <Sparkles size={15} /> },
  { id: 'tech_lab', label: 'Technology Lab', icon: <FlaskConical size={15} /> },
  { id: 'terminal', label: 'Terminal', icon: <Terminal size={15} /> },
  { id: 'database', label: 'Database', icon: <Database size={15} /> },
  { id: 'settings', label: 'Settings', icon: <Settings size={15} /> },
];

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, onSelect, aliveCount, verifiedDiscoveries }) => {
  return (
    <aside className="sidebar">
      <a className="nav-btn" href="/echo.html"><Sparkles size={15} /> Second Earth</a>
      {NAV_ITEMS.map((item) => (
        <button
          key={item.id}
          className={`nav-btn ${activeTab === item.id ? 'active' : ''}`}
          onClick={() => onSelect(item.id)}
        >
          {item.icon}
          <span style={{ flex: 1 }}>{item.label}</span>
          {item.id === 'population' && <span className="pill">{aliveCount}</span>}
          {item.id === 'discoveries' && verifiedDiscoveries > 0 && <span className="pill ok">{verifiedDiscoveries}</span>}
        </button>
      ))}
      <div style={{ marginTop: 'auto', padding: '10px 8px', borderTop: '1px solid var(--border-subtle)', fontSize: 11, color: 'var(--text-muted)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--accent-cyan)', marginBottom: 4 }}>
          <Cpu size={13} /> Scientific Epistemic Note
        </div>
        Emergent adaptation &amp; RL policies are tracked empirically without claims of sentience.
      </div>
    </aside>
  );
};
