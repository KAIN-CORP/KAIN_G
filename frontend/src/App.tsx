import React, { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { apiGet, apiPost, wsUrl } from './api/client';
import { CompactOrganism, DashboardSnapshot, DynamicWorldSnapshot, NavTab, TerrainSnapshot } from './types';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { LivingWorldView } from './components/views/LivingWorldView';

const PopulationView = lazy(() => import('./components/views/PopulationView').then((m) => ({ default: m.PopulationView })));
const EvolutionView = lazy(() => import('./components/views/EvolutionView').then((m) => ({ default: m.EvolutionView })));
const GeneticsView = lazy(() => import('./components/views/GeneticsView').then((m) => ({ default: m.GeneticsView })));
const IntelligenceView = lazy(() => import('./components/views/IntelligenceView').then((m) => ({ default: m.IntelligenceView })));
const SocietyView = lazy(() => import('./components/views/SocietyView').then((m) => ({ default: m.SocietyView })));
const DiscoveriesView = lazy(() => import('./components/views/DiscoveriesView').then((m) => ({ default: m.DiscoveriesView })));
const TechLabView = lazy(() => import('./components/views/TechLabView').then((m) => ({ default: m.TechLabView })));
const TerminalView = lazy(() => import('./components/views/TerminalView').then((m) => ({ default: m.TerminalView })));
const DatabaseView = lazy(() => import('./components/views/DatabaseView').then((m) => ({ default: m.DatabaseView })));
const SettingsView = lazy(() => import('./components/views/SettingsView').then((m) => ({ default: m.SettingsView })));

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('living_world');
  const [wsConnected, setWsConnected] = useState(false);
  const [terrain, setTerrain] = useState<TerrainSnapshot | null>(null);
  const [world, setWorld] = useState<DynamicWorldSnapshot | null>(null);
  const [organisms, setOrganisms] = useState<CompactOrganism[]>([]);
  const [summary, setSummary] = useState<DashboardSnapshot | null>(null);
  const [selectedOrganismId, setSelectedOrganismId] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const refreshWorldAndStatus = async () => {
    const [t, s] = await Promise.all([
      apiGet<TerrainSnapshot>('/api/world/terrain'),
      apiGet<DashboardSnapshot>('/api/sim/status'),
    ]);
    setTerrain(t);
    setSummary(s);
  };

  useEffect(() => {
    refreshWorldAndStatus().catch(() => {});

    let closed = false;
    let retryTimer: number | undefined;

    const connect = () => {
      if (closed) return;
      const ws = new WebSocket(wsUrl('/ws/stream'));
      wsRef.current = ws;

      ws.onopen = () => setWsConnected(true);
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === 'terrain') {
            setTerrain(msg.terrain);
          } else if (msg.type === 'frame') {
            setWorld(msg.world);
            setOrganisms(msg.organisms);
            setSummary(msg.summary);
          }
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        setWsConnected(false);
        if (!closed) {
          retryTimer = window.setTimeout(connect, 1500);
        }
      };
      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      closed = true;
      if (retryTimer) clearTimeout(retryTimer);
      wsRef.current?.close();
    };
  }, []);

  const refreshStatus = () => apiGet<DashboardSnapshot>('/api/sim/status').then(setSummary).catch(() => {});

  const runAction = async (fn: () => Promise<void>) => {
    try {
      setErrorBanner(null);
      await fn();
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : String(err));
    }
  };

  const handleStart = () => runAction(async () => {
    await apiPost('/api/sim/start');
    await refreshStatus();
  });
  const handlePause = () => runAction(async () => {
    await apiPost('/api/sim/pause');
    await refreshStatus();
  });
  const handleStep = () => runAction(async () => {
    await apiPost('/api/sim/step?steps=10');
    await refreshStatus();
  });
  const handleReset = (opts?: { seed?: number; initial_population?: number }) => runAction(async () => {
    setSelectedOrganismId(null);
    await apiPost('/api/sim/reset', opts ?? {});
    await refreshWorldAndStatus();
  });
  const handleWorldRestored = () => runAction(async () => {
    setSelectedOrganismId(null);
    await refreshWorldAndStatus();
  });
  const handleSpeed = (tps: number) => runAction(async () => {
    await apiPost('/api/sim/speed', { tps });
    await refreshStatus();
  });
  const handleEmergencyStop = () => runAction(async () => {
    await apiPost('/api/settings/emergency-stop?action=trigger');
    await refreshStatus();
  });

  return (
    <div className="app-shell">
      <TopBar
        summary={summary}
        wsConnected={wsConnected}
        onStart={handleStart}
        onPause={handlePause}
        onStep={handleStep}
        onReset={handleReset}
        onSpeedChange={handleSpeed}
        onEmergencyStop={handleEmergencyStop}
      />

      <Sidebar
        activeTab={activeTab}
        onSelect={setActiveTab}
        aliveCount={summary?.population.alive ?? 0}
        verifiedDiscoveries={summary?.discoveries.verified_count ?? 0}
      />

      <main className={`main-stage ${activeTab === 'living_world' ? 'full-bleed' : ''}`}>
        {errorBanner && (
          <div
            role="alert"
            data-testid="error-banner"
            style={{
              position: activeTab === 'living_world' ? 'absolute' : 'relative',
              top: activeTab === 'living_world' ? 12 : 0,
              left: activeTab === 'living_world' ? '50%' : undefined,
              transform: activeTab === 'living_world' ? 'translateX(-50%)' : undefined,
              zIndex: 60,
              marginBottom: activeTab === 'living_world' ? 0 : 12,
              padding: '8px 14px',
              background: 'rgba(159, 18, 57, 0.94)',
              border: '1px solid #fb7185',
              borderRadius: 6,
              color: '#fff1f2',
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              fontSize: 12,
            }}
          >
            <span>{errorBanner}</span>
            <button
              className="btn"
              style={{ padding: '2px 8px', fontSize: 11, background: 'rgba(0,0,0,0.25)', color: '#fff' }}
              onClick={() => setErrorBanner(null)}
            >
              Dismiss
            </button>
          </div>
        )}

        {activeTab === 'living_world' && (
          <LivingWorldView
            terrain={terrain}
            world={world}
            organisms={organisms}
            summary={summary}
            selectedOrganismId={selectedOrganismId}
            onSelectOrganism={setSelectedOrganismId}
            onError={setErrorBanner}
          />
        )}
        <Suspense fallback={<div className="card" style={{ padding: 20 }}>Loading view...</div>}>
          {activeTab === 'population' && (
            <PopulationView
              summary={summary}
              selectedOrganismId={selectedOrganismId}
              onSelectOrganism={setSelectedOrganismId}
            />
          )}
          {activeTab === 'evolution' && <EvolutionView summary={summary} />}
          {activeTab === 'genetics' && <GeneticsView summary={summary} />}
          {activeTab === 'intelligence' && <IntelligenceView />}
          {activeTab === 'society' && <SocietyView />}
          {activeTab === 'discoveries' && <DiscoveriesView />}
          {activeTab === 'tech_lab' && <TechLabView onError={setErrorBanner} />}
          {activeTab === 'terminal' && <TerminalView onError={setErrorBanner} />}
          {activeTab === 'database' && <DatabaseView onWorldRestored={handleWorldRestored} onError={setErrorBanner} />}
          {activeTab === 'settings' && <SettingsView onError={setErrorBanner} onSettingsChanged={refreshStatus} />}
        </Suspense>
      </main>
    </div>
  );
};
