---
name: uml-architect
description: "Explore an unfamiliar codebase and generate top-down PlantUML architecture, module, and functional detail design diagrams plus a compressed exploration/context.md file for downstream skills."
---

# UML Architect

Explore an unfamiliar codebase or multi-repo system and output **source-verified PlantUML (`.puml`) diagrams** into `./exploration/` in the current workspace, broken down top-down from system architecture to modules and functional detail design.

## Output Layout (`exploration/`)

Write all generated files into `./exploration/` at the workspace root:

```text
exploration/
├── README.md                          # Leader onboarding brief, reading order, diagram index, and code map table
├── context.md                         # Compressed, agent-ready workspace context for downstream skills (estimation, routing)
├── 01-system-context.puml             # L1: System boundary, actors, external systems & protocols
├── 02-container-architecture.puml     # L2: Runtime processes/services, data stores, queues, hardware/HIL targets
├── 03-module-overview.puml            # L3: Internal packages/modules, architectural layers & dependency direction
├── modules/                           # L3b: One focused diagram per major module/subsystem
│   └── <module>-components.puml       # Internal classes, interfaces, data models & collaborations
└── flows/                             # L4: Functional detail design (one file per critical path or lifecycle)
    ├── <flow>-sequence.puml           # End-to-end request, event, or signal sequence
    ├── <entity>-state.puml            # Lifecycle / state machine (when stateful logic exists)
    └── <process>-activity.puml        # Branching/algorithmic logic (when complex control flow exists)
```

Scaling rules:
- Omit tiers that do not apply (skip `02-container-architecture.puml` for a single-library repo; skip `*-state.puml` or `*-activity.puml` when no stateful or branching logic exists).
- Split any module or flow exceeding ~18–20 elements into multiple focused `.puml` files rather than producing one dense diagram.

## Exploration Workflow

1. **Incremental Check & Repo/Boundary Scan**:
   - If `./exploration/context.md` already exists, read it first and check `git diff <git_commit>..HEAD` (or recent changes) to update only affected diagrams, `exploration/README.md`, and `exploration/context.md` rather than re-exploring unchanged subsystems from scratch.
   - Otherwise, inspect top-level manifests (`package.json`, `Cargo.toml`, `pyproject.toml`, `CMakeLists.txt`, `go.mod`, `docker-compose.yml`, `.github/workflows/`), `README.md`, and `CODEOWNERS` to identify entry points (APIs, CLI binaries, background workers, ECU/service loops, HIL test harnesses) and external dependencies (databases, brokers, CAN/gRPC/REST clients).
   - **Done when**: Runtime processes, external boundaries, and candidate subsystems are listed from real manifests/configs.
2. **Trace Real Flows & Modules**:
   - Read actual entry-point handlers, service wiring, module interfaces, data structures, and state transitions before writing any diagram.
   - Record exact file paths and line ranges (`path/to/file.ext#L10-L45`) for every component, interface, and edge you will draw.
   - **Done when**: Every planned L1–L4 diagram has verified source citations for its elements and relationships.
3. **Generate Top-Down PlantUML Files in `exploration/`**:
   - Create `exploration/` (plus `exploration/modules/` and `exploration/flows/` as needed).
   - Write the diagrams in top-down order (`01-system-context.puml` → `02-container-architecture.puml` → `03-module-overview.puml` → `modules/*.puml` → `flows/*.puml`), following the PlantUML & Accuracy Rules below.
   - **Done when**: Every applicable tier from system context down to functional detail design is saved as a self-contained `.puml` file.
4. **Write `exploration/README.md`**:
   - **Leader Onboarding Brief (5–8 bullets)**: What the system does, tech stack, build/test commands, deployment/HIL target, and top 2–3 architectural risks or hotspots.
   - **Reading Order & Diagram Index**: Top-down links to every generated `.puml` file (`[01-system-context.puml](01-system-context.puml)`, etc.) with a 1–2 sentence summary of each.
   - **Code Map Table**: `Component | Path | Owner (if known) | Purpose`.
   - **Done when**: `exploration/README.md` indexes every `.puml` file and maps every documented component to its source path.
5. **Synthesize Compressed Context (`exploration/context.md`)**:
   - Compress all explored architecture, modules, and functional flows into `./exploration/context.md` as a single high-signal, token-efficient reference (~150–300 lines; dense structured markdown/tables, no duplicated PlantUML code blocks) containing:
     1. **Metadata header**: `repo`, `generated_at` (ISO date), and `git_commit` (short SHA if in a git repo) so downstream skills can detect staleness.
     2. **System Summary (2–3 sentences)**: Purpose, runtime architecture, primary tech stack, and build/test/deploy commands.
     3. **Module & Dependency Index**: `Module | Path(s) | Responsibility | Depends On | Depended By | Coupling/Risk | Owner`.
     4. **External Boundaries & HIL/Hardware Interfaces**: External APIs, databases, brokers, CAN/gRPC/REST/ECU/HIL targets, and known bottlenecks.
     5. **Critical Flows & State Machines**: 1–2 line compressed execution traces (`Flow: Entry -> Modules -> External/HIL -> Exit`, citing exact source paths and `.puml` pointer).
     6. **Estimation & Change Hotspots**: Tightly coupled areas, low/missing test coverage, slow build/HIL verification paths, and frequent cross-team coordination points.
     7. **Diagram Pointer Map**: Topic/module -> `exploration/*.puml` path so downstream skills only open a `.puml` file when deeper detail is needed.
   - **Done when**: `exploration/context.md` is written, stays concise (~150–300 lines), includes freshness metadata, and indexes every major module, flow, and hotspot discovered.
6. **Verify Output**:
   - Check that every `.puml` file starts with `@startuml`, ends with `@enduml`, and cites real source paths.
   - Check that `exploration/context.md` exists, includes freshness metadata (`git_commit`/`generated_at`), and references all generated `.puml` diagrams.
   - If `plantuml` is installed (`command -v plantuml`), run `plantuml -checkonly` on all generated `.puml` files and fix any syntax errors before finishing.
   - **Done when**: All files pass structure/syntax checks and every link in `exploration/README.md` and `exploration/context.md` resolves to a generated file.

## PlantUML & Accuracy Rules

- Ground every node, participant, class, state, and arrow in code or config actually read in this session; stereotype any inferred external dependency with `<<inferred>>`.
- Use **self-contained standard PlantUML** (`package`, `component`, `interface`, `database`, `queue`, `actor`, `node`, `class`, `participant`, `state`, `start`/`stop`, `skinparam`); avoid remote `!include https://...` URLs so diagrams render offline and behind corporate proxies.
- Assign explicit ASCII aliases to every element whose name has spaces or special characters (e.g., `component "Auth Gateway (gRPC)" as auth_gw`).
- Include a `title` and a short `note` or `legend` citing the primary source files in each `.puml` file.
- Keep each diagram focused (~8–20 elements max); break larger subsystems into multiple linked `.puml` files.
