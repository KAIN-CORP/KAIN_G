# Second Earth

Open **Second Earth.html** in Edge or Chrome to play offline. Alternatively, start EVOLIFE with `npm.cmd run start:desktop` after building the frontend and choose **Second Earth**. These entry points have separate browser storage. The existing Python lab and packaged installers are unchanged.

## First contact

Start with seed 42. Choose 100× and let the world run without interventions. First contact opens Meridian Avenue at 1×. Answer Mira, click a pedestrian or choose a resident from Contact. Choose Planet to see the settlement and Street to return. Drag to orbit, use WASD to explore and scroll to zoom. Every 600 simulated ticks the council can initiate another exchange while its population survives.

### Meridian Avenue

The street is a separate close-up scene of the settlement. It uses the same WebGL renderer, active world, policy, simulation clock and conversation history. Its 24 named residents represent members of the civilization. They have six occupations, shared role-based dialogue, daily travel schedules and a shelter response to hazards in their quadrant. Earlier visits and the council goal affect greetings. The resident buttons address the selected person. Typed prompts go to the council. Street view requires a living civilization at the AI milestone.

The avenue uses instanced geometry for buildings, rounded cars, articulated people, vegetation and lights. Canvas textures draw the shop signs. Visual motion runs at up to 3× for legibility. One simulated day spans 1,200 ticks. Pedestrian positions, camera and traffic are presentation state and reset on reload. The city is a stylized block with simplified movement and scripted conversations. Residents do not have individual language models or independent long-term learning.

| Message | Effect |
|---|---|
| Protect forests, Expand farms, Balance | Change clearing and crop productivity |
| World report | Read population, vegetation and ancestry counts |
| Goal finish my portfolio | Remember one goal and ask about it in later transmissions |
| Next, Clear goal | Plan 25 minutes or stop goal reminders |
| Study 45 chemistry, Plan 30 a presentation | Allocate a session into preparation, practice and review |
| Split 27.50 3 | Divide an amount to the cent |
| 15 % 80, 14 * 3 | Calculate a percentage or basic binary arithmetic |
| Ideas for a garden | Generate prompts from a fixed set of constraints |

Messages are local plain text including earlier goals. Do not enter secrets. Restarting from World replaces the active save after confirmation. Clearing browser data can erase it. Browser file storage may depend on the path. Keep the HTML in one location.

## Runtime and module map

The standalone build uses TypeScript and Three.js because the host application already uses both and the complete renderer and simulation fit in a single offline HTML document. React provides the panels. The standalone entry point does not load the lab client. Vite also builds a separate echo.html entry for the desktop lab.

All game modules below live under frontend/src/echo. World state is plain data. A 32-bit linear congruential generator drives reproduction and geography. A second stream drives cohort sampling. Given the same initial state, sequence of detail changes and interventions at the same ticks, evolution is reproducible. The camera can change which approximation applies. Changing the camera path can therefore change subsequent population histories. Frame time controls the number of fixed ticks processed. One simulated year is one tick. Normal play targets four ticks per second, with an eight-millisecond work budget per frame. Speed is a target and slows on hardware that cannot sustain it.

| Module | Responsibility |
| --- | --- |
| world.ts | Energy, reproduction, population pressure, atmospheric feedback, cultural work, events |
| terrain/ and camera/ | Seeded height field, tile visibility and movement |
| genome/ | Trait inheritance, bounded mutation and geographic divergence |
| behavior/ | Steering using food, crowding, threat and a single evolved tanh unit |
| milestones/ | Evaluate viable ecological transitions and observe first appearances |
| plant-gen/ and creature-gen/ | Recursive branching and articulated body instances |
| awareness/ | Individual scores, social diffusion, goal selection and history |
| ai-terminal/ and residents.ts | City knowledge, inert replies and named conversations |
| renderer/lod.ts and view.ts | Cohort compression, resampling, WebGL batches, picking, follow targets |
| avenue.ts | City scene, character animation and storefront textures generated on canvas |
| main.tsx and saves.ts | Menus, fixed ticks, browser persistence, legacy migration |

## Ecological model

The 32 by 32 habitat has a radial elevation bias and four noise octaves. Every 25 ticks a pair of neighboring cells exchange six percent of their height difference. Sixteen terrain tiles join and leave the scene according to distance and altitude. The CPU retains the shared height field while distant GPU buffers are released. Moisture, latitude, altitude, climate cycles and dust influence biome color and local fitness.

Each animal or plant records identity, branch, position, genome, age, energy and awareness. Numeric traits mutate within bounds. Limb count, branching arity, symmetry and feeding mode can change discretely. A branch stores the founding genome, parent, founding cell and tick. The weighted trait distance increases with separation from the founding cell. A new morphotype or a distance over 1.35 starts a branch. The tree records the last loss of an occupied branch. This is a divergence heuristic and does not test reproductive isolation.

On each detailed step, environmental fit scales food energy. Local competition, baseline maintenance, size and population pressure consume energy. Predators and grazers drain prey energy. High cognition uses inherited seek, flee and flock coefficients to score nearby cells. Above four energy units a viable parent may spend two to reproduce in accessible space. A genome-dependent lifespan, random mortality, starvation and habitat loss remove individuals. Plants compete with taller neighbors for light and disperse over a genome-dependent radius.

### Why each transition happens

| Transition | Mechanism |
| --- | --- |
| First cells | Accumulated chemical opportunity depends on ocean area, nutrients and seeded variation. Crossing the threshold seeds an initial ocean population. |
| Photosynthesis and oxidation | A pigment trait above 0.085 creates a photosynthetic variant. Productivity adds oxygen each tick and dust reduces the contribution. Above 0.25 oxygen, low aerobic capacity reduces energy gain. |
| Complex cells and colonies | Aerobic capacity and organelle complexity permit a new cellular niche. A high cell-count trait enables colonies. |
| Cambrian radiation | Six established colonies unlock faster body-plan mutation. Four distinct limb, diet and symmetry combinations indicate radiation. |
| Land plants, animals and forests | Water tolerance and dispersal allow shoreline plants. Plant abundance raises the reward for land locomotion. Branch depth, growth and an established grazing population enable forests. |
| Megafauna | Resource surplus and low predator pressure favor sibling variants with greater size and metabolic capacity. Both marine and land populations must establish at least eight giants. |
| Impact | Accumulated stochastic exposure during giant dominance or an observer intervention triggers dust. Atmospheric dust cools the landscape and suppresses photosynthesis. The energy loss scales with dust, metabolic demand and size cubed, offset by generalism. No species list is killed. The event requires measured large-body collapse and sufficiently vacant giant niches. The HUD compares size-class census counts, including births, rather than tracking a fixed cohort. |
| Recovery | Smaller generalists can occupy vacant terrestrial niches after dust subsides. Increased mutation promotes radiation. Six individuals and recovering vegetation are required. |
| Civilization | Cognitive ability above 0.45 and energy above two contribute to knowledge. Population cooperation, harvested growth, raw materials, nutrients and founder cognition scale cultural thresholds. |
| Agriculture | The highest combined growth and light score among available ferns supplies the founding crop genotype. Up to eight real tree plots are cleared. Descendant grain competes in the plant system. Council policy affects subsequent clearing and yield. |
| Computing and AI | Cultural work continues through tools, fire, language, agriculture, settlements, writing, cities, industry, electricity and computing. Sufficient computing-era work builds the relay and records its first transmission. Evolution continues. |

Ordering is a design constraint. The clocks, genes, habitat and food web determine timing within it. Disaster timing and technology thresholds are gameplay abstractions. Real mammals existed before the end-Cretaceous extinction and the game models their later radiation. The named occupations and relay are fictional.

## Bodies, awareness and contact

Procedural creatures use a shared body transform with paired limb offsets and joint swings. Limb count, length, symmetry, size, diet, metabolism and land motion affect proportions and gait. The rig is a lightweight transform hierarchy without skin weights. Plants recursively split by arity, angle, scale and depth. Age and growth set height, while density sets leaf size. Meshes use instanced primitives. No model, bitmap or sound files are fetched.

At tool use, the simulation tracks minds on the cognitive lineage and a persistent panel of 24 citizens sampled from its genomes. Each score receives baseline cognition, pulses in the same region and a distance-weighted contribution from neighbors within two cells. A Free individual contributes three times the influence of an Awake individual. The update uses the previous social field to avoid iteration-order cascades. Thresholds at 0.12, 0.36 and 0.75 allow probabilistic transitions in order. Doubt interrupts routines. Awake and Free minds score goals using personal tendencies, local company, public knowledge and policy. First occurrences are logged. The Free counter refers to the named citizens. Their histories and genealogy can be inspected before the relay opens.

The in-world AI has no access path to networks, files, accounts, devices or external actions. The terminal is a closed rule-based program operating on world data. Its input is bounded plain text. It uses regular expressions, direct arithmetic and templates. React displays strings as text. The terminal never interprets supplied code or invokes host APIs. The standalone page embeds a hashed script, denies outbound connections and allows no external assets. Persistence belongs to the host UI. This is a code-level boundary in a shared browser process. It does not claim general intelligence, sentience or protection from arbitrary replacement of the game code.

## Detail levels and storage

The camera selects detailed chunks around its target. In deep time the wide overview retains the island's full ecology. Close observation collapses distant organisms into per-lineage, per-chunk populations. The street uses the aggregate planet while simulating named residents. Each cohort stores count, mean numeric traits, pooled dispersion, food, capacity and representative state. Climate, drift, resource pressure and extinction operate on summaries. Before contact a successful cohort can produce a candidate migrant. Camera approach expands a population by sampling bounded variation around the mean and matching land or water. One representative ID is preserved and other members get new IDs. Aggregation preserves population count at the switch, while individual histories inside that statistical population are approximate.

Save and Load use a manual IndexedDB slot. A separate automatic slot receives periodic updates, contact, replies and visibility changes. A page-exit snapshot uses localStorage when space allows. A revision timestamp resolves competing snapshots without affecting biological randomness. Stored world records include both random streams, terrain, populations, branches, interventions, awareness, milestones, concepts and messages. Manual restore pauses and resets the presentation camera. Browser profiles and file locations can have different storage. The UI displays the latest 300 events and 100 messages. The archive remains in the save. Long play is limited by browser storage.
 
## Historical references

[NASA Astrobiology](https://science.nasa.gov/astrobiology/learning-resources/alp/life-many-environments/) informs the microbial and oxygenation sequence. [Oxford University Museum of Natural History](https://learningzone.oumnh.ox.ac.uk/silurian-ordovician-cambrian) covers marine diversification and early land plants. [Natural History Museum](https://www.nhm.ac.uk/discover/when-did-dinosaurs-live.html) covers the dinosaur era and extinction. [Smithsonian Human Origins](https://humanorigins.si.edu/human-characteristics) describes human milestones. The game's strict cultural order is a design constraint. Ticks have no fixed conversion to geological years.


The [Smithsonian geologic gallery](https://ocean.si.edu/through-time/ancient-seas/ocean-throughout-geologic-time-image-gallery) describes oxygenation and early complex cells. [NASA Earth Observatory](https://science.nasa.gov/earth/earth-observatory/sediment-swirls-off-the-yucatan-149114/) describes the atmospheric effects of impact debris. [Natural History Museum](https://www.nhm.ac.uk/discover/dinosaur-extinction.html) covers extinction and subsequent diversification.

## Validation

See README.md for commands. Unit and integration tests cover repeatability, extinction, biological thresholds, dialogue isolation, local and social awareness, cohort counts and exact state restoration. The seed sweep verifies all stages and the relative loss of large organisms. The browser script measures requestAnimationFrame throughput in each view over five seconds and samples the long run every minute. The headless simulation soak runs 400 steps per second and expands the final cohorts. A frame average on one machine is not a guarantee on all hardware.
