import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { TopBar } from '../components/TopBar';
import { CreatorConsole } from '../components/CreatorConsole';
import { TerminalView } from '../components/views/TerminalView';
import { DatabaseView } from '../components/views/DatabaseView';
import { OrganismInspector } from '../components/OrganismInspector';
import { LivingWorldView } from '../components/views/LivingWorldView';
import { DashboardSnapshot, DynamicWorldSnapshot } from '../types';

vi.mock('../components/World3D', () => ({
  World3D: ({ avatarMode }: { avatarMode?: boolean }) => (
    <div data-testid="mock-world3d" data-avatar-mode={String(Boolean(avatarMode))} />
  ),
}));

const mockSummary: DashboardSnapshot = {
  run_id: 'run_test',
  running: false,
  emergency_stop: false,
  tps: 20,
  tick: 42,
  day: 1,
  season: 'spring',
  weather: 'clear',
  selection_pressure: 'standard',
  is_night: false,
  runtime_seconds: 2.5,
  last_tick_ms: 4.1,
  avg_tick_ms: 4.3,
  population: {
    total_tracked: 120,
    alive: 120,
    births: 0,
    deaths: 0,
    max_generation: 0,
    status_breakdown: { active: 120 },
    behaviour_breakdown: { explore: 120 },
    generation_distribution: { '0': 120 },
  },
  genetics: { diversity_index: 0.41, trait_means: {}, trait_stds: {} },
  learning: { avg_knowledge_score: 0.2, avg_recent_reward: 0.05, total_episodic_memories: 240, total_rl_updates: 240 },
  society: { social_edges: 5, total_messages: 10, active_groups: 2 },
  discoveries: { total_attempts: 2, verified_count: 1, recent: [] },
  resources: { biomass: 1200, mineral: 500, energy_crystal: 400, water: 900 },
  spatial: { occupied_cells: 64, total_cells: 625, avg_per_occupied_cell: 1.88 },
  tick_metrics: [],
};

describe('PROJECT EVOLIFE React Component Interactions', () => {
  it('TopBar triggers custom seed and population reset', () => {
    const onReset = vi.fn();
    render(
      <TopBar
        summary={mockSummary}
        wsConnected={true}
        onStart={vi.fn()}
        onPause={vi.fn()}
        onStep={vi.fn()}
        onReset={onReset}
        onSpeedChange={vi.fn()}
        onEmergencyStop={vi.fn()}
      />
    );

    fireEvent.click(screen.getByLabelText('Custom Reset Options'));
    fireEvent.change(screen.getByLabelText('Reset Seed'), { target: { value: '777' } });
    fireEvent.change(screen.getByLabelText('Reset Population'), { target: { value: '250' } });
    fireEvent.click(screen.getByText('Apply Reset'));

    expect(onReset).toHaveBeenCalledWith({ seed: 777, initial_population: 250 });
  });

  it('CreatorConsole submits query and renders answer and trace', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({
        query: 'Show me the oldest organism.',
        answer: 'Oldest living organism is org_00001.',
        trace: [{ agent: 'PopulationInspector', tool: 'organism_scan', summary: 'Scanned 120' }],
      }),
    } as Response);

    render(<CreatorConsole />);
    fireEvent.click(screen.getByText('Show me the oldest organism.'));

    await waitFor(() => {
      expect(screen.getByText('Oldest living organism is org_00001.')).toBeInTheDocument();
      expect(screen.getByText('PopulationInspector · organism_scan')).toBeInTheDocument();
    });
    fetchMock.mockRestore();
  });

  it('TerminalView lists, renames, executes, and deletes workspace files', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method || 'GET';
      if (url.includes('/api/terminal/files')) {
        return {
          ok: true,
          json: async () => ({ workspace: '/lab', files: [{ name: 'mod_a.py', size_bytes: 32 }] }),
        } as Response;
      }
      if (url.includes('/api/terminal/file/rename')) {
        return { ok: true, json: async () => ({ renamed: true, old_name: 'mod_a.py', new_name: 'mod_b.py' }) } as Response;
      }
      if (url.includes('/api/terminal/file') && method === 'DELETE') {
        return { ok: true, json: async () => ({ deleted: true, name: 'mod_a.py' }) } as Response;
      }
      if (url.includes('/api/terminal/file')) {
        return { ok: true, json: async () => ({ name: 'mod_a.py', content: 'print(123)' }) } as Response;
      }
      if (url.includes('/api/terminal/exec')) {
        return {
          ok: true,
          json: async () => ({ ok: true, blocked: false, exit_code: 0, duration_ms: 12, stdout: '123\n', stderr: '' }),
        } as Response;
      }
      return { ok: true, json: async () => ({}) } as Response;
    });

    render(<TerminalView />);
    await waitFor(() => expect(screen.getByText('mod_a.py')).toBeInTheDocument());

    fireEvent.click(screen.getByText('mod_a.py'));
    await waitFor(() => expect(screen.getByLabelText('Filename')).toHaveValue('mod_a.py'));

    fireEvent.change(screen.getByLabelText('Rename Target'), { target: { value: 'mod_b.py' } });
    fireEvent.click(screen.getByText('Rename'));
    await waitFor(() => expect(screen.getByLabelText('Filename')).toHaveValue('mod_b.py'));

    fireEvent.click(screen.getByText('Execute Isolated'));
    await waitFor(() => expect(screen.getByText('EXIT 0')).toBeInTheDocument());

    fireEvent.click(screen.getByLabelText('Delete mod_a.py'));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/api/terminal/file?name=mod_a.py'), expect.objectContaining({ method: 'DELETE' })));
    fetchMock.mockRestore();
  });

  it('DatabaseView invokes onWorldRestored on checkpoint restore and supports prune', async () => {
    const onWorldRestored = vi.fn();
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/api/database/restore/7')) {
        return { ok: true, json: async () => ({ restored: true, tick: 100 }) } as Response;
      }
      if (url.includes('/api/database/prune')) {
        return { ok: true, json: async () => ({ pruned: 3, keep_latest: 20 }) } as Response;
      }
      return {
        ok: true,
        json: async () => ({
          stats: { backend: 'sqlite', sqlite_path: 'data/evolife.sqlite', size_kb: 42, schema_version: 4, table_counts: { checkpoints: 5, organisms: 120, lab_tasks: 5, dev_history: 1 } },
          checkpoints: [{ id: 7, run_id: 'r1', tick: 100, day: 0, season: 'spring', weather: 'clear', alive_count: 120, max_generation: 1, created_at: '2026-12-08' }],
          audit_logs: [],
        }),
      } as Response;
    });

    render(<DatabaseView onWorldRestored={onWorldRestored} />);
    await waitFor(() => expect(screen.getByText('Restore')).toBeInTheDocument());
    fireEvent.click(screen.getByText('Restore'));
    await waitFor(() => expect(onWorldRestored).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByText('Prune'));
    await waitFor(() => expect(screen.getByText(/Pruned 3 old checkpoints/)).toBeInTheDocument());
    fetchMock.mockRestore();
  });

  it('OrganismInspector displays NPC civic fields and sends Talk to NPC requests', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('/api/organisms/org_00001/talk')) {
        return {
          ok: true,
          json: async () => ({ reply: 'Welcome to Free City Cafe!' }),
        } as Response;
      }
      return {
        ok: true,
        json: async () => ({
          id: 'org_00001',
          generation: 2,
          parent_ids: [],
          birth_timestamp: '2026-12-17',
          birth_tick: 1,
          age: 50,
          status: 'active',
          lineage_id: 'lin_1',
          x: 10,
          y: 10,
          z: 0,
          heading: 0,
          energy: 0.85,
          health: 0.95,
          hunger: 0.1,
          knowledge_score: 0.72,
          memory_count: 12,
          current_objective: 'work_building',
          dominant_trait: 'cooperator',
          fitness_estimate: 0.91,
          npc_name: 'Guy-001',
          role: 'barista',
          mood: 'inspired',
          credits: 240,
          autonomy_score: 0.84,
          genetics: {
            exploration_tendency: 0.5,
            resource_preference: {},
            movement_speed: 1.0,
            turn_rate: 0.5,
            vision_range: 10,
            memory_capacity: 50,
            learning_rate: 0.1,
            communication_tendency: 0.8,
            cooperation_tendency: 0.9,
            risk_preference: 0.3,
            energy_efficiency: 0.7,
            problem_solving_strategy: {},
          },
          observations: { biome: 'savanna_plains' },
          recent_memories: [],
          learned_q_summary: {},
          social_connections: [],
          offspring_count: 1,
          tasks_solved: 4,
          cooperation_count: 6,
          experiment_count: 2,
          resources_gathered: 10,
        }),
      } as Response;
    });

    render(
      <OrganismInspector
        organismId="org_00001"
        followSelected={false}
        onToggleFollow={vi.fn()}
        onClose={vi.fn()}
      />
    );

    await waitFor(() => expect(screen.getByText('Guy-001')).toBeInTheDocument());
    expect(screen.getByText('Role: barista')).toBeInTheDocument();
    expect(screen.getByText('Mood: inspired')).toBeInTheDocument();
    expect(screen.getByText('240')).toBeInTheDocument();
    expect(screen.getByText('0.84')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Talk to NPC'), { target: { value: 'Hello Guy!' } });
    fireEvent.click(screen.getByText('Talk'));

    await waitFor(() => {
      expect(screen.getByText('Welcome to Free City Cafe!')).toBeInTheDocument();
    });
    fetchMock.mockRestore();
  });

  it('LivingWorldView toggles Avatar Mode, shows WASD/E hint, and renders live NPC chatter', () => {
    const mockWorld: DynamicWorldSnapshot = {
      tick: 10,
      day: 1,
      season: 'spring',
      time_of_day: 0.4,
      sunlight: 0.9,
      is_night: false,
      weather: 'clear',
      selection_pressure: 'standard',
      resource_totals: {},
      hazards: [],
      biomass_nodes: [],
      crystal_nodes: [],
      player_avatar: {
        x: 50,
        y: 50,
        z: 0,
        heading: 0,
        speed: 1,
        credits: 150,
        mode: 'avatar',
        nearby_npc_ids: [],
        last_interaction: null,
      },
      npc_chatter: [
        { id: 'c1', npc_name: 'Millie-014', role: 'researcher', message: 'Analyzing crystal resonance near Academy.' },
      ],
    };

    render(
      <LivingWorldView
        terrain={null}
        world={mockWorld}
        organisms={[]}
        summary={mockSummary}
        selectedOrganismId={null}
        onSelectOrganism={vi.fn()}
      />
    );

    expect(screen.getByText(/Millie-014/)).toBeInTheDocument();
    expect(screen.getByText(/Analyzing crystal resonance near Academy\./)).toBeInTheDocument();
    expect(screen.getByTestId('mock-world3d')).toHaveAttribute('data-avatar-mode', 'false');

    fireEvent.click(screen.getByText('Avatar Mode'));
    expect(screen.getByTestId('mock-world3d')).toHaveAttribute('data-avatar-mode', 'true');
    expect(screen.getByText(/AVATAR MODE ACTIVE/)).toBeInTheDocument();
    expect(screen.getByText(/WASD \/ Arrows/)).toBeInTheDocument();
  });
});
