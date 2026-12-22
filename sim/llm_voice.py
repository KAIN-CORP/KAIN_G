"""LLM voice layer: narration, self-concept, theory of mind. LLM narrates, never decides."""
import os
import json
import time
from .config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL

try:
    from openai import OpenAI
    _client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL) if OPENAI_API_KEY else None
except Exception:
    _client = None

def llm_available():
    return _client is not None

def _call(system, user, max_tokens=200):
    if _client is None:
        return None
    try:
        resp = _client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role":"system","content":system},{"role":"user","content":user}],
            max_tokens=max_tokens,
            temperature=0.7,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"[LLM error: {e}]"

class VoiceLayer:
    def __init__(self):
        self.call_count = 0
        self.last_call_tick = {}

    def should_voice(self, creature, sim_tick, trigger):
        # rate limit per creature: at most every 50 ticks, plus triggers
        last = self.last_call_tick.get(creature.id, -10**9)
        if sim_tick - last < 30 and trigger not in ("birth","death","discovery","conflict"):
            return False
        return True

    def narrate(self, creature, action, memories, world_summary, trigger="decision"):
        if not self.should_voice(creature, world_summary.get("tick",0), trigger):
            return None
        self.call_count += 1
        self.last_call_tick[creature.id] = world_summary.get("tick",0)
        mem_text = "\n".join(f"- tick {m['tick']}: {m['action']} at ({m['x']},{m['y']})" for m in memories[:8])
        sys = ("You are the inner voice of a human living in an early world. "
               "Speak in first person, present tense, 2-4 sentences. "
               "You do NOT decide actions; you only voice why the chosen action feels right. "
               "Stay grounded in the given memories and state. No meta commentary.")
        user = (f"State: hunger={creature.needs.hunger:.2f} energy={creature.needs.energy:.2f} "
                f"health={creature.needs.health:.2f} fear={creature.needs.fear:.2f} "
                f"comfort={creature.needs.comfort:.2f} loneliness={creature.needs.loneliness:.2f} "
                f"curiosity={creature.needs.curiosity:.2f}\n"
                f"Chosen action (already decided by my instincts): {action}\n"
                f"Recent memories:\n{mem_text}\n"
                f"World: {world_summary}\n"
                f"Trigger: {trigger}\n"
                f"Narrate why this feels right.")
        out = _call(sys, user, max_tokens=120)
        if out is None:
            out = f"(inner voice silent: no API key) I chose to {action}."
        creature.last_narrative = out
        return out

    def infer_self_concept(self, creature, memories):
        # traits inferred from memory patterns
        actions = [m["action"] for m in memories]
        from collections import Counter
        c = Counter(actions)
        total = max(1, len(actions))
        # heuristic traits
        traits = {
            "caution": min(1.0, c.get("flee",0)/total + c.get("rest",0)/total*0.5),
            "sociability": min(1.0, c.get("socialize",0)/total*2 + 0.2),
            "curiosity": min(1.0, c.get("explore",0)/total*2 + creature.needs.curiosity*0.5),
            "industriousness": min(1.0, (c.get("gather",0)+c.get("eat",0))/total),
        }
        # LLM refinement if available
        if llm_available() and len(memories) >= 5:
            sys = ("Infer personality traits for this person from their memory patterns. "
                   "Return ONLY a JSON object with keys: caution, sociability, curiosity, "
                   "industriousness, spirituality (0..1 each). No other text.")
            user = "Recent actions: " + ", ".join(actions[:30])
            out = _call(sys, user, max_tokens=80)
            if out:
                try:
                    # extract json
                    start = out.find("{"); end = out.rfind("}")+1
                    parsed = json.loads(out[start:end])
                    for k in traits:
                        if k in parsed:
                            traits[k] = float(parsed[k])
                    if "spirituality" in parsed:
                        traits["spirituality"] = float(parsed["spirituality"])
                except Exception:
                    pass
        creature.self_concept = traits
        return traits

    def reflect_mortality(self, creature, sim_tick):
        # reflection on aging feeds back into net behavior
        age_years = creature.needs.age / 24.0 / 90.0  # rough
        if age_years < 30:
            return None
        if not llm_available():
            # heuristic
            creature.self_concept["mortality_awareness"] = min(1.0, age_years/80.0)
            return "I am aging."
        sys = ("You are this person's inner voice reflecting on aging and mortality. "
               "2-3 sentences, first person. Then on a new line output JSON: "
               '{"caution_delta":float,"bonding_delta":float,"teaching_delta":float} '
               "between -0.2 and 0.2.")
        user = (f"Age (years): {age_years:.1f}. Health: {creature.needs.health:.2f}. "
                f"Self-concept: {creature.self_concept}.")
        out = _call(sys, user, max_tokens=120)
        creature.last_narrative = out
        # parse deltas and apply to self_concept drives
        if out:
            try:
                start = out.find("{"); end = out.rfind("}")+1
                d = json.loads(out[start:end])
                sc = creature.self_concept
                sc["caution"] = clamp(sc.get("caution",0.5) + d.get("caution_delta",0))
                sc["bonding_drive"] = clamp(sc.get("bonding_drive",0.5) + d.get("bonding_delta",0))
                sc["teaching_drive"] = clamp(sc.get("teaching_drive",0.3) + d.get("teaching_delta",0))
            except Exception:
                pass
        return out

    def theory_of_mind(self, creature, other, memories_other=None):
        # what this creature believes about other
        belief = {
            "other_id": other.id,
            "perceived_fear": other.needs.fear,
            "perceived_health": other.needs.health,
            "trust": 0.5,
        }
        # update trust from memory of interactions
        if creature.memory:
            evs = creature.memory.retrieve(query_tags=["social"], limit=20)
            pos = sum(1 for e in evs if e["action"]=="socialize")
            belief["trust"] = clamp(0.3 + 0.1*pos)
        if llm_available():
            sys = "In 1-2 sentences, what does this person believe the other is feeling? First person."
            user = (f"Other: hunger={other.needs.hunger:.2f} fear={other.needs.fear:.2f} "
                    f"health={other.needs.health:.2f}. My trust: {belief['trust']:.2f}.")
            out = _call(sys, user, max_tokens=60)
            belief["narrative"] = out
        else:
            belief["narrative"] = None
        return belief

    def internal_conflict(self, creature, action, memories):
        # narrated conflict when self-concept and recent actions diverge
        sc = creature.self_concept or {}
        # detect divergence: e.g., high sociability but recent actions mostly flee/social absent
        recent = [m["action"] for m in memories[:10]]
        conflict = None
        if sc.get("sociability",0.5) > 0.7 and "socialize" not in recent:
            conflict = "lonely but avoiding others"
        if sc.get("caution",0.5) < 0.3 and "flee" in recent:
            conflict = "acting cautious despite self-image as bold"
        if conflict and llm_available():
            sys = "Narrate a brief inner conflict in first person, 2 sentences."
            user = f"Conflict: {conflict}. Recent actions: {recent}. Self-concept: {sc}."
            out = _call(sys, user, max_tokens=80)
            creature.last_narrative = out
            return out
        return None

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))