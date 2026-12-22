"""Main simulation orchestrator."""
import random
import json
import time
from pathlib import Path
from .config import *
from .world import World
from .creature import Creature
from .neural import NeuralNet
from .memory import MemoryDB
from .population import initial_population, step_reproduction, promote_demote, genetic_drift_log, assign_tier
from .communication import SignalChannel, SIGNALS
from .discovery import DiscoverySystem
from .llm_voice import VoiceLayer, llm_available
from .god import GodChannel
from .timecomp import TimeCompression
from .actions import RealWorldController
from .genesis_creatures import CreatureDesigner, TrainingArena, can_unlock

class Simulation:
    def __init__(self, ticks=500, seed=SEED):
        self.seed = seed
        random.seed(seed)
        self.world = World(seed=seed)
        self.creatures = initial_population(self.world)
        self.tick = 0
        self.max_ticks = ticks
        self.signal_channel = SignalChannel()
        self.discovery = DiscoverySystem()
        self.voice = VoiceLayer()
        self.god = GodChannel()
        self.timecomp = TimeCompression()
        self.actions = RealWorldController()
        self.training_arena = TrainingArena()
        self.genesis_unlocked = False
        self.logs = {"ticks": [], "births": [], "deaths": [], "discoveries": []}
        # attach memory
        for c in self.creatures:
            if c.tier in ("net","voice"):
                c.memory = MemoryDB(c.id)
            c.birth_tick = 0
        self._rng = random.Random(seed+1)

    def attach_memory(self, c):
        if c.tier in ("net","voice") and c.memory is None:
            c.memory = MemoryDB(c.id)

    def run(self, n_ticks=None, verbose=True):
        n = n_ticks or self.max_ticks
        for i in range(n):
            self._tick()
            if verbose and (i % 50 == 0 or i == n-1):
                print(f"tick {self.tick} pop={len([c for c in self.creatures if c.alive])} humans={len([c for c in self.creatures if c.alive and c.species=='human'])} disc={self.discovery.progress_score()}")
        self._finalize()
        return self.logs

    def _tick(self):
        self.tick += 1
        self.world.advance_tick()
        # apply miracles
        self.god.apply_miracles(self.creatures, self.world, self.tick)
        # creature ticks
        alive_before = [c for c in self.creatures if c.alive]
        notable = set()
        for c in list(alive_before):
            if not c.alive: continue
            c.tick(self.world, self.creatures, self.tick)
            # attach memory if promoted
            self.attach_memory(c)
            # log memory already in creature for net/voice
            # communication: emit signal occasionally
            if c.tier in ("net","voice") and self._rng.random() < 0.05:
                sig = self._rng.choice(SIGNALS)
                ctx = "food" if c.needs.hunger > 0.6 else ("danger" if c.needs.fear > 0.6 else "social")
                self.signal_channel.emit(c, sig, ctx, self.tick)
                # receivers nearby learn
                for o in alive_before:
                    if o is c or not o.alive: continue
                    if abs(o.x-c.x)<=3 and abs(o.y-c.y)<=3:
                        self.signal_channel.observe(o, sig, ctx, self.tick)
                # prayer: signal aimed at unexplained (rare)
                if self._rng.random() < 0.01:
                    self.god.log_prayer(c, sig, ctx, self.tick)
            # voice layer at key moments
            if c.tier == "voice" and c.memory is not None:
                # infer self concept periodically
                if self.tick % 100 == 0:
                    mems = c.memory.retrieve(limit=30)
                    self.voice.infer_self_concept(c, mems)
                    self.voice.reflect_mortality(c, self.tick)
                # narrate on notable triggers
                trigger = None
                if c.needs.health < 0.3:
                    trigger = "conflict"
                if self._rng.random() < 0.02:
                    trigger = trigger or "decision"
                if trigger:
                    mems = c.memory.retrieve(limit=8)
                    nar = self.voice.narrate(c, c.last_action, mems, self.world.summary(), trigger=trigger)
                    if nar and "myth" in (nar or "").lower():
                        self.god.add_myth(nar, c.id, self.tick)
                # internal conflict
                if self._rng.random() < 0.01:
                    mems = c.memory.retrieve(limit=10)
                    self.voice.internal_conflict(c, c.last_action, mems)
                if self.tick % 150 == 0:
                    others = [o for o in self.creatures if o.alive and o.species=="human" and o is not c]
                    if others:
                        o = self._rng.choice(others)
                        belief = self.voice.theory_of_mind(c, o)
                        if c.memory:
                            c.memory.set_concept(f"tom_{o.id}", belief, self.tick)
            # discovery: occasionally try combine if carrying items
            if c.tier in ("net","voice") and self._rng.random() < 0.03:
                items = self._rng.sample(["stone","wood","fiber","clay"], 2)
                disc = self.discovery.try_combine(c, items, self.tick, rng=self._rng)
                if disc:
                    notable.add(c.id)
                    self.god.record_discovery()
                    self.logs["discoveries"].append({"tick": self.tick, "creature": c.id, "discovery": disc})
                    # write to shared memory object occasionally
                    if self._rng.random() < 0.3:
                        self.discovery.place_writing(c.x, c.y, {disc}, self.tick)
            # read writing if on tile
            if self._rng.random() < 0.1:
                self.discovery.read_writing(c, c.x, c.y)
            # real-world action association: rare, when signal associates
            if c.tier == "voice" and self._rng.random() < 0.005:
                a = self._rng.choice(REAL_WORLD_ACTIONS)
                self.actions.execute(a, params={"state":"on"}, trigger_source=c.id)

        # deaths/births tracking
        for c in self.creatures:
            if not c.alive and c.death_tick == self.tick:
                self.god.record_death()
                self.logs["deaths"].append({"tick": self.tick, "creature": c.id, "cause": c.death_cause})
        # reproduction
        new_children = step_reproduction(self.creatures, self.world, self.tick, rng=self._rng)
        for ch in new_children:
            self.attach_memory(ch)
            # inherit discoveries
            # find parents
            ps = [p for p in self.creatures if p.id in (ch.parents or [])]
            if ps:
                self.discovery.inherit_discoveries(ps[0], ch)
                self.signal_channel.inherit_vocabulary(ps[0], ch, rng=self._rng)
            self.creatures.append(ch)
            self.god.record_birth()
            self.logs["births"].append({"tick": self.tick, "creature": ch.id, "parents": ch.parents, "tier": ch.tier, "generation": ch.generation})
            notable.add(ch.id if False else None)  # placeholder
        # promote/demote
        promote_demote(self.creatures, self.tick, notable)
        # genesis unlock
        if not self.genesis_unlocked and can_unlock(self.discovery):
            self.genesis_unlocked = True
            # humans can now design creatures; demo: adam designs one
            adam = next((c for c in self.creatures if c.id=="adam" and c.alive), None)
            if adam:
                newc = CreatureDesigner.design(adam, "net", "designed_beast", self.world, rng=self._rng)
                self.attach_memory(newc)
                self.creatures.append(newc)
                self.training_arena.train(newc, generations=3, rng=self._rng)
        # periodic voice self-concept for all voice humans
        if self.tick % 200 == 0:
            for c in self.creatures:
                if c.tier == "voice" and c.alive and c.memory:
                    mems = c.memory.retrieve(limit=30)
                    self.voice.infer_self_concept(c, mems)

        # log tick summary occasionally
        if self.tick % 10 == 0:
            self.logs["ticks"].append({
                "tick": self.tick,
                "pop": len([c for c in self.creatures if c.alive]),
                "humans": len([c for c in self.creatures if c.alive and c.species=="human"]),
                "discoveries": self.discovery.progress_score(),
                "season": self.world.season,
            })

    def _finalize(self):
        # save logs
        out = Path("logs") / "run_log.json"
        # trim
        data = {
            "ticks": self.logs["ticks"],
            "births": self.logs["births"][:200],
            "deaths": self.logs["deaths"][:200],
            "discoveries": self.logs["discoveries"],
            "final_population": len([c for c in self.creatures if c.alive]),
            "final_humans": len([c for c in self.creatures if c.alive and c.species=="human"]),
            "genetic_drift": genetic_drift_log(self.creatures),
            "tiers": {t: len([c for c in self.creatures if c.alive and c.tier==t]) for t in ("instinct","net","voice")},
            "species": {s: len([c for c in self.creatures if c.alive and c.species==s]) for s in sorted({c.species for c in self.creatures if c.alive})},
            "discovery_progress": self.discovery.progress_score(),
            "genesis_unlocked": self.genesis_unlocked,
            "llm_calls": self.voice.call_count,
            "real_world_actions": len(self.actions.log),
            "signal_log_size": len(self.signal_channel.log),
            "prayers": len(self.god.prayers),
            "myths": len(self.god.myths),
        }
        out.write_text(json.dumps(data, indent=2, default=str))
        self.signal_channel.stabilize_log(Path("logs") / "signals.json")
        self.god.save()
        # close memories
        for c in self.creatures:
            if c.memory:
                c.memory.close()
        print("FINAL:", json.dumps({k:data[k] for k in ("final_population","final_humans","tiers","discovery_progress","genesis_unlocked","llm_calls")}, indent=2))