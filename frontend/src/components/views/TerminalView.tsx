import React, { useEffect, useState } from 'react';
import { Pencil, Play, Trash2 } from 'lucide-react';
import { apiDelete, apiGet, apiPost } from '../../api/client';

const STARTER_CODE = `# Isolated Civilization Lab Sandbox (no host escape / no env secrets)
import math

def analyze_efficiency(speeds, efficiencies):
    return [round(e / max(0.1, s), 3) for s, e in zip(speeds, efficiencies)]

print("Efficiency ratios:", analyze_efficiency([0.4, 0.7, 0.9], [0.8, 0.6, 0.4]))
print("Sqrt(2):", round(math.sqrt(2), 6))
`;

export const TerminalView: React.FC<{ onError?: (msg: string | null) => void }> = ({ onError }) => {
  const [filename, setFilename] = useState('experiment.py');
  const [renameTo, setRenameTo] = useState('');
  const [code, setCode] = useState(STARTER_CODE);
  const [output, setOutput] = useState<Record<string, unknown> | null>(null);
  const [files, setFiles] = useState<Array<{ name: string; size_bytes: number }>>([]);
  const [workspace, setWorkspace] = useState('');

  const refreshFiles = () => {
    apiGet<{ workspace: string; files: Array<{ name: string; size_bytes: number }> }>('/api/terminal/files')
      .then((d) => {
        setFiles(d.files);
        setWorkspace(d.workspace);
      })
      .catch(() => {});
  };

  useEffect(() => {
    refreshFiles();
  }, []);

  const runCode = async () => {
    try {
      onError?.(null);
      const res = await apiPost<Record<string, unknown>>('/api/terminal/exec', { filename, code });
      setOutput(res);
      refreshFiles();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const openFile = async (name: string) => {
    try {
      onError?.(null);
      const d = await apiGet<{ name: string; content: string }>(`/api/terminal/file?name=${encodeURIComponent(name)}`);
      setFilename(d.name);
      setRenameTo(d.name);
      setCode(d.content);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const renameFile = async () => {
    if (!renameTo.trim() || renameTo.trim() === filename) return;
    try {
      onError?.(null);
      const res = await apiPost<{ new_name: string }>('/api/terminal/file/rename', {
        old_name: filename,
        new_name: renameTo.trim(),
      });
      setFilename(res.new_name);
      setRenameTo(res.new_name);
      refreshFiles();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  const deleteFile = async (name: string) => {
    try {
      onError?.(null);
      await apiDelete(`/api/terminal/file?name=${encodeURIComponent(name)}`);
      refreshFiles();
    } catch (err) {
      onError?.(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '270px 1fr', gap: 12 }}>
      <div className="card">
        <div className="card-title">Isolated Lab Workspace</div>
        <div className="mono" style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 8, wordBreak: 'break-all' }}>
          {workspace}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 420, overflowY: 'auto' }}>
          {files.length === 0 ? (
            <div style={{ color: 'var(--text-muted)' }}>No workspace files yet.</div>
          ) : (
            files.map((f) => (
              <div key={f.name} style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                <button className="btn" style={{ flex: 1, justifyContent: 'space-between', fontSize: 11 }} onClick={() => openFile(f.name)}>
                  <span className="mono" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{f.name}</span>
                  <span style={{ color: 'var(--text-muted)' }}>{f.size_bytes}B</span>
                </button>
                <button
                  className="btn"
                  aria-label={`Delete ${f.name}`}
                  title={`Delete ${f.name}`}
                  style={{ padding: '4px 6px' }}
                  onClick={() => deleteFile(f.name)}
                >
                  <Trash2 size={12} />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div className="card-title" style={{ flexWrap: 'wrap', gap: 8 }}>
          <span>Civilization Development Terminal (Multi-File AST + Subprocess Isolated)</span>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            <input value={filename} onChange={(e) => setFilename(e.target.value)} style={{ width: 155 }} className="mono" aria-label="Filename" />
            <input value={renameTo} onChange={(e) => setRenameTo(e.target.value)} placeholder="Rename to..." style={{ width: 140 }} className="mono" aria-label="Rename Target" />
            <button className="btn" onClick={renameFile} title="Rename current workspace file">
              <Pencil size={12} /> Rename
            </button>
            <button className="btn btn-primary" onClick={runCode}>
              <Play size={13} /> Execute Isolated
            </button>
          </div>
        </div>
        <textarea
          rows={14}
          className="mono"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          style={{ width: '100%', lineHeight: 1.45 }}
        />
        {output && (
          <div style={{ padding: 10, background: '#070c16', borderRadius: 6, border: '1px solid var(--border-subtle)' }}>
            <div style={{ display: 'flex', gap: 8, marginBottom: 6 }}>
              <span className={`pill ${output.ok ? 'ok' : 'bad'}`}>{output.ok ? 'EXIT 0' : `EXIT ${output.exit_code}`}</span>
              {Boolean(output.blocked) && <span className="pill bad">SANDBOX BLOCKED</span>}
              <span className="pill">{String(output.duration_ms ?? 0)} ms</span>
            </div>
            {Boolean(output.stdout) && <pre className="mono" style={{ margin: 0, color: '#6ee7b7', whiteSpace: 'pre-wrap' }}>{String(output.stdout)}</pre>}
            {Boolean(output.stderr) && <pre className="mono" style={{ margin: 0, color: '#fda4af', whiteSpace: 'pre-wrap' }}>{String(output.stderr)}</pre>}
          </div>
        )}
      </div>
    </div>
  );
};
