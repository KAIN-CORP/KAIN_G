import React, { useEffect, useRef } from 'react';
import {
  ACESFilmicToneMapping,
  BoxGeometry,
  BufferAttribute,
  BufferGeometry,
  Color,
  ConeGeometry,
  CylinderGeometry,
  DirectionalLight,
  DodecahedronGeometry,
  DoubleSide,
  DynamicDrawUsage,
  FogExp2,
  GridHelper,
  Group,
  HemisphereLight,
  InstancedMesh,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Object3D,
  OctahedronGeometry,
  PerspectiveCamera,
  PlaneGeometry,
  Points,
  PointsMaterial,
  Raycaster,
  RingGeometry,
  Scene,
  SphereGeometry,
  TorusGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { apiPost } from '../api/client';
import { CompactOrganism, DynamicWorldSnapshot, PlayerAvatar, TerrainSnapshot } from '../types';

interface World3DProps {
  terrain: TerrainSnapshot | null;
  world: DynamicWorldSnapshot | null;
  organisms: CompactOrganism[];
  selectedOrganismId: string | null;
  followSelected: boolean;
  avatarMode?: boolean;
  onSelectOrganism: (id: string | null) => void;
  onPlayerAction?: (message: string) => void;
}

const BIOME_COLORS: Record<string, [number, number, number]> = {
  shallow_basin: [0.06, 0.25, 0.42],
  alpine_ridge: [0.35, 0.40, 0.48],
  cryo_tundra: [0.55, 0.72, 0.85],
  arid_dune: [0.58, 0.45, 0.24],
  wetland: [0.12, 0.36, 0.28],
  verdant_forest: [0.09, 0.42, 0.22],
  savanna_plains: [0.28, 0.44, 0.20],
};

const TRAIT_COLORS: Record<string, number> = {
  explorer: 0x38bdf8,
  sprinter: 0xf59e0b,
  learner: 0xa78bfa,
  cooperator: 0x10b981,
  communicator: 0x22d3ee,
  risk_taker: 0xf43f5e,
  efficient: 0x84cc16,
  barista: 0x10b981,
  banker: 0xf59e0b,
  researcher: 0x38bdf8,
  scout: 0x22d3ee,
  builder: 0xf97316,
  guardian: 0xf43f5e,
  citizen: 0xa78bfa,
};

const BUILDING_BEACON_COLORS: Record<string, number> = {
  bank: 0xf59e0b,
  cafe: 0x10b981,
  academy: 0x38bdf8,
  apartments: 0xa78bfa,
  market: 0xf43f5e,
  park: 0x84cc16,
};

const VEHICLE_COLORS: Record<string, number> = {
  patrol: 0x38bdf8,
  shuttle: 0xf59e0b,
  delivery: 0x10b981,
};

const MAX_INSTANCES = 5000;
const MAX_RESOURCE_NODES = 512;

function sampleTerrainHeight(terrain: TerrainSnapshot | null, x: number, y: number): number {
  if (!terrain || !terrain.elevation.length) return 4.5;
  const res = terrain.grid_res;
  const gx = Math.max(0, Math.min(res - 1, Math.floor((x / terrain.width) * res)));
  const gy = Math.max(0, Math.min(res - 1, Math.floor((y / terrain.height) * res)));
  return (terrain.elevation[gy]?.[gx] ?? 0.35) * 12.0;
}

export const World3D: React.FC<World3DProps> = ({
  terrain,
  world,
  organisms,
  selectedOrganismId,
  followSelected,
  avatarMode = false,
  onSelectOrganism,
  onPlayerAction,
}) => {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const organismsRef = useRef<CompactOrganism[]>([]);
  const terrainRef = useRef<TerrainSnapshot | null>(null);
  const playerAvatarRef = useRef<PlayerAvatar | null>(null);
  const avatarModeRef = useRef<boolean>(false);
  const highToOrgIdxRef = useRef<Int32Array>(new Int32Array(MAX_INSTANCES));
  const lodToOrgIdxRef = useRef<Int32Array>(new Int32Array(MAX_INSTANCES));
  const selectedIdRef = useRef<string | null>(null);
  const followRef = useRef<boolean>(false);
  const onSelectRef = useRef(onSelectOrganism);
  onSelectRef.current = onSelectOrganism;
  const onPlayerActionRef = useRef(onPlayerAction);
  onPlayerActionRef.current = onPlayerAction;

  organismsRef.current = organisms;
  terrainRef.current = terrain;
  playerAvatarRef.current = world?.player_avatar ?? null;
  avatarModeRef.current = avatarMode;
  selectedIdRef.current = selectedOrganismId;
  followRef.current = followSelected;

  const streetLightBulbsRef = useRef<MeshStandardMaterial[]>([]);
  const buildingWindowMatsRef = useRef<MeshStandardMaterial[]>([]);

  const sceneRefs = useRef<{
    scene: Scene;
    camera: PerspectiveCamera;
    controls: OrbitControls;
    orgMeshHigh: InstancedMesh;
    orgHeadMeshHigh: InstancedMesh;
    orgMeshLod: InstancedMesh;
    bioMesh: InstancedMesh;
    crysMesh: InstancedMesh;
    selectionRing: Mesh;
    sunLight: DirectionalLight;
    ambientLight: HemisphereLight;
    hazardGroup: Group;
    cityGroup: Group;
    vehicleGroup: Group;
    playerAvatarGroup: Group;
    rainPoints: Points;
    terrainGroup: Group;
  } | null>(null);

  // Initialize Three.js scene once
  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const scene = new Scene();
    scene.background = new Color(0x060b14);
    scene.fog = new FogExp2(0x060b14, 0.0052);

    const camera = new PerspectiveCamera(52, container.clientWidth / Math.max(1, container.clientHeight), 0.5, 450);
    camera.position.set(60, 56, 128);

    const renderer = new WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
    controls.maxPolarAngle = Math.PI * 0.48;
    controls.minDistance = 8;
    controls.maxDistance = 240;
    controls.target.set(60, 4, 60);
    controls.update();

    const ambientLight = new HemisphereLight(0x7dd3fc, 0x0f172a, 0.85);
    scene.add(ambientLight);

    const sunLight = new DirectionalLight(0xfef3c7, 1.45);
    sunLight.position.set(80, 90, 40);
    scene.add(sunLight);

    const terrainGroup = new Group();
    scene.add(terrainGroup);

    const cityGroup = new Group();
    scene.add(cityGroup);

    const vehicleGroup = new Group();
    scene.add(vehicleGroup);

    const hazardGroup = new Group();
    scene.add(hazardGroup);

    // Stylized humanoid PlayerAvatar 3D marker
    const playerAvatarGroup = new Group();
    const avatarTorso = new Mesh(
      new CylinderGeometry(0.32, 0.42, 1.05, 12),
      new MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x0891b2, emissiveIntensity: 0.7, roughness: 0.25, metalness: 0.4 })
    );
    avatarTorso.position.y = 0.55;
    playerAvatarGroup.add(avatarTorso);

    const avatarHead = new Mesh(
      new SphereGeometry(0.32, 14, 14),
      new MeshStandardMaterial({ color: 0xfef08a, emissive: 0xf59e0b, emissiveIntensity: 0.65, roughness: 0.2 })
    );
    avatarHead.position.y = 1.32;
    playerAvatarGroup.add(avatarHead);

    const avatarVisor = new Mesh(
      new BoxGeometry(0.34, 0.14, 0.2),
      new MeshBasicMaterial({ color: 0x38bdf8 })
    );
    avatarVisor.position.set(0, 1.34, 0.24);
    playerAvatarGroup.add(avatarVisor);

    const avatarRingGeo = new RingGeometry(0.75, 1.05, 28);
    avatarRingGeo.rotateX(-Math.PI / 2);
    const avatarRing = new Mesh(
      avatarRingGeo,
      new MeshBasicMaterial({ color: 0x22d3ee, side: DoubleSide, transparent: true, opacity: 0.85 })
    );
    avatarRing.position.y = 0.08;
    playerAvatarGroup.add(avatarRing);
    playerAvatarGroup.visible = false;
    scene.add(playerAvatarGroup);

    // High-detail stylized humanoid NPC mesh (body + head) + LOD mesh (octahedron)
    const highGeo = new CylinderGeometry(0.24, 0.34, 0.92, 8);
    const orgMat = new MeshStandardMaterial({ roughness: 0.35, metalness: 0.25 });
    const orgMeshHigh = new InstancedMesh(highGeo, orgMat, MAX_INSTANCES);
    orgMeshHigh.instanceMatrix.setUsage(DynamicDrawUsage);
    orgMeshHigh.frustumCulled = false;
    scene.add(orgMeshHigh);

    const headGeo = new SphereGeometry(0.26, 8, 8);
    const headMat = new MeshStandardMaterial({ roughness: 0.25, metalness: 0.15, emissive: 0x111827 });
    const orgHeadMeshHigh = new InstancedMesh(headGeo, headMat, MAX_INSTANCES);
    orgHeadMeshHigh.instanceMatrix.setUsage(DynamicDrawUsage);
    orgHeadMeshHigh.frustumCulled = false;
    scene.add(orgHeadMeshHigh);

    const lodGeo = new OctahedronGeometry(0.45, 0);
    const lodMat = new MeshBasicMaterial();
    const orgMeshLod = new InstancedMesh(lodGeo, lodMat, MAX_INSTANCES);
    orgMeshLod.instanceMatrix.setUsage(DynamicDrawUsage);
    orgMeshLod.frustumCulled = false;
    scene.add(orgMeshLod);

    // Resource nodes
    const bioGeo = new DodecahedronGeometry(0.42, 0);
    const bioMat = new MeshStandardMaterial({ color: 0x10b981, emissive: 0x064e3b, roughness: 0.4 });
    const bioMesh = new InstancedMesh(bioGeo, bioMat, MAX_RESOURCE_NODES);
    bioMesh.count = 0;
    scene.add(bioMesh);

    const crysGeo = new OctahedronGeometry(0.44, 0);
    const crysMat = new MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, roughness: 0.2, metalness: 0.6 });
    const crysMesh = new InstancedMesh(crysGeo, crysMat, MAX_RESOURCE_NODES);
    crysMesh.count = 0;
    scene.add(crysMesh);

    // Selection halo
    const ringGeo = new RingGeometry(0.9, 1.25, 24);
    ringGeo.rotateX(-Math.PI / 2);
    const ringMat = new MeshBasicMaterial({ color: 0x38bdf8, side: DoubleSide });
    const selectionRing = new Mesh(ringGeo, ringMat);
    selectionRing.visible = false;
    scene.add(selectionRing);

    // Weather particles
    const pCount = 700;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      pPos[i * 3] = Math.random() * 120;
      pPos[i * 3 + 1] = Math.random() * 40;
      pPos[i * 3 + 2] = Math.random() * 120;
    }
    const pGeo = new BufferGeometry();
    pGeo.setAttribute('position', new BufferAttribute(pPos, 3));
    const pMat = new PointsMaterial({ color: 0x93c5fd, size: 0.35, transparent: true, opacity: 0.65 });
    const rainPoints = new Points(pGeo, pMat);
    rainPoints.visible = false;
    scene.add(rainPoints);

    sceneRefs.current = {
      scene,
      camera,
      controls,
      orgMeshHigh,
      orgHeadMeshHigh,
      orgMeshLod,
      bioMesh,
      crysMesh,
      selectionRing,
      sunLight,
      ambientLight,
      hazardGroup,
      cityGroup,
      vehicleGroup,
      playerAvatarGroup,
      rainPoints,
      terrainGroup,
    };

    // Raycast selection
    const raycaster = new Raycaster();
    const pointer = new Vector2();
    let downPos = { x: 0, y: 0 };

    const onPointerDown = (e: PointerEvent) => {
      downPos = { x: e.clientX, y: e.clientY };
    };
    const onPointerUp = (e: PointerEvent) => {
      const moved = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
      if (moved > 5) return;
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);

      if (orgMeshHigh.count > 0) {
        orgMeshHigh.computeBoundingSphere();
        const hitsHigh = raycaster.intersectObject(orgMeshHigh, false);
        if (hitsHigh.length > 0 && hitsHigh[0].instanceId !== undefined) {
          const orgIdx = highToOrgIdxRef.current[hitsHigh[0].instanceId];
          const org = organismsRef.current[orgIdx];
          if (org) {
            onSelectRef.current(org[0]);
            return;
          }
        }
        orgHeadMeshHigh.computeBoundingSphere();
        const hitsHead = raycaster.intersectObject(orgHeadMeshHigh, false);
        if (hitsHead.length > 0 && hitsHead[0].instanceId !== undefined) {
          const orgIdx = highToOrgIdxRef.current[hitsHead[0].instanceId];
          const org = organismsRef.current[orgIdx];
          if (org) {
            onSelectRef.current(org[0]);
            return;
          }
        }
      }
      if (orgMeshLod.count > 0) {
        orgMeshLod.computeBoundingSphere();
        const hitsLod = raycaster.intersectObject(orgMeshLod, false);
        if (hitsLod.length > 0 && hitsLod[0].instanceId !== undefined) {
          const orgIdx = lodToOrgIdxRef.current[hitsLod[0].instanceId];
          const org = organismsRef.current[orgIdx];
          if (org) {
            onSelectRef.current(org[0]);
          }
        }
      }
    };
    renderer.domElement.addEventListener('pointerdown', onPointerDown);
    renderer.domElement.addEventListener('pointerup', onPointerUp);

    const onResize = () => {
      if (!container) return;
      camera.aspect = container.clientWidth / Math.max(1, container.clientHeight);
      camera.updateProjectionMatrix();
      renderer.setSize(container.clientWidth, container.clientHeight);
    };
    window.addEventListener('resize', onResize);

    const dummy = new Object3D();
    const color = new Color();
    let animId = 0;

    // Expose read-only canvas projection helper for automated WebGL raycast testing
    (window as unknown as Record<string, unknown>).__evolifeWorld3D = {
      getRenderedCount: () => orgMeshHigh.count + orgMeshLod.count,
      getAnyVisibleOrganismScreenPoint: () => {
        const rect = renderer.domElement.getBoundingClientRect();
        camera.updateMatrixWorld();
        for (const o of organismsRef.current.slice(0, 300)) {
          const p = new Vector3(o[1], o[3] + 0.55, o[2]).project(camera);
          if (p.z > -1 && p.z < 1 && Math.abs(p.x) < 0.75 && Math.abs(p.y) < 0.55) {
            const clientX = rect.left + ((p.x + 1) / 2) * rect.width;
            const clientY = rect.top + ((-p.y + 1) / 2) * rect.height;
            const hitEl = document.elementFromPoint(clientX, clientY);
            if (hitEl === renderer.domElement) {
              return { id: o[0], clientX, clientY };
            }
          }
        }
        return null;
      },
    };

    const animate = () => {
      animId = requestAnimationFrame(animate);
      const list = organismsRef.current;
      const camPos = camera.position;
      const useLodThreshold2 = 95 * 95;

      let highIdx = 0;
      let lodIdx = 0;
      let selectedPos: Vector3 | null = null;

      const maxRender = Math.min(list.length, MAX_INSTANCES);
      for (let i = 0; i < maxRender; i++) {
        const o = list[i];
        const ox = o[1];
        const oy = o[3] + 0.55; // elevation -> Y up
        const oz = o[2];
        const heading = o[4];
        const energy = o[6];
        const trait = o[9];

        if (o[0] === selectedIdRef.current) {
          selectedPos = new Vector3(ox, oy + 0.1, oz);
        }

        const dx = ox - camPos.x;
        const dy = oy - camPos.y;
        const dz = oz - camPos.z;
        const dist2 = dx * dx + dy * dy + dz * dz;

        const scale = 0.72 + energy * 0.52;
        dummy.position.set(ox, oy, oz);
        dummy.rotation.set(0, -heading + Math.PI / 2, 0);
        dummy.scale.set(scale, scale, scale);
        dummy.updateMatrix();

        color.setHex(TRAIT_COLORS[trait] ?? 0x38bdf8);

        if (dist2 < useLodThreshold2 && highIdx < MAX_INSTANCES) {
          orgMeshHigh.setMatrixAt(highIdx, dummy.matrix);
          orgMeshHigh.setColorAt(highIdx, color);

          dummy.position.set(ox, oy + 0.68 * scale, oz);
          dummy.scale.set(scale, scale, scale);
          dummy.updateMatrix();
          orgHeadMeshHigh.setMatrixAt(highIdx, dummy.matrix);
          orgHeadMeshHigh.setColorAt(highIdx, color);

          highToOrgIdxRef.current[highIdx] = i;
          highIdx++;
        } else if (lodIdx < MAX_INSTANCES) {
          orgMeshLod.setMatrixAt(lodIdx, dummy.matrix);
          orgMeshLod.setColorAt(lodIdx, color);
          lodToOrgIdxRef.current[lodIdx] = i;
          lodIdx++;
        }
      }

      orgMeshHigh.count = highIdx;
      orgMeshHigh.instanceMatrix.needsUpdate = true;
      if (orgMeshHigh.instanceColor) orgMeshHigh.instanceColor.needsUpdate = true;

      orgHeadMeshHigh.count = highIdx;
      orgHeadMeshHigh.instanceMatrix.needsUpdate = true;
      if (orgHeadMeshHigh.instanceColor) orgHeadMeshHigh.instanceColor.needsUpdate = true;

      orgMeshLod.count = lodIdx;
      orgMeshLod.instanceMatrix.needsUpdate = true;
      if (orgMeshLod.instanceColor) orgMeshLod.instanceColor.needsUpdate = true;

      // PlayerAvatar 3D marker & smooth 3rd-person camera follow
      const avatar = playerAvatarRef.current;
      if (avatar) {
        playerAvatarGroup.visible = true;
        const ay = (avatar.z > 0 ? avatar.z : sampleTerrainHeight(terrainRef.current, avatar.x, avatar.y)) + 0.05;
        const targetPos = new Vector3(avatar.x, ay, avatar.y);
        playerAvatarGroup.position.lerp(targetPos, 0.25);
        playerAvatarGroup.rotation.y = -avatar.heading + Math.PI / 2;

        if (avatarModeRef.current) {
          const lookTarget = new Vector3(playerAvatarGroup.position.x, playerAvatarGroup.position.y + 1.2, playerAvatarGroup.position.z);
          controls.target.lerp(lookTarget, 0.14);
          const camOffset = new Vector3(
            -Math.cos(avatar.heading) * 14,
            9.5,
            -Math.sin(avatar.heading) * 14
          );
          const desiredCam = lookTarget.clone().add(camOffset);
          camera.position.lerp(desiredCam, 0.07);
        }
      } else {
        playerAvatarGroup.visible = false;
      }

      if (selectedPos) {
        selectionRing.visible = true;
        selectionRing.position.set(selectedPos.x, selectedPos.y + 0.2, selectedPos.z);
        selectionRing.rotation.z += 0.03;
        if (followRef.current && !avatarModeRef.current) {
          controls.target.lerp(selectedPos, 0.12);
        }
      } else {
        selectionRing.visible = false;
      }

      if (rainPoints.visible) {
        const arr = rainPoints.geometry.attributes.position.array as Float32Array;
        for (let i = 0; i < pCount; i++) {
          arr[i * 3 + 1] -= 0.45;
          if (arr[i * 3 + 1] < 0) arr[i * 3 + 1] = 38;
        }
        rainPoints.geometry.attributes.position.needsUpdate = true;
      }

      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', onResize);
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      renderer.domElement.removeEventListener('pointerup', onPointerUp);
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  // Build static terrain, energy vents, obstacles, habitats when terrain arrives
  useEffect(() => {
    const refs = sceneRefs.current;
    if (!refs || !terrain) return;
    const { terrainGroup, controls } = refs;
    while (terrainGroup.children.length > 0) {
      terrainGroup.remove(terrainGroup.children[0]);
    }

    const res = terrain.grid_res;
    const geo = new PlaneGeometry(terrain.width, terrain.height, res - 1, res - 1);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position;
    const colors = new Float32Array(pos.count * 3);

    for (let gy = 0; gy < res; gy++) {
      for (let gx = 0; gx < res; gx++) {
        const idx = gy * res + gx;
        const elev = terrain.elevation[gy]?.[gx] ?? 0.4;
        pos.setY(idx, elev * 12.0);
        // Shift X/Z so terrain spans [0..width, 0..height]
        pos.setX(idx, pos.getX(idx) + terrain.width / 2);
        pos.setZ(idx, pos.getZ(idx) + terrain.height / 2);
        const biome = terrain.biomes[gy]?.[gx] ?? 'savanna_plains';
        const c = BIOME_COLORS[biome] ?? [0.2, 0.3, 0.2];
        colors[idx * 3] = c[0];
        colors[idx * 3 + 1] = c[1];
        colors[idx * 3 + 2] = c[2];
      }
    }
    geo.setAttribute('color', new BufferAttribute(colors, 3));
    geo.computeVertexNormals();

    const mat = new MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.88,
      metalness: 0.08,
      flatShading: true,
    });
    const mesh = new Mesh(geo, mat);
    terrainGroup.add(mesh);

    // Subtle scientific grid overlay
    const grid = new GridHelper(terrain.width, 24, 0x1e3a5f, 0x0f2036);
    grid.position.set(terrain.width / 2, 0.08, terrain.height / 2);
    terrainGroup.add(grid);

    // Energy sources
    for (const s of terrain.energy_sources) {
      const isGeo = s.kind === 'geothermal_vent';
      const g = new TorusGeometry(1.1, 0.25, 8, 20);
      g.rotateX(Math.PI / 2);
      const m = new MeshBasicMaterial({ color: isGeo ? 0xf59e0b : 0x38bdf8 });
      const ring = new Mesh(g, m);
      ring.position.set(s.x, s.z + 0.3, s.y);
      terrainGroup.add(ring);
    }

    // Obstacles
    for (const o of terrain.obstacles) {
      const g =
        o.kind === 'monolith'
          ? new BoxGeometry(o.radius * 1.1, o.height, o.radius * 1.1)
          : new DodecahedronGeometry(o.radius * 0.9, 0);
      const m = new MeshStandardMaterial({ color: 0x334155, roughness: 0.75, flatShading: true });
      const obsMesh = new Mesh(g, m);
      obsMesh.position.set(o.x, o.z + o.height * 0.35, o.y);
      terrainGroup.add(obsMesh);
    }

    // Habitats
    for (const h of terrain.habitats) {
      const g = new RingGeometry(h.radius * 0.85, h.radius * 0.9, 32);
      g.rotateX(-Math.PI / 2);
      const m = new MeshBasicMaterial({ color: 0x10b981, transparent: true, opacity: 0.28, side: DoubleSide });
      const ring = new Mesh(g, m);
      ring.position.set(h.x, sampleTerrainHeight(terrain, h.x, h.y) + 0.35, h.y);
      terrainGroup.add(ring);
    }

    // Free City: roads, crosswalks, illuminated 3D buildings, streetlights
    const { cityGroup } = refs;
    while (cityGroup.children.length > 0) {
      cityGroup.remove(cityGroup.children[0]);
    }
    streetLightBulbsRef.current = [];
    buildingWindowMatsRef.current = [];

    if (terrain.city) {
      const roadMat = new MeshStandardMaterial({ color: 0x1e293b, roughness: 0.88, metalness: 0.08 });
      const laneMat = new MeshBasicMaterial({ color: 0xfbbf24 });
      const crosswalkMat = new MeshBasicMaterial({ color: 0xe2e8f0 });
      const poleMat = new MeshStandardMaterial({ color: 0x475569, metalness: 0.6, roughness: 0.4 });
      let streetLightCount = 0;

      for (const r of terrain.city.roads || []) {
        const dx = r.x2 - r.x1;
        const dy = r.y2 - r.y1;
        const len = Math.hypot(dx, dy);
        if (len < 0.5) continue;
        const mx = (r.x1 + r.x2) / 2;
        const my = (r.y1 + r.y2) / 2;
        const angle = Math.atan2(dy, dx);
        const roadY = sampleTerrainHeight(terrain, mx, my) + 0.14;
        const width = Math.max(1.8, r.width || 3.6);

        const roadMesh = new Mesh(new BoxGeometry(len, 0.14, width), roadMat);
        roadMesh.position.set(mx, roadY, my);
        roadMesh.rotation.y = -angle;
        cityGroup.add(roadMesh);

        // Dashed center lane markings
        const dashStep = 5.5;
        const dashCount = Math.floor(len / dashStep);
        for (let d = 1; d < dashCount; d++) {
          const t = d / dashCount - 0.5;
          const dash = new Mesh(new BoxGeometry(1.8, 0.03, 0.16), laneMat);
          dash.position.set(mx + Math.cos(angle) * (t * len), roadY + 0.09, my + Math.sin(angle) * (t * len));
          dash.rotation.y = -angle;
          cityGroup.add(dash);
        }

        // Crosswalks near road ends
        for (const endOffset of [-len / 2 + 2.2, len / 2 - 2.2]) {
          for (let s = -1; s <= 1; s++) {
            const perpAngle = angle + Math.PI / 2;
            const stripeOffset = s * (width * 0.24);
            const cw = new Mesh(new BoxGeometry(1.2, 0.03, 0.32), crosswalkMat);
            cw.position.set(
              mx + Math.cos(angle) * endOffset + Math.cos(perpAngle) * stripeOffset,
              roadY + 0.09,
              my + Math.sin(angle) * endOffset + Math.sin(perpAngle) * stripeOffset
            );
            cw.rotation.y = -angle;
            cityGroup.add(cw);
          }
        }

        // Streetlights along road
        const lightStep = 24;
        const numLights = Math.floor(len / lightStep);
        for (let l = 1; l <= numLights && streetLightCount < 64; l++) {
          const t = l / (numLights + 1) - 0.5;
          const side = l % 2 === 0 ? 1 : -1;
          const perpAngle = angle + Math.PI / 2;
          const lx = mx + Math.cos(angle) * (t * len) + Math.cos(perpAngle) * (side * (width * 0.58));
          const lz = my + Math.sin(angle) * (t * len) + Math.sin(perpAngle) * (side * (width * 0.58));
          const ly = sampleTerrainHeight(terrain, lx, lz);

          const pole = new Mesh(new CylinderGeometry(0.08, 0.11, 2.8, 6), poleMat);
          pole.position.set(lx, ly + 1.4, lz);
          cityGroup.add(pole);

          const bulbMat = new MeshStandardMaterial({
            color: 0xfef08a,
            emissive: 0xf59e0b,
            emissiveIntensity: 0.15,
            roughness: 0.2,
          });
          streetLightBulbsRef.current.push(bulbMat);
          const bulb = new Mesh(new SphereGeometry(0.22, 8, 8), bulbMat);
          bulb.position.set(lx, ly + 2.85, lz);
          cityGroup.add(bulb);
          streetLightCount++;
        }
      }

      // Illuminated 3D Buildings
      for (const b of terrain.city.buildings || []) {
        const baseColor = new Color(b.color_hex || '#334155');
        const beaconHex = BUILDING_BEACON_COLORS[b.kind] ?? 0x38bdf8;
        const baseY = b.z > 0 ? b.z : sampleTerrainHeight(terrain, b.x, b.y);
        const bw = Math.max(2.5, b.width);
        const bd = Math.max(2.5, b.depth);
        const bh = Math.max(3.0, b.height);

        const bodyMat = new MeshStandardMaterial({
          color: baseColor,
          roughness: 0.55,
          metalness: 0.25,
        });
        const body = new Mesh(new BoxGeometry(bw, bh, bd), bodyMat);
        body.position.set(b.x, baseY + bh / 2, b.y);
        cityGroup.add(body);

        // Illuminated window bands
        const winMat = new MeshStandardMaterial({
          color: beaconHex,
          emissive: beaconHex,
          emissiveIntensity: 0.45,
          roughness: 0.2,
        });
        buildingWindowMatsRef.current.push(winMat);
        const floors = Math.max(2, Math.min(6, Math.floor(bh / 2.2)));
        for (let f = 1; f < floors; f++) {
          const band = new Mesh(new BoxGeometry(bw + 0.08, 0.32, bd + 0.08), winMat);
          band.position.set(b.x, baseY + (f / floors) * bh, b.y);
          cityGroup.add(band);
        }

        // Rooftop beacon
        const beacon = new Mesh(
          new SphereGeometry(0.35, 10, 10),
          new MeshBasicMaterial({ color: beaconHex })
        );
        beacon.position.set(b.x, baseY + bh + 0.45, b.y);
        cityGroup.add(beacon);
      }
    }

    controls.target.set(terrain.width / 2, 4, terrain.height / 2);
    controls.update();
  }, [terrain]);

  // Update dynamic lighting, weather, hazards, vehicles & resource nodes
  useEffect(() => {
    const refs = sceneRefs.current;
    if (!refs || !world) return;

    const { scene, sunLight, ambientLight, bioMesh, crysMesh, hazardGroup, vehicleGroup, rainPoints } = refs;
    const sun = world.sunlight;
    const angle = world.time_of_day * Math.PI * 2;
    sunLight.position.set(60 + Math.cos(angle) * 90, 20 + sun * 95, 60 + Math.sin(angle) * 60);
    sunLight.intensity = 0.35 + sun * 1.5;
    ambientLight.intensity = 0.4 + sun * 0.7;

    const skyColor = new Color().lerpColors(new Color(0x030712), new Color(0x0c1b33), sun);
    scene.background = skyColor;
    if (scene.fog instanceof FogExp2) {
      scene.fog.color.copy(skyColor);
    }

    // Night-time illumination for streetlights and building windows
    const nightBoost = world.is_night ? 1.8 : 0.25;
    for (const bulb of streetLightBulbsRef.current) {
      bulb.emissiveIntensity = nightBoost;
    }
    const winBoost = world.is_night ? 1.25 : 0.4;
    for (const wMat of buildingWindowMatsRef.current) {
      wMat.emissiveIntensity = winBoost;
    }

    rainPoints.visible = world.weather === 'rain' || world.weather === 'storm' || world.weather === 'cold_snap';

    const dummy = new Object3D();
    const bNodes = world.biomass_nodes || [];
    const bCount = Math.min(bNodes.length, MAX_RESOURCE_NODES);
    for (let i = 0; i < bCount; i++) {
      const [x, y, z, val] = bNodes[i];
      const sc = Math.min(1.6, 0.4 + val * 0.45);
      dummy.position.set(x, z + 0.35, y);
      dummy.scale.set(sc, sc, sc);
      dummy.updateMatrix();
      bioMesh.setMatrixAt(i, dummy.matrix);
    }
    bioMesh.count = bCount;
    bioMesh.instanceMatrix.needsUpdate = true;

    const cNodes = world.crystal_nodes || [];
    const cCount = Math.min(cNodes.length, MAX_RESOURCE_NODES);
    for (let i = 0; i < cCount; i++) {
      const [x, y, z, val] = cNodes[i];
      const sc = Math.min(1.5, 0.4 + val * 0.55);
      dummy.position.set(x, z + 0.5, y);
      dummy.scale.set(sc, sc * 1.4, sc);
      dummy.updateMatrix();
      crysMesh.setMatrixAt(i, dummy.matrix);
    }
    crysMesh.count = cCount;
    crysMesh.instanceMatrix.needsUpdate = true;

    // Hazards
    while (hazardGroup.children.length > 0) {
      hazardGroup.remove(hazardGroup.children[0]);
    }
    for (const hz of world.hazards || []) {
      const g = new RingGeometry(hz.radius * 0.75, hz.radius, 28);
      g.rotateX(-Math.PI / 2);
      const m = new MeshBasicMaterial({ color: 0xf43f5e, transparent: true, opacity: 0.45, side: DoubleSide });
      const ring = new Mesh(g, m);
      ring.position.set(hz.x, sampleTerrainHeight(terrainRef.current, hz.x, hz.y) + 0.45, hz.y);
      hazardGroup.add(ring);
    }

    // Moving Vehicles
    while (vehicleGroup.children.length > 0) {
      vehicleGroup.remove(vehicleGroup.children[0]);
    }
    for (const v of world.vehicles || []) {
      const vGroup = new Group();
      const vColor = v.color_hex ? new Color(v.color_hex) : new Color(VEHICLE_COLORS[v.kind] ?? 0x38bdf8);
      const chassis = new Mesh(
        new BoxGeometry(1.7, 0.52, 0.95),
        new MeshStandardMaterial({ color: vColor, roughness: 0.3, metalness: 0.45 })
      );
      chassis.position.y = 0.32;
      vGroup.add(chassis);

      const cabin = new Mesh(
        new BoxGeometry(0.9, 0.38, 0.8),
        new MeshStandardMaterial({ color: 0x0f172a, roughness: 0.2, metalness: 0.6 })
      );
      cabin.position.set(-0.1, 0.72, 0);
      vGroup.add(cabin);

      const headlight = new Mesh(new BoxGeometry(0.12, 0.16, 0.75), new MeshBasicMaterial({ color: 0xfef9c3 }));
      headlight.position.set(0.84, 0.32, 0);
      vGroup.add(headlight);

      const vy = (v.z > 0 ? v.z : sampleTerrainHeight(terrainRef.current, v.x, v.y)) + 0.2;
      vGroup.position.set(v.x, vy, v.y);
      vGroup.rotation.y = -v.heading;
      vehicleGroup.add(vGroup);
    }
  }, [world]);

  // Avatar Mode keyboard controls: WASD / Arrow keys move, E interacts with nearest NPC
  useEffect(() => {
    if (!avatarMode) return;
    const pressed = new Set<string>();

    const isInputFocused = () => {
      const tag = document.activeElement?.tagName;
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (isInputFocused()) return;
      const key = e.key.toLowerCase();
      if (key === 'e' && !e.repeat) {
        e.preventDefault();
        apiPost<{ npc_id?: string; organism_id?: string; message?: string; npc_name?: string }>('/api/player/interact', {})
          .then((res) => {
            const targetId = res.organism_id || res.npc_id;
            if (targetId) {
              onSelectRef.current(targetId);
            }
            if (res.message) {
              onPlayerActionRef.current?.(res.message);
            } else if (res.npc_name || targetId) {
              onPlayerActionRef.current?.(`Interacted with ${res.npc_name || targetId}`);
            }
          })
          .catch(() => {});
        return;
      }
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(key)) {
        e.preventDefault();
        pressed.add(key);
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      pressed.delete(e.key.toLowerCase());
    };

    const timer = window.setInterval(() => {
      if (pressed.size === 0 || isInputFocused()) return;
      let dx = 0;
      let dy = 0;
      if (pressed.has('w') || pressed.has('arrowup')) dy -= 1;
      if (pressed.has('s') || pressed.has('arrowdown')) dy += 1;
      if (pressed.has('a') || pressed.has('arrowleft')) dx -= 1;
      if (pressed.has('d') || pressed.has('arrowright')) dx += 1;
      if (dx === 0 && dy === 0) return;
      const norm = Math.hypot(dx, dy);
      apiPost('/api/player/move', { dx: (dx / norm) * 1.5, dy: (dy / norm) * 1.5 }).catch(() => {});
    }, 100);

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, [avatarMode]);

  return <div ref={mountRef} style={{ width: '100%', height: '100%' }} />;
};
