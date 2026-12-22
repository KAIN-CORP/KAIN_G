import React, { useEffect, useState } from 'react';
import { GlobeLock, ShieldAlert, ShieldCheck, Sliders } from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';

export const SettingsView: React.FC<{ onError?: (msg: string | null) => void; onSettingsChanged?: () => void }> = ({
  onError,
  onSettingsChanged,
}) => {
  const [settings, setSettings] = useState<{
    config: {
      simulation: { carrying_capacity: number; checkpoint_interval_ticks: number; max_checkpoints_retained: number };
      genetics: { mutation_rate: number };
      learning: { exploration_epsilon_base: number };
      environment: { resource_regrowth_rate: number };
      security: {
        allow_outbound_network: boolean;
        allow_software_install: boolean;
        allow_external_file_writes: boolean;
        allow_deployments: boolean;
        emergency_stop: boolean;
        network_allowlist: string[];
      };
    };
    llm: Record<string, unknown>;
  } | null>(null);

  const [carryCap, setCarryCap] = useState(2200);
  const [maxRetained, setMaxRetained] = useState(20);
  const [mutRate, setMutRate] = useState(0.14);
  const [regrowth, setRegrowth] = useState(0.022);
  const [tuneMsg, setTuneMsg] = useState('');

  const [bridgeUrl, setBridgeUrl] = useState('https://docs.python.org/3/');
  const [bridgeApproved, setBridgeApproved] = useState(false);
  const [bridgeResult, setBridgeResult] = useState<string>('');
  const [pkgName, setPkgName] = useState('numpy');
  const [deployApp, setDeployApp] = useState('telemetry_analyzer');

  const load = () => {
    apiGet<NonNullable<typeof settings>>('/api/settings')
      .then((d) => {
        setSettings(d);
        setCarryCap(d.config.simulation.carrying_capacity);
        setMaxRetained(d.config.simulation.max_checkpoints_retained ?? 20);
        setMutRate(d.config.genetics.mutation_rate);
        setRegrowth(d.config.environment.resource_regrowth_rate);
      })
      .catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const security = settings?.config.security;

  const toggleSec = async (key: string, val: boolean) => {
    try {
      onError?.(null);
      await apiPost('/api/settings/security', { [key]: val });
      load();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const handleEmergency = async (action: 'trigger' | 'clear') => {
    try {
      onError?.(null);
      await apiPost(`/api/settings/emergency-stop?action=${action}`);
      load();
      onSettingsChanged?.();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const saveSimParams = async () => {
    try {
      onError?.(null);
      await apiPost('/api/settings/simulation', {
        carrying_capacity: carryCap,
        max_checkpoints_retained: maxRetained,
        mutation_rate: mutRate,
        resource_regrowth_rate: regrowth,
      });
      setTuneMsg('Saved runtime parameters & logged audit event.');
      load();
      onSettingsChanged?.();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const testBridge = async () => {
    try {
      const res = await apiPost<Record<string, unknown>>('/api/bridge/fetch', {
        url: bridgeUrl,
        user_approved: bridgeApproved,
      });
      setBridgeResult(`ALLOWED (${res.status_code}): ${String(res.preview ?? '').slice(0, 140)}`);
    } catch (err) {
      setBridgeResult(String(err));
    }
  };

  const testInstallGate = async () => {
    try {
      const res = await apiPost<Record<string, unknown>>('/api/bridge/install-package', {
        package_name: pkgName,
        user_approved: bridgeApproved,
        dry_run: true,
      });
      setBridgeResult(`INSTALL GATE OK: ${JSON.stringify(res)}`);
    } catch (err) {
      setBridgeResult(String(err));
    }
  };

  const testDeployGate = async () => {
    try {
      const res = await apiPost<Record<string, unknown>>('/api/bridge/deploy', {
        app_name: deployApp,
        target: 'local_staging',
        user_approved: bridgeApproved,
      });
      setBridgeResult(`DEPLOY GATE OK: ${JSON.stringify(res)}`);
    } catch (err) {
      setBridgeResult(String(err));
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div className="grid-2">
        <div className="card">
          <div className="card-title">
            <span>External-World Permission Boundary</span>
            {security?.emergency_stop ? (
              <button className="btn btn-primary" onClick={() => handleEmergency('clear')}>
                <ShieldCheck size={14} /> Clear Emergency Stop
              </button>
            ) : (
              <button className="btn btn-danger" onClick={() => handleEmergency('trigger')}>
                <ShieldAlert size={14} /> Trigger Emergency Stop
              </button>
            )}
          </div>
          {security && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {(
                [
                  ['allow_outbound_network', 'Explicit Outbound Network Research'],
                  ['allow_software_install', 'Explicit Software Installation'],
                  ['allow_external_file_writes', 'External File Modifications Outside Workspace'],
                  ['allow_deployments', 'External Deployments & Transactions'],
                ] as const
              ).map(([k, label]) => (
                <label key={k} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '6px 8px', background: 'rgba(255,255,255,0.03)', borderRadius: 6 }}>
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    checked={Boolean(security[k])}
                    onChange={(e) => toggleSec(k, e.target.checked)}
                  />
                </label>
              ))}
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4 }}>Allowed Outbound Domains (Allowlist)</div>
                <div className="mono" style={{ fontSize: 11 }}>{security.network_allowlist.join(', ')}</div>
              </div>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-title">
            <span>Runtime Simulation &amp; Genetics Tuner</span>
            <button className="btn btn-primary" onClick={saveSimParams}>
              <Sliders size={13} /> Apply Parameters
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
            <label style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Carrying Capacity ({carryCap})</span>
              <input type="number" min={100} max={20000} step={100} value={carryCap} onChange={(e) => setCarryCap(Number(e.target.value))} style={{ width: 110 }} />
            </label>
            <label style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Max Checkpoints Retained ({maxRetained})</span>
              <input type="number" min={2} max={500} step={1} value={maxRetained} onChange={(e) => setMaxRetained(Number(e.target.value))} style={{ width: 110 }} />
            </label>
            <label style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Genetic Mutation Rate ({mutRate.toFixed(2)})</span>
              <input type="range" min={0} max={0.5} step={0.01} value={mutRate} onChange={(e) => setMutRate(Number(e.target.value))} style={{ width: 150 }} />
            </label>
            <label style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Resource Regrowth Rate ({regrowth.toFixed(3)})</span>
              <input type="range" min={0.002} max={0.1} step={0.002} value={regrowth} onChange={(e) => setRegrowth(Number(e.target.value))} style={{ width: 150 }} />
            </label>
            {tuneMsg && <div className="mono" style={{ fontSize: 11, color: '#6ee7b7' }}>{tuneMsg}</div>}
          </div>

          <div className="card-title" style={{ marginTop: 14 }}>
            <span><GlobeLock size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />Bridge Fetch Gate Tester</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <input className="mono" value={bridgeUrl} onChange={(e) => setBridgeUrl(e.target.value)} />
            <label style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 11.5 }}>
              <input type="checkbox" checked={bridgeApproved} onChange={(e) => setBridgeApproved(e.target.checked)} />
              Explicit one-request user approval
              <button className="btn btn-cyan" style={{ marginLeft: 'auto', padding: '4px 10px' }} onClick={testBridge}>
                Test Fetch
              </button>
            </label>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <input className="mono" value={pkgName} onChange={(e) => setPkgName(e.target.value)} style={{ width: 120 }} placeholder="package" />
              <button className="btn" style={{ fontSize: 11 }} onClick={testInstallGate}>Test Install Gate</button>
              <input className="mono" value={deployApp} onChange={(e) => setDeployApp(e.target.value)} style={{ width: 130 }} placeholder="app_name" />
              <button className="btn" style={{ fontSize: 11 }} onClick={testDeployGate}>Test Deploy Gate</button>
            </div>
            {bridgeResult && <div className="mono" style={{ fontSize: 10.5, color: 'var(--text-muted)', wordBreak: 'break-word' }}>{bridgeResult}</div>}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Active Simulation &amp; Backend Configuration</div>
        <pre className="mono" style={{ fontSize: 11, background: '#070c16', padding: 10, borderRadius: 6, maxHeight: 260, overflow: 'auto', margin: 0 }}>
          {JSON.stringify(settings, null, 2)}
        </pre>
      </div>
    </div>
  );
};
