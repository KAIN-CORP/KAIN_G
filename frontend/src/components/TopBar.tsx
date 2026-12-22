import React, { useState } from 'react';
import { OctagonAlert, Pause, Play, RotateCcw, SlidersHorizontal, StepForward } from 'lucide-react';
import { DashboardSnapshot } from '../types';

interface TopBarProps {
  summary: DashboardSnapshot | null;
  wsConnected: boolean;
  onStart: () => void;
  onPause: () => void;
  onStep: () => void;
  onReset: (opts?: { seed?: number; initial_population?: number }) => void;
  onSpeedChange: (tps: number) => void;
  onEmergencyStop: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  summary,
  wsConnected,
  onStart,
  onPause,
  onStep,
  onReset,
  onSpeedChange,
  onEmergencyStop,
}) => {
  const running = summary?.running ?? false;
  const emergency = summary?.emergency_stop ?? false;
  const tps = summary?.tps ?? 20;

  const [showResetOpts, setShowResetOpts] = useState(false);
  const [seedInput, setSeedInput] = useState('42');
  const [popInput, setPopInput] = useState('1000');

  const submitCustomReset = () => {
    const seed = Number(seedInput);
    const pop = Number(popInput);
    onReset({
      seed: Number.isFinite(seed) ? Math.trunc(seed) : undefined,
      initial_population: Number.isFinite(pop) && pop >= 10 ? Math.trunc(pop) : undefined,
    });
    setShowResetOpts(false);
  };

  return (
    <header className="topbar" style={{ position: 'relative' }}>
      <div className="brand">
        <span>PROJECT EVOLIFE</span>
        <span className="brand-badge">GENESIS 0.1</span>
        <span className={`pill ${wsConnected ? 'ok' : 'warn'}`}>{wsConnected ? 'WS LIVE' : 'CONNECTING'}</span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        {running ? (
          <button className="btn btn-cyan" onClick={onPause}>
            <Pause size={13} /> Pause
          </button>
        ) : (
          <button className="btn btn-primary" onClick={onStart} title={emergency ? 'Emergency Stop active' : 'Start simulation'}>
            <Play size={13} /> Start
          </button>
        )}
        <button className="btn" onClick={onStep} disabled={running} title="Advance 10 ticks">
          <StepForward size={13} /> Step +10
        </button>
        <button className="btn" onClick={() => onReset()} title="Quick Reset">
          <RotateCcw size={13} /> Reset
        </button>
        <button
          className="btn"
          aria-label="Custom Reset Options"
          title="Custom seed & initial population reset"
          onClick={() => setShowResetOpts((v) => !v)}
        >
          <SlidersHorizontal size={13} />
        </button>

        {showResetOpts && (
          <div
            className="card"
            style={{
              position: 'absolute',
              top: 48,
              left: 300,
              zIndex: 80,
              padding: 10,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              boxShadow: '0 10px 30px rgba(0,0,0,0.6)',
            }}
          >
            <label style={{ fontSize: 11 }}>
              Seed{' '}
              <input
                aria-label="Reset Seed"
                type="number"
                value={seedInput}
                onChange={(e) => setSeedInput(e.target.value)}
                style={{ width: 70 }}
              />
            </label>
            <label style={{ fontSize: 11 }}>
              Pop{' '}
              <input
                aria-label="Reset Population"
                type="number"
                min={10}
                max={20000}
                value={popInput}
                onChange={(e) => setPopInput(e.target.value)}
                style={{ width: 76 }}
              />
            </label>
            <button className="btn btn-primary" style={{ fontSize: 11 }} onClick={submitCustomReset}>
              Apply Reset
            </button>
          </div>
        )}

        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginLeft: 8, padding: '0 8px', borderLeft: '1px solid var(--border-subtle)' }}>
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>Speed</span>
          <input
            type="range"
            min={1}
            max={60}
            step={1}
            value={tps}
            onChange={(e) => onSpeedChange(Number(e.target.value))}
            style={{ width: 92, padding: 0 }}
          />
          <span className="mono" style={{ fontSize: 11, minWidth: 48 }}>
            {tps} TPS
          </span>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span className="mono" style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>
          Tick <b style={{ color: 'var(--text-primary)' }}>{summary?.tick ?? 0}</b> · Day {summary?.day ?? 0} ·{' '}
          {summary?.season ?? 'spring'} · {summary?.weather ?? 'clear'} · {summary?.avg_tick_ms ?? 0} ms/tick
        </span>
        <button className="btn btn-danger" onClick={onEmergencyStop}>
          <OctagonAlert size={13} /> {emergency ? 'STOPPED (Clear in Settings)' : 'Emergency Stop'}
        </button>
      </div>
    </header>
  );
};
