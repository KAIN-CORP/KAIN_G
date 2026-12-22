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

## Design

- **TypeScript and Three.js** reuse the lab’s renderer dependencies and support a self-contained browser build. The separate entry point avoids loading the lab's API client and WebSocket. React handles menus. The simulation owns plain serializable data and never reads wall time. A frame accumulator targets four ticks per second at 1× and limits per-frame simulation work. Rendering and input timing are separate from seeded ticks.
- **World** in `frontend/src/echo/world.ts` uses a 32-bit linear congruential generator. Four scales of value noise and radial falloff form an island. Local height exchange erodes slopes. Sixteen resident mesh chunks share the grid. Global and quadrant modifiers combine with altitude, latitude and climate cycles. The finite 32×32 habitat keeps accelerated runs affordable. This prototype has no large-world streaming.
- **Selection** combines energy from nutrients and prey with temperature, moisture, size, crowding, shading and cognition. Local offspring inherit mutated traits. Branch records link each founding genome to its parent when traits diverge beyond a distance threshold or a new body plan appears. Species controls work on broad groups. A plant tag follows a living member of its branch when possible. The Life panel traces ancestors.
- **Historical progression** constrains the order of innovations. Eligible reproducing populations, oxygen accumulation, stochastic radiation, giant abundance, recovery and cognition determine timing. Impact causes size-dependent losses with spatial refuges for smaller organisms. Agriculture requires a plant ancestor, spreads grain and enables tree clearing. Later advances require surviving crops and cognitive surplus. The civilization is one aggregate society. Major transitions and cultural inventions use explicit gates, so this is a compressed game model with genuine selection inside prescribed stages. It cannot infer all of Earth's history from first principles. Extinction or intervention can stall advancement.
- **Rendering** in `view.ts` builds instanced low-poly bodies, joint offsets, branches, crowns, fields, a settlement, server and projected envoy from primitives. Branch recursion implements a branching L-system. Motion uses interpolated positions and oscillating limb transforms. The rigs are simplified and do not use skinned skeletal meshes. No art files, sound assets or external model weights are loaded.
- **Dialogue** in `dialogue.ts` uses deterministic intent matching, numeric operations, goal memory and character-specific templates. It simulates a city's AI and advisers. There is no general language model, sentience or physical connection to another world. Text never becomes executable code, HTML, paths or URLs. The game has no external action tools. The production content security policy denies network connections. The standalone build hashes its embedded script and needs no web server.
- **Persistence** saves the world, random state, branch archive, council policy and messages in localStorage on contact, replies, page exit, manual saves and every 350 ticks. Speed and camera reset on reload. The timeline displays the newest 300 events and chat displays 100 messages. Evolution has no programmed end. Long runs can fill storage as ancestry grows. The header reports save failures.

## Historical references

[NASA Astrobiology](https://science.nasa.gov/astrobiology/learning-resources/alp/life-many-environments/) informs the microbial and oxygenation sequence. [Oxford University Museum of Natural History](https://learningzone.oumnh.ox.ac.uk/silurian-ordovician-cambrian) covers marine diversification and early land plants. [Natural History Museum](https://www.nhm.ac.uk/discover/when-did-dinosaurs-live.html) covers the dinosaur era and extinction. [Smithsonian Human Origins](https://humanorigins.si.edu/human-characteristics) describes human milestones. The game's strict cultural order is a design constraint. Ticks have no fixed conversion to geological years.

## Rebuild and verify

Run from the project root with frontend dependencies installed. The standalone bundler uses esbuild supplied by Vite. The browser checks require Python Playwright and Microsoft Edge.

```powershell
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run standalone
python scripts/smoke_echo.py
python scripts/smoke_echo.py --standalone
```

Tests cover historical order, seeded continuation after serialization, ancestry, extinction, regional hazards, dialogue and policy effects. The smoke check uses a fresh browser profile, accelerates the world, verifies WebGL, sends messages and reloads the save.
