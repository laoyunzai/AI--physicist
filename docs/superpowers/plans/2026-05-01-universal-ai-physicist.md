# Universal AI-Physicist Implementation Plan

## Principle
LLM generates complete experimental code from scratch based on the topic. Our codebase only provides:
- Prompt engineering to guide LLM
- Available tool libraries (SymPy, NumPy, etc.) for LLM to optionally use
- Generic verification framework (code executability, output format)
- Adaptive paper writing prompts

No fixed templates. No mandatory code skeletons.

## Files to Modify/Create

### 1. Core Runner (`ai_scientist/universal_runner.py`)
- **Purpose**: Replace `web_runner.py` template-based execution
- **What it does**:
  - Does NOT copy fixed templates
  - Provides LLM with a prompt to generate a complete `experiment.py` for the given topic
  - Saves generated code to workspace
  - Executes the code and captures `final_info.json` and `verification.json`
  - If execution fails, feeds error back to LLM for correction (retry loop)
- **Key function**: `generate_and_run_experiment(context, feedback)`

### 2. Task Router (`ai_scientist/task_router.py`)
- **Purpose**: Light-weight classification of topic into task type
- **Types**: `auto` (default), `symbolic`, `numerical`, `mixed`, `literature`
- **Behavior**: Only influences prompt style, does NOT constrain code content
- **Implementation**: Simple keyword matching + optional LLM classification prompt

### 3. Symbolic Toolkit (`ai_scientist/symbolic_toolkit.py`)
- **Purpose**: Curated SymPy utilities as optional tools for LLM
- **Contents**: Hamiltonian builder, commutator calculator, series expansion, eigenvalue solver, dimensional analysis
- **Usage**: LLM prompt mentions these are available; LLM decides whether to import and use them
- **NOT mandatory**

### 4. Universal Verifier (`ai_scientist/universal_verifier.py`)
- **Purpose**: Generic checks on LLM-generated experiments
- **Checks**:
  1. Code executes without error
  2. Produces `final_info.json` with expected structure
  3. Produces `verification.json` (if code claims physical checks)
  4. Optional heuristic: output values are finite and within reasonable ranges
- **Behavior**: Returns pass/fail with detailed error. Failed checks feed back to LLM for code correction.

### 5. Universal Orchestrator (`ai_scientist/universal_orchestrator.py`)
- **Purpose**: Replace `web_orchestrator.py`
- **Flow**:
  1. **idea**: LLM generates research idea JSON
  2. **novelty**: LLM assesses novelty
  3. **plan**: LLM writes a research plan (approach, methods, expected results)
  4. **experiment**: LLM generates complete `experiment.py` → execute → verify → iterate if fail
  5. **plot**: LLM generates `plot.py` (optional, if experiment doesn't self-plot)
  6. **writeup**: LLM writes paper based on actual results and task type
  7. **review**: LLM reviews the paper
- **Adaptive**: Prompts adapt based on task_router output

### 6. Backend Adapter (`web/backend/runner_adapter.py`)
- **Purpose**: Wire new orchestrator into FastAPI
- **Changes**:
  - Use `universal_orchestrator` instead of `web_orchestrator`
  - Remove template references
  - Add task_type to run creation

### 7. Models (`web/backend/models.py`)
- **Changes**:
  - Add `task_type` field to `RunCreate`
  - Remove `template` field (or make it optional/deprecated)
  - Update `RunRecord` accordingly

### 8. Frontend (`web/frontend/src/App.tsx`)
- **Changes**:
  - Remove `template` selection (currently hardcoded to `theory_physics`)
  - Add `task_type` dropdown (Auto / Symbolic / Numerical / Mixed / Literature)
  - Pass `task_type` to backend on run creation

### 9. Launch Script (`launch_scientist.py`)
- **Purpose**: Keep CLI working with universal runner
- **Changes**:
  - Remove `--experiment` argument or repurpose it as topic
  - Add `--task-type` argument
  - Use new universal pipeline

## Implementation Order

1. Create `task_router.py`, `symbolic_toolkit.py`, `universal_verifier.py` (foundations)
2. Create `universal_runner.py` (core execution logic)
3. Create `universal_orchestrator.py` (pipeline orchestration)
4. Modify `runner_adapter.py`, `models.py` (backend wiring)
5. Modify frontend App.tsx (UI wiring)
6. Update `launch_scientist.py` (CLI wiring)
7. Tests and verification

## Testing Strategy

- Unit tests for task_router (keyword matching)
- Unit tests for symbolic_toolkit (SymPy functions work)
- Unit tests for universal_verifier (pass/fail cases)
- Integration test: create a run with topic "1D transverse field Ising model", verify it generates executable code and produces results
- Integration test: create a run with topic "Harmonic oscillator energy levels", verify symbolic/numerical hybrid works

## Success Criteria

- User can enter ANY physics topic and the system generates research idea, executes code, verifies results, and writes a paper
- No hardcoded references to Ising model or theory_physics template in the main flow
- LLM has freedom to choose methods, libraries, and code structure
- System gracefully handles code generation failures with retry logic
