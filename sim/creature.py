"""Creatures: instinct, net, voice tiers."""
import random
import math
import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from .config import ACTIONS, NET_INPUTS, REPRO_COOLDOWN
from .world import World
from .neural import NeuralNet, breed

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))

@dataclass
class Needs:
    hunger: float = 0.3
    energy: float = 0.8
    health: float = 1.0
    age: int = 0
    fear: float = 0.0
    comfort: float = 0.5
    loneliness: float = 0.3
    curiosity: float = 0.5

class Creature:
    def __init__(self, species="human", tier="instinct", x=0, y=0, sex=None, parents=None, rng=None, creature_id=None):
        self.id = creature_id or str(uuid.uuid4())[:8]
        self.species = species
        self.tier = tier  # instinct, net, voice
        self.x = x
        self.y = y
        self.sex = sex or random.choice(["M","F"])
        self.parents = parents or []
        self.rng = rng or random.Random()
        self.needs = Needs()
        self.alive = True
        self.net = None
        if tier in ("net","voice"):
            self.net = NeuralNet(rng=self.rng)
        self.memory = None  # set by memory system
        self.self_concept = {}  # voice tier
        self.signals: Dict[str,float] = {}  # signal->meaning weight
        self.discoveries: set = set()
        self.generation = 0
        self.last_action = None
        self.last_narrative = None
        self.birth_tick = 0
        self.last_birth_tick = -10**9
        self.death_tick = None
        self.death_cause = None
        # communication vocabulary
        self.vocabulary: Dict[str,str] = {}

    # --- inputs for net ---
    def sense(self, world: World, nearby: List["Creature"]) -> List[float]:
        t = world.tile(self.x, self.y)
        n_food = sum(1 for c in nearby if c.species != self.species and c.alive)  # prey-ish count
        inputs = [
            self.needs.hunger,
            self.needs.energy,
            self.needs.health,
            self.needs.fear,
            self.needs.comfort,
            self.needs.loneliness,
            self.needs.curiosity,
            t.resources.get("food",0)/5.0,
            t.resources.get("water",0)/5.0,
            1.0 if world.is_night else 0.0,
            t.temperature,
            min(1.0, len(nearby)/10.0),
        ]
        return inputs[:NET_INPUTS]

    def tick(self, world: World, creatures: List["Creature"], sim_tick: int):
        if not self.alive:
            return
        self.needs.age += 1  # age in ticks; convert later
        self._metabolism(world)
        if self.tier == "instinct":
            self._instinct_act(world, creatures)
        else:
            self._net_act(world, creatures, sim_tick)
        # death checks
        self._death_check(world, sim_tick)

    def _metabolism(self, world):
        self.needs.hunger = clamp(self.needs.hunger + 0.003)
        self.needs.energy = clamp(self.needs.energy - 0.0008)
        if self.needs.hunger > 0.95:
            self.needs.health = clamp(self.needs.health - 0.005)
        if self.needs.energy < 0.1:
            self.needs.health = clamp(self.needs.health - 0.005)
        # recovery: a fed, rested body heals slowly
        if self.needs.hunger < 0.5 and self.needs.energy > 0.5:
            self.needs.health = clamp(self.needs.health + 0.001)
        # loneliness drift
        # (updated in act/social)
        t = world.tile(self.x,self.y)
        if t.water > 0.3:
            self.needs.comfort = clamp(self.needs.comfort + 0.001)
        if world.is_night:
            self.needs.fear = clamp(self.needs.fear + 0.002)

    def _instinct_act(self, world, creatures):
        t = world.tile(self.x,self.y)
        nearby = [c for c in creatures if c.alive and c is not self and abs(c.x-self.x)<=3 and abs(c.y-self.y)<=3]
        # simple rules
        # eat if hungry and food
        if self.needs.hunger > 0.6 and t.resources.get("food",0) > 0.3:
            t.resources["food"] = max(0, t.resources["food"]-0.5)
            self.needs.hunger = clamp(self.needs.hunger - 0.3)
            self.needs.energy = clamp(self.needs.energy + 0.1)
            self.last_action = "eat"
            return
        # rest when spent, so grazing can keep up with metabolism
        if self.needs.energy < 0.35:
            self.needs.energy = clamp(self.needs.energy + 0.05)
            self.last_action = "rest"
            return
        # flee if low health / fear high
        if self.needs.fear > 0.7:
            self._move_away(world, nearby)
            self.last_action = "flee"
            return
        # hunt: if predator species
        # wander
        self._wander(world)
        self.last_action = "wander"

    def _net_act(self, world, creatures, sim_tick):
        r = 15 if self.species == "human" else 5
        nearby = [c for c in creatures if c.alive and c is not self and abs(c.x-self.x)<=r and abs(c.y-self.y)<=r]
        inputs = self.sense(world, nearby)
        base = self.net.forward(inputs)
        # need-based soft bias (internal states drive, net still primary)
        bias = [0.0]*len(ACTIONS)
        if self.needs.hunger > 0.6:
            bias[ACTIONS.index("eat")] += 0.6
        if self.needs.energy < 0.4:
            bias[ACTIONS.index("rest")] += 0.6
        if self.needs.fear > 0.6:
            bias[ACTIONS.index("flee")] += 0.5
        # self-concept feedback (voice tier)
        sc = getattr(self, "self_concept", None) or {}
        if sc:
            bias[ACTIONS.index("flee")] += sc.get("caution",0)*0.4
            bias[ACTIONS.index("rest")] += sc.get("caution",0)*0.2
            bias[ACTIONS.index("socialize")] += sc.get("sociability",0)*0.4
            bias[ACTIONS.index("socialize")] += sc.get("bonding_drive",0)*0.3
            bias[ACTIONS.index("explore")] += sc.get("curiosity",0)*0.3        # soft bonding drive for humans: bias movement toward nearest potential mate
        if self.species == "human":
            mates = [o for o in nearby if o.species=="human" and o.sex != self.sex and o.alive]
            if mates:
                m = min(mates, key=lambda o: (o.x-self.x)**2+(o.y-self.y)**2)
                dx = m.x - self.x
                dy = m.y - self.y
                if dx > 0: bias[ACTIONS.index("move_e")] += 0.8
                elif dx < 0: bias[ACTIONS.index("move_w")] += 0.8
                if dy > 0: bias[ACTIONS.index("move_s")] += 0.8
                elif dy < 0: bias[ACTIONS.index("move_n")] += 0.8
        newp = [base[i]+bias[i] for i in range(len(ACTIONS))]
        tot = sum(newp)
        newp = [p/tot for p in newp]
        r = self.rng.random()
        acc = 0.0
        for i,p in enumerate(newp):
            acc += p
            if r <= acc:
                action = ACTIONS[i]
                break
        else:
            action = ACTIONS[-1]
        self.last_action = action
        self._execute_action(action, world, creatures, nearby)
        # memory log (net/voice)
        if self.memory is not None:
            self.memory.log_event(sim_tick, self.x, self.y, action, self._emotional_state(), world.summary())

    def _execute_action(self, action, world, creatures, nearby):
        if action.startswith("move_"):
            dx,dy = {"move_n":(0,-1),"move_s":(0,1),"move_e":(1,0),"move_w":(-1,0)}[action]
            nx, ny = self.x+dx, self.y+dy
            if world.in_bounds(nx,ny):
                tile = world.tile(nx,ny)
                if tile.biome != "ocean" or self.species in ("fish",):
                    self.x, self.y = nx, ny
            self.needs.energy = clamp(self.needs.energy - 0.002)
        elif action == "eat":
            t = world.tile(self.x,self.y)
            if t.resources.get("food",0) > 0.2:
                t.resources["food"] = max(0, t.resources["food"]-0.4)
                self.needs.hunger = clamp(self.needs.hunger - 0.35)
                self.needs.energy = clamp(self.needs.energy + 0.12)
        elif action == "rest":
            self.needs.energy = clamp(self.needs.energy + 0.05)
            self.needs.hunger = clamp(self.needs.hunger + 0.002)
        elif action == "gather":
            t = world.tile(self.x,self.y)
            if t.resources.get("wood",0) > 0.1:
                t.resources["wood"] = max(0, t.resources["wood"]-0.2)
                self.discoveries.add("wood_gather")
        elif action == "socialize":
            if nearby:
                self.needs.loneliness = clamp(self.needs.loneliness - 0.15)
                self.needs.comfort = clamp(self.needs.comfort + 0.05)
        elif action == "flee":
            self._move_away(world, nearby)
            self.needs.fear = clamp(self.needs.fear + 0.05)
        elif action == "explore":
            self._wander(world)
            self.needs.curiosity = clamp(self.needs.curiosity + 0.01)

    def _wander(self, world):
        dx = self.rng.choice([-1,0,1])
        dy = self.rng.choice([-1,0,1])
        nx,ny = self.x+dx, self.y+dy
        if world.in_bounds(nx,ny) and world.tile(nx,ny).biome != "ocean":
            self.x,self.y = nx,ny

    def _move_away(self, world, nearby):
        # move away from nearest
        if nearby:
            c = min(nearby, key=lambda o: (o.x-self.x)**2+(o.y-self.y)**2)
            dx = -1 if c.x > self.x else (1 if c.x < self.x else 0)
            dy = -1 if c.y > self.y else (1 if c.y < self.y else 0)
        else:
            dx,dy = self.rng.choice([-1,0,1]), self.rng.choice([-1,0,1])
        nx,ny = self.x+dx, self.y+dy
        if world.in_bounds(nx,ny) and world.tile(nx,ny).biome != "ocean":
            self.x,self.y = nx,ny

    def _emotional_state(self):
        return {"hunger":self.needs.hunger,"energy":self.needs.energy,"health":self.needs.health,
                "fear":self.needs.fear,"comfort":self.needs.comfort,"loneliness":self.needs.loneliness,
                "curiosity":self.needs.curiosity}

    def _death_check(self, world, sim_tick):
        if self.needs.health <= 0:
            self.alive = False
            self.death_tick = sim_tick
            self.death_cause = "health"
            return
        # age death (species lifespan)
        lifespan = 5000 if self.species=="human" else 2000
        if self.needs.age > lifespan + self.rng.randint(-200,200):
            self.alive = False
            self.death_tick = sim_tick
            self.death_cause = "age"

    # reproduction readiness
    def can_reproduce(self, sim_tick=0):
        if not self.alive: return False
        if self.needs.health < 0.6 or self.needs.hunger > 0.5: return False
        if self.needs.age < 200: return False
        if sim_tick - self.last_birth_tick < REPRO_COOLDOWN: return False
        return True

    def mate_with(self, other, world, sim_tick, rng=None):
        rng = rng or self.rng
        # create offspring
        tier = self.tier
        # tier inheritance: default parent tier, but population scaling may demote
        child = Creature(species=self.species, tier=tier, x=self.x, y=self.y,
                         sex=random.choice(["M","F"]), parents=[self.id, other.id], rng=random.Random(),
                         creature_id=None)
        child.generation = max(self.generation, other.generation) + 1
        child.birth_tick = sim_tick
        child.needs.hunger = 0.1
        child.needs.energy = 0.9
        child.needs.health = 1.0
        # genetic: breed nets if both have
        if self.net and other.net:
            child.net = breed([self.net, other.net], rng=rng)
        # mutation rate
        if child.net:
            from .neural import mutate
            mutate(child.net, rate=0.05, rng=rng)
        return child