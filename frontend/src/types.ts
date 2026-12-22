export type NavTab =
  | 'living_world'
  | 'population'
  | 'evolution'
  | 'genetics'
  | 'intelligence'
  | 'society'
  | 'discoveries'
  | 'tech_lab'
  | 'terminal'
  | 'database'
  | 'settings';

export type CompactOrganism = [
  string, // 0: id
  number, // 1: x
  number, // 2: y
  number, // 3: z
  number, // 4: heading
  number, // 5: generation
  number, // 6: energy
  number, // 7: health
  string, // 8: status
  string, // 9: dominant_trait
  string  // 10: lineage_id
];

export interface CityRoad {
  id?: string;
  name?: string;
  kind?: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  width: number;
}

export interface CityBuilding {
  id: string;
  name: string;
  kind: string;
  x: number;
  y: number;
  z: number;
  width: number;
  depth: number;
  height: number;
  color_hex: string;
  capacity: number;
}

export interface CityTerrainData {
  roads: CityRoad[];
  buildings: CityBuilding[];
}

export interface TerrainSnapshot {
  width: number;
  height: number;
  grid_res: number;
  elevation: number[][];
  biomes: string[][];
  energy_sources: Array<{ id: string; kind: string; x: number; y: number; z: number; radius: number }>;
  obstacles: Array<{ id: string; kind: string; x: number; y: number; z: number; radius: number; height: number }>;
  habitats: Array<{ id: string; name: string; biome: string; x: number; y: number; radius: number }>;
  city?: CityTerrainData;
}

export interface CityVehicle {
  id: string;
  kind: string;
  x: number;
  y: number;
  z: number;
  heading: number;
  speed?: number;
  color_hex?: string;
}

export interface PlayerAvatar {
  x: number;
  y: number;
  z: number;
  heading: number;
  speed: number;
  credits: number;
  mode: string;
  nearby_npc_ids: string[];
  last_interaction: string | null;
}

export interface NpcChatterItem {
  id?: string;
  tick?: number;
  npc_id?: string;
  npc_name?: string;
  speaker?: string;
  role?: string;
  message?: string;
  text?: string;
}

export interface DynamicWorldSnapshot {
  tick: number;
  day: number;
  season: string;
  time_of_day: number;
  sunlight: number;
  is_night: boolean;
  weather: string;
  selection_pressure: string;
  resource_totals: Record<string, number>;
  hazards: Array<{ id: string; kind: string; x: number; y: number; radius: number; severity: number }>;
  biomass_nodes: number[][];
  crystal_nodes: number[][];
  vehicles?: CityVehicle[];
  player_avatar?: PlayerAvatar | null;
  npc_chatter?: NpcChatterItem[];
}

export interface TickMetricPoint {
  tick: number;
  population: number;
  births: number;
  deaths: number;
  diversity_index: number;
  avg_knowledge: number;
  avg_reward: number;
  total_biomass: number;
}

export interface DashboardSnapshot {
  run_id: string;
  running: boolean;
  emergency_stop: boolean;
  tps: number;
  tick: number;
  day: number;
  season: string;
  weather: string;
  selection_pressure: string;
  is_night: boolean;
  runtime_seconds: number;
  last_tick_ms: number;
  avg_tick_ms: number;
  population: {
    total_tracked: number;
    alive: number;
    births: number;
    deaths: number;
    max_generation: number;
    status_breakdown: Record<string, number>;
    behaviour_breakdown: Record<string, number>;
    generation_distribution: Record<string, number>;
  };
  genetics: {
    diversity_index: number;
    trait_means: Record<string, number>;
    trait_stds: Record<string, number>;
  };
  learning: {
    avg_knowledge_score: number;
    avg_recent_reward: number;
    total_episodic_memories: number;
    total_rl_updates: number;
  };
  society: {
    social_edges: number;
    total_messages: number;
    active_groups: number;
  };
  discoveries: {
    total_attempts: number;
    verified_count: number;
    recent: DiscoveryItem[];
  };
  resources: Record<string, number>;
  spatial: {
    occupied_cells: number;
    total_cells: number;
    avg_per_occupied_cell: number;
  };
  tick_metrics: TickMetricPoint[];
}

export interface OrganismSummary {
  id: string;
  generation: number;
  parent_ids: string[];
  birth_timestamp: string;
  birth_tick: number;
  age: number;
  status: string;
  lineage_id: string;
  x: number;
  y: number;
  z: number;
  heading: number;
  energy: number;
  health: number;
  hunger: number;
  knowledge_score: number;
  memory_count: number;
  current_objective: string;
  dominant_trait: string;
  fitness_estimate: number;
}

export interface OrganismDetail extends OrganismSummary {
  genetics: {
    exploration_tendency: number;
    resource_preference: Record<string, number>;
    movement_speed: number;
    turn_rate: number;
    vision_range: number;
    memory_capacity: number;
    learning_rate: number;
    communication_tendency: number;
    cooperation_tendency: number;
    risk_preference: number;
    energy_efficiency: number;
    problem_solving_strategy: Record<string, number>;
  };
  observations: Record<string, unknown>;
  recent_memories: Array<{
    tick: number;
    context: string;
    action: string;
    reward: number;
    outcome: string;
  }>;
  learned_q_summary: Record<string, Record<string, number>>;
  social_connections: Array<{ peer_id: string; weight: number }>;
  offspring_count: number;
  tasks_solved: number;
  cooperation_count: number;
  experiment_count: number;
  resources_gathered: number;
  npc_name?: string;
  role?: string;
  mood?: string;
  credits?: number;
  autonomy_score?: number;
}

export interface DiscoveryItem {
  discovery_id: string;
  task_id: string;
  discoverer_id: string;
  discoverer_group: string[];
  timestamp: string;
  tick: number;
  experimental_conditions: Record<string, unknown>;
  proposed_solution: unknown;
  verification_result: boolean;
  verification_details: string;
  reproducibility_score: number;
  sharing_history?: Array<{ tick: number; from_id: string; to_ids: string[]; task_id: string }>;
  origin: string;
}

export interface ConsoleResponse {
  query: string;
  answer: string;
  data?: Record<string, unknown> | null;
  trace: Array<{ agent: string; tool: string; summary: string }>;
}
