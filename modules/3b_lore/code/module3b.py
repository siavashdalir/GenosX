"""GenosX Module 3B: Causal Ecosystem Auditor, Lore & Prompt Generation.

This is the consolidated local runner derived from the Module 3B.2.1 Gemini notebook.
It uses Gemini for enrichment, Google Drive for remote checkpoint/output sync, and a
local SQLite state store for crash-safe resume. It does not install or download local LLMs.
"""
from __future__ import annotations

__version__ = "3B.2.1"


# ============================================================================
# Consolidated component: config.py
# ============================================================================

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

SCHEMA_VERSION = "3B.2.0"

HERO_ARCHETYPES: List[str] = [
    "Humanoid",
    "Quadruped_Mammal",
    "Avian",
    "Cetacean",
    "Arthropod",
]

BIAS_MODES: List[str] = ["EARTH_STRICT", "RELATABLE_ALIEN", "UNBIASED_ALIEN"]

WORLD_ALIASES: Dict[str, List[str]] = {
    "earth_prime": ["earth_prime", "earth_like"],
    "nyx_sterile": ["nyx_sterile", "sterile_void"],
    "boron_nitrogen": ["boron_nitrogen"],
    "cryogenic_silane": ["cryogenic_silane"],
    "siloxane_dense": ["siloxane_dense"],
    "sulfur_chain": ["sulfur_chain"],
}

FORBIDDEN_STORYLINE_TERMS: List[str] = [
    "prime transit anomaly",
    "outer_distraction_pool",
    "inner_guardian_ring",
    "guardian faction",
    "first contact",
    "solvent/realm bleed wars",
    "realm bleed wars",
    "synthetic/kevlar hegemony",
    "kevlar hegemony",
    "great migration conflicts",
]

EMBEDDED_0E_FALLBACK = {
    "shrinkwrap_hero_archetypes": {
        "Humanoid": {"symmetry_mode": "BILATERAL", "preferred_limb_pairs": 2, "default_gait_key": "BIPED_ALTERNATING"},
        "Quadruped_Mammal": {"symmetry_mode": "BILATERAL", "preferred_limb_pairs": 2, "default_gait_key": "QUADRUPED_TROT"},
        "Avian": {"symmetry_mode": "BILATERAL", "preferred_limb_pairs": 2, "default_gait_key": "WING_STROKE_AND_HOP"},
        "Cetacean": {"symmetry_mode": "BILATERAL", "preferred_limb_pairs": 1, "default_gait_key": "FLUKED_UNDULATION"},
        "Arthropod": {"symmetry_mode": "BILATERAL", "preferred_limb_pairs": 3, "default_gait_key": "HEXAPOD_TRIPOD"},
    },
    "bias_modes": {
        "EARTH_STRICT": {"topological_attractors": {"shrinkwrap_hero_pull_weight": 0.90}, "kinematic_and_grace_attractors": {"beauty_critic_grace_floor": 0.72}},
        "RELATABLE_ALIEN": {"topological_attractors": {"shrinkwrap_hero_pull_weight": 0.52}, "kinematic_and_grace_attractors": {"beauty_critic_grace_floor": 0.60}},
        "UNBIASED_ALIEN": {"topological_attractors": {"shrinkwrap_hero_pull_weight": 0.10}, "kinematic_and_grace_attractors": {"beauty_critic_grace_floor": 0.48}},
    },
}


@dataclass
class RunConfig:
    input_roots: List[Path]
    work_dir: Path
    gdrive_folder_id: Optional[str] = None
    token_path: Optional[Path] = None
    gemini_model: str = "gemini-3.1-flash-lite-preview"
    gemini_api_key: Optional[str] = None
    gemini_rpm: float = 12.0
    max_tokens_per_batch: int = 8192
    batch_size: int = 8
    sync_every_n_batches: int = 1
    max_session_minutes: int = 620
    no_llm: bool = False
    target_worlds: Optional[List[str]] = None
    max_entities_per_category: Optional[int] = None


# ============================================================================
# Consolidated component: schemas.py
# ============================================================================

import re
from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


HeroArchetypeLiteral = Literal[
    "Humanoid",
    "Quadruped_Mammal",
    "Avian",
    "Cetacean",
    "Arthropod",
]

INTERNAL_LEAK_PATTERNS = [
    re.compile(r"srv_v\d+[a-zA-Z0-9_]*::", re.IGNORECASE),
    re.compile(r"::(?:LIN|WLD|CMP|PLY|RNU_[A-Z]+|RUNQ_[A-Z]+)::", re.IGNORECASE),
    re.compile(r"\bUNQ_[A-Z0-9_]{6,}\b"),
    re.compile(r"\b[0-9a-f]{20,32}\b", re.IGNORECASE),
]


def check_no_internal_leaks(text: str, forbidden_exact_tokens: Optional[List[str]] = None) -> List[str]:
    issues: List[str] = []
    if not text:
        return issues
    for pat in INTERNAL_LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            issues.append(f"Leaked internal ID/hash pattern: {m.group(0)}")
    low = text.lower()
    for term in FORBIDDEN_STORYLINE_TERMS:
        if term in low:
            issues.append(f"Forbidden storyline boundary term: {term}")
    if forbidden_exact_tokens:
        for tok in forbidden_exact_tokens:
            if tok and len(tok) >= 8 and tok.lower() in low:
                issues.append(f"Leaked exact secret/hash token: {tok}")
    return issues


class AbilityLoreItem(BaseModel):
    ability_id: str
    primitive_id: str
    scientific_ability_name: str = Field(..., min_length=3, max_length=80)
    game_ability_name: str = Field(..., min_length=3, max_length=64)
    ability_description: str = Field(..., min_length=15, max_length=400)


class EntityLLMEnrichment(BaseModel):
    entity_uid: str
    # Dual Scientific + Gaming-World Naming
    scientific_common_name: str = Field(..., min_length=2, max_length=64)
    scientific_binomial: str = Field(..., min_length=4, max_length=80)
    game_display_name: str = Field(..., min_length=2, max_length=64)
    game_title_epithet: str = Field(default="", max_length=80)

    # Fact-based Narrative & Causal Lore
    causal_biography: str = Field(..., min_length=40, max_length=1200)
    field_story_note: str = Field(..., min_length=30, max_length=900)

    # Ability Naming & Descriptions
    ability_lore: List[AbilityLoreItem] = Field(default_factory=list, max_length=8)

    # Gameplay Clues & Hints
    capture_clues: List[str] = Field(..., min_length=3, max_length=5)
    backbone_analyzer_clues: List[str] = Field(default_factory=list, max_length=5)
    companion_hints: List[str] = Field(default_factory=list, max_length=4)

    # 0E Shrinkwrap Tagging
    shrinkwrap_archetype_id: Optional[HeroArchetypeLiteral] = None
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    classification_rationale: str = Field(default="", max_length=400)

    @field_validator("scientific_common_name", "game_display_name")
    @classmethod
    def validate_short_name(cls, v: str) -> str:
        clean = " ".join(v.strip().split())
        if len(clean.split()) > 5:
            clean = " ".join(clean.split()[:4])
        if not clean:
            raise ValueError("Name cannot be empty")
        return clean

    @field_validator("scientific_binomial")
    @classmethod
    def validate_binomial(cls, v: str) -> str:
        clean = " ".join(v.strip().split())
        parts = re.sub(r"[^A-Za-z\- ]", "", clean).split()
        if len(parts) < 2:
            genus = (parts[0] if parts else "Xenomorphus").capitalize()
            return f"{genus} primus"
        return f"{parts[0].capitalize()} {parts[1].lower()}"

    @field_validator("capture_clues")
    @classmethod
    def validate_capture_clues(cls, v: List[str]) -> List[str]:
        cleaned = [" ".join(str(x).strip().split()) for x in v if str(x).strip()]
        if len(cleaned) < 3:
            raise ValueError("capture_clues must contain at least 3 progressive steps")
        return cleaned[:5]


class BatchEnrichmentResponse(BaseModel):
    items: List[EntityLLMEnrichment]


# ============================================================================
# Consolidated component: discovery.py
# ============================================================================

import csv
import json
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple



def strip_ws(obj: Any) -> Any:
    """Recursively strip whitespace on dict keys and string values (handles M2/M3A trailing-space quirk)."""
    if isinstance(obj, dict):
        return {str(k).strip(): strip_ws(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip_ws(v) for v in obj]
    if isinstance(obj, str):
        return obj.strip()
    return obj


def load_json_clean(path: Path, default: Any = None) -> Any:
    if not path or not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return strip_ws(json.load(f))


def load_csv_clean(path: Path) -> List[Dict[str, str]]:
    if not path or not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows: List[Dict[str, str]] = []
        for row in reader:
            rows.append({(k.strip() if k else ""): (v.strip() if isinstance(v, str) else v) for k, v in row.items()})
        return rows


def load_records_flexible(directory: Path, stem: str) -> List[Dict[str, Any]]:
    """Supports either <stem>.csv or <stem>.json (handles sample JSON vs full CSV)."""
    csv_path = directory / f"{stem}.csv"
    if csv_path.exists():
        return load_csv_clean(csv_path)
    json_path = directory / f"{stem}.json"
    if json_path.exists():
        data = load_json_clean(json_path, default=[])
        return data if isinstance(data, list) else [data]
    return []


def safe_json_loads(val: Any, default: Any = None) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "null"}:
        return default
    try:
        return strip_ws(json.loads(s))
    except Exception:
        return default


def parse_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    s = str(val).strip().lower()
    if s in {"true", "1", "yes", "y"}:
        return True
    if s in {"false", "0", "no", "n"}:
        return False
    return default


@dataclass
class DiscoveredWorldPaths:
    world_id: str
    server_id: str
    native_dir: Optional[Path] = None
    catalogue_dir: Optional[Path] = None
    module1_dir: Optional[Path] = None
    module2_dir: Optional[Path] = None


@dataclass
class DiscoveredUniverse:
    extracted_roots: List[Path] = field(default_factory=list)
    module0_dir: Optional[Path] = None
    module1_root: Optional[Path] = None
    module2_root: Optional[Path] = None
    module3a_root: Optional[Path] = None
    server_wide_dir: Optional[Path] = None
    server_id: str = "unknown_server"
    worlds: Dict[str, DiscoveredWorldPaths] = field(default_factory=dict)


def auto_extract_zips(search_roots: List[Path], extract_base: Path) -> List[Path]:
    """Automatically unzips any .zip inputs into extract_base with marker caching for fast restarts."""
    extract_base.mkdir(parents=True, exist_ok=True)
    discovered_roots = [Path(r) for r in search_roots if Path(r).exists()]
    for root in list(discovered_roots):
        if root.is_file() and root.suffix.lower() == ".zip":
            zip_files = [root]
        elif root.is_dir():
            zip_files = sorted(root.glob("*.zip")) + sorted(root.glob("*/*.zip"))
        else:
            zip_files = []
        for zf in zip_files:
            target = extract_base / zf.stem
            marker = target / ".extracted_ok"
            if not marker.exists():
                target.mkdir(parents=True, exist_ok=True)
                print(f"[discovery] Extracting zip: {zf} -> {target}")
                with zipfile.ZipFile(zf, "r") as z:
                    z.extractall(target)
                marker.write_text("ok", encoding="utf-8")
            if target not in discovered_roots:
                discovered_roots.append(target)
    if extract_base not in discovered_roots:
        discovered_roots.append(extract_base)
    return discovered_roots


def _find_dir_containing(roots: List[Path], marker_relpath: str) -> Optional[Path]:
    """Find directory D such that (D / marker_relpath).exists()."""
    parts = Path(marker_relpath).parts
    target_name = parts[-1]
    for root in roots:
        for p in root.rglob(target_name):
            # Walk up len(parts)-1 levels
            cand = p
            ok = True
            for part in reversed(parts):
                if cand.name != part:
                    ok = False
                    break
                cand = cand.parent
            if ok and (cand / marker_relpath).exists():
                return cand
    return None


def _resolve_world_subdir(base_dirs: List[Optional[Path]], world_id: str, required_file: str) -> Optional[Path]:
    aliases = WORLD_ALIASES.get(world_id, [world_id])
    for base in base_dirs:
        if not base or not base.exists():
            continue
        for alias in aliases:
            cand = base / alias
            if (cand / required_file).exists():
                return cand
    return None


def discover_universe(search_roots: List[Path], extract_base: Path) -> DiscoveredUniverse:
    all_roots = auto_extract_zips(search_roots, extract_base)
    uni = DiscoveredUniverse(extracted_roots=all_roots)

    # 1. Module 0: directory containing 0e/anatomy_bias_db.json
    uni.module0_dir = _find_dir_containing(all_roots, "0e/anatomy_bias_db.json")

    # 2. Module 3A root: find full_extended/ (contains native_outputs or creature_catalogues)
    for root in all_roots:
        for cand in [root] + list(root.rglob("full_extended")):
            if cand.is_dir() and ((cand / "native_outputs").exists() or (cand / "creature_catalogues").exists()):
                uni.module3a_root = cand
                uni.server_wide_dir = cand
                break
        if uni.module3a_root:
            break

    # Fallback: single-world native folder directly (e.g., module3a_sample_earth_only)
    if uni.module3a_root is None:
        m3_man = _find_dir_containing(all_roots, "module3_manifest.json")
        if m3_man:
            uni.module3a_root = m3_man.parent

    # 3. Module 1 root
    m1_five = _find_dir_containing(all_roots, "five_world_experiment/earth_like/world_state.json")
    if m1_five:
        uni.module1_root = m1_five
    else:
        m1_direct = _find_dir_containing(all_roots, "earth_like/world_state.json")
        if m1_direct:
            uni.module1_root = m1_direct

    # 4. Module 2 root
    m2_dir = _find_dir_containing(all_roots, "earth_prime/unique_solvent_registry.csv")
    if m2_dir:
        uni.module2_root = m2_dir

    # 5. Enumerate all worlds in Module 3A
    native_world_dirs: Dict[str, Tuple[str, Path]] = {}
    cat_world_dirs: Dict[str, Path] = {}

    if uni.module3a_root:
        native_base = uni.module3a_root / "native_outputs"
        if native_base.exists():
            for srv_dir in sorted(native_base.iterdir()):
                if not srv_dir.is_dir():
                    continue
                for w_dir in sorted(srv_dir.iterdir()):
                    if w_dir.is_dir() and (w_dir / "module3_manifest.json").exists():
                        native_world_dirs[w_dir.name] = (srv_dir.name, w_dir)
                        uni.server_id = srv_dir.name

        cat_base = uni.module3a_root / "creature_catalogues"
        if cat_base.exists():
            for w_dir in sorted(cat_base.iterdir()):
                if w_dir.is_dir():
                    cat_world_dirs[w_dir.name] = w_dir

        # Single-world fallback
        if not native_world_dirs and not cat_world_dirs:
            for p in uni.module3a_root.rglob("module3_manifest.json"):
                man = load_json_clean(p, {})
                wid = man.get("world_id", p.parent.name)
                sid = man.get("server_id", "default_server")
                native_world_dirs[wid] = (sid, p.parent)
                uni.server_id = sid

    all_world_ids = sorted(set(native_world_dirs.keys()) | set(cat_world_dirs.keys()))
    m1_candidates = []
    if uni.module1_root:
        m1_candidates = [uni.module1_root / "five_world_experiment", uni.module1_root]

    for wid in all_world_ids:
        sid, nat_dir = native_world_dirs.get(wid, (uni.server_id, None))
        cat_dir = cat_world_dirs.get(wid)
        m1_dir = _resolve_world_subdir(m1_candidates, wid, "world_state.json")
        m2_dir_w = _resolve_world_subdir([uni.module2_root], wid, "unique_solvent_registry.csv")
        uni.worlds[wid] = DiscoveredWorldPaths(
            world_id=wid,
            server_id=sid,
            native_dir=nat_dir,
            catalogue_dir=cat_dir,
            module1_dir=m1_dir,
            module2_dir=m2_dir_w,
        )

    return uni


# ============================================================================
# Consolidated component: auditor.py
# ============================================================================

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple












@dataclass
class Module0Context:
    loaded_from_disk: bool
    anatomy_bias: Dict[str, Any]
    capture_templates: Dict[str, Dict[str, Any]]
    interaction_rules: Dict[str, Any]
    stat_taxonomy: Dict[str, Any]
    polymers: Dict[str, Any] = field(default_factory=dict)


def load_module0_context(module0_dir: Optional[Path]) -> Module0Context:
    if module0_dir and (module0_dir / "0e" / "anatomy_bias_db.json").exists():
        anatomy = load_json_clean(module0_dir / "0e" / "anatomy_bias_db.json", EMBEDDED_0E_FALLBACK)
        cap_raw = load_json_clean(module0_dir / "0d" / "capture_minigame_templates.json", {"templates": []})
        eco_raw = load_json_clean(module0_dir / "0d" / "ecological_interaction_rules.json", {})
        stat_raw = load_json_clean(module0_dir / "0d" / "stat_taxonomy.json", {})
        poly_raw = load_json_clean(module0_dir / "0a" / "polymer_chains.json", {})
        templates = {t["id"]: t for t in cap_raw.get("templates", []) if isinstance(t, dict) and "id" in t}
        return Module0Context(
            loaded_from_disk=True,
            anatomy_bias=anatomy,
            capture_templates=templates,
            interaction_rules=eco_raw,
            stat_taxonomy=stat_raw,
            polymers=poly_raw,
        )
    return Module0Context(
        loaded_from_disk=False,
        anatomy_bias=EMBEDDED_0E_FALLBACK,
        capture_templates={},
        interaction_rules={},
        stat_taxonomy={},
        polymers={},
    )


def score_shrinkwrap_candidates(
    *,
    entity_category: str,
    bias_mode: str,
    structural_form: str,
    locomotion_mode: str,
    symmetry_hint: str,
    body_plan_3d: Optional[Dict[str, Any]] = None,
    morphology_blueprint: Optional[Dict[str, Any]] = None,
    effective_shrinkwrap_pull: Optional[float] = None,
    tech_capable_flag: bool = False,
    human_targeted_mechanisms: Any = None,
) -> Dict[str, Any]:
    """
    Deterministic Module 0E Shrinkwrap eligibility gate & 5-Hero-Archetype scorer.
    Returns candidate ranking + eligibility for Modules 4 & 5B.
    """
    # 1. Non-animal / non-motile / realm-field entities are procedural-only
    if entity_category in {"Stationary_Flora", "Realm_Non_Unique", "Realm_Unique"}:
        return {
            "shrinkwrap_eligible": False,
            "recommended_archetype": None,
            "candidate_scores": {},
            "eligibility_reason": f"{entity_category} uses procedural geometry/realm fields rather than 0E animal Shrinkwrap.",
        }

    form_u = (structural_form or "").upper()
    loco_u = (locomotion_mode or "").upper()
    sym_u = (symmetry_hint or "").upper()

    if any(k in form_u for k in ["MICROBIAL_MAT", "MYCELIAL", "LITHIC", "FROND", "CANOPY", "BRYOPHYTE", "KELP", "SPIRE_COLONY"]):
        return {
            "shrinkwrap_eligible": False,
            "recommended_archetype": None,
            "candidate_scores": {},
            "eligibility_reason": f"Sessile/flora structural_form ({form_u}) is procedural-only.",
        }

    support = (body_plan_3d or {}).get("support_structure", {}) if isinstance(body_plan_3d, dict) else {}
    support_type = str(support.get("support_type") or (morphology_blueprint or {}).get("support_system") or "").upper()
    gait_key = str(((body_plan_3d or {}).get("kinematics") or {}).get("gait_key") or "").upper()
    limb_pairs = support.get("limb_pair_count")
    if limb_pairs is None and isinstance(morphology_blueprint, dict) and morphology_blueprint.get("appendage_count") is not None:
        try:
            limb_pairs = max(0, int(morphology_blueprint["appendage_count"]) // 2)
        except Exception:
            limb_pairs = None

    # Check UNBIASED_ALIEN / low pull gate
    pull = effective_shrinkwrap_pull
    if pull is None:
        pull = 0.90 if bias_mode == "EARTH_STRICT" else (0.52 if bias_mode == "RELATABLE_ALIEN" else 0.10)

    body_plan_id = str((morphology_blueprint or {}).get("body_plan_id") or "").upper()
    if bias_mode == "UNBIASED_ALIEN" and (pull < 0.25 or sym_u in {"RADIAL", "FLUID", "FLOATING", "LATTICE"} or body_plan_id == "FLUID_COHESIVE_MASS"):
        return {
            "shrinkwrap_eligible": False,
            "recommended_archetype": None,
            "candidate_scores": {},
            "eligibility_reason": f"UNBIASED_ALIEN entity (pull={pull:.3f}, sym={sym_u}) marked procedural-only / non-shrinkwrap.",
        }

    # 2. Score all 5 Hero Archetypes deterministically
    scores: Dict[str, float] = {arch: 0.10 for arch in HERO_ARCHETYPES}

    # Locomotion signals
    if "AQUATIC" in loco_u or "SWIMMER" in loco_u or "PELAGIC" in form_u or "LEVIATHAN" in form_u:
        scores["Cetacean"] += 0.55
    if "AEROSTATIC" in loco_u or "AERIAL" in loco_u or "RAPTOR" in form_u or "FLIGHT" in loco_u or "WING" in gait_key:
        scores["Avian"] += 0.55
    if "TERRESTRIAL" in loco_u or "BURROWING" in loco_u or "GRAZER" in form_u:
        scores["Quadruped_Mammal"] += 0.40
        scores["Arthropod"] += 0.30
    if "AMPHIBIOUS" in loco_u:
        scores["Quadruped_Mammal"] += 0.32
        scores["Cetacean"] += 0.22
        scores["Arthropod"] += 0.18

    # Skeletal / Support / Appendage signals
    if any(k in support_type for k in ["EXOSKELETON", "EXO", "CHITIN", "CARAPACE", "LATTICE"]):
        scores["Arthropod"] += 0.45
    if "HEXAPOD" in gait_key or (isinstance(limb_pairs, int) and limb_pairs >= 3):
        scores["Arthropod"] += 0.35
    if "FLUKED" in gait_key or (isinstance(limb_pairs, int) and limb_pairs <= 1 and "SWIM" in loco_u):
        scores["Cetacean"] += 0.35
    if "QUADRUPED" in gait_key or (isinstance(limb_pairs, int) and limb_pairs == 2 and "TERRESTRIAL" in loco_u):
        scores["Quadruped_Mammal"] += 0.30
    if "BIPED" in gait_key:
        scores["Humanoid"] += 0.55

    # Cognitive / Humanoid / Co-evolution signals
    has_human_mech = bool(human_targeted_mechanisms) and str(human_targeted_mechanisms) not in {"[]", "{}"}
    if tech_capable_flag or entity_category == "Player_Species_Slot":
        scores["Humanoid"] += 0.45
    if has_human_mech and bias_mode == "EARTH_STRICT":
        scores["Quadruped_Mammal"] += 0.15
        scores["Humanoid"] += 0.20

    # Clamp & normalize
    total = sum(scores.values()) or 1.0
    norm_scores = {k: round(v / total, 4) for k, v in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))}
    best_arch = max(norm_scores.items(), key=lambda kv: kv[1])[0]

    return {
        "shrinkwrap_eligible": True,
        "recommended_archetype": best_arch,
        "candidate_scores": norm_scores,
        "eligibility_reason": f"Eligible under {bias_mode} (pull={pull:.3f}); top deterministic match={best_arch}.",
    }


def audit_world(
    world_paths: DiscoveredWorldPaths,
    world_summary: Dict[str, Any],
    m0_ctx: Module0Context,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Read-only scientific, provenance & ecological auditor for a single world.
    Returns (audit_report_dict, loaded_world_data_bundle).
    """
    wid = world_paths.world_id
    nat = world_paths.native_dir
    cat = world_paths.catalogue_dir

    manifest = load_json_clean(nat / "module3_manifest.json", {}) if nat else {}
    ledger = load_json_clean(nat / "conservation_ledger.json", {}) if nat else {}
    snapshot = load_json_clean(nat / "ecosystem_snapshot.json", {}) if nat else {}
    player_slots_raw = load_json_clean(nat / "player_species_slots.json", {}) if nat else {}

    wildlife_rows = load_records_flexible(nat, "world_wildlife_registry") if nat else []
    flora_rows = load_records_flexible(nat, "stationary_flora_registry") if nat else []
    companion_rows = load_records_flexible(nat, "adoptable_companions_registry") if nat else []
    rnu_native = load_records_flexible(nat, "realm_non_unique_registry") if nat else []
    runq_native = load_records_flexible(nat, "unique_entities_registry") if nat else []
    trophic_edges = load_csv_clean(nat / "trophic_lineage_edges.csv") if nat else []
    migration_events = load_csv_clean(nat / "migration_events.csv") if nat else []

    species_rows = load_csv_clean(cat / "species_registry.csv") if cat else []
    creature_rows = load_csv_clean(cat / "world_creatures_registry.csv") if cat else []
    rnu_cat = load_records_flexible(cat, "realm_non_unique_creatures_registry") if cat else []
    runq_cat = load_records_flexible(cat, "unique_entities_registry") if cat else []

    # Merge realm_non_unique (preferring richer record, keyed by entity_id)
    rnu_map: Dict[str, Dict[str, Any]] = {}
    for r in rnu_native + rnu_cat:
        eid = r.get("entity_id") or r.get("unique_id")
        if eid:
            rnu_map.setdefault(eid, {}).update({k: v for k, v in r.items() if v not in ("", None)})

    # Merge realm_unique (preferring richer record, keyed by unique_id)
    runq_map: Dict[str, Dict[str, Any]] = {}
    for r in runq_native + runq_cat:
        uid = r.get("unique_id") or r.get("entity_id")
        if uid:
            runq_map.setdefault(uid, {}).update({k: v for k, v in r.items() if v not in ("", None)})

    # Module 1 & Module 2 optional/upstream context
    m1_state = load_json_clean(world_paths.module1_dir / "world_state.json", {}) if world_paths.module1_dir else {}
    m1_biomes = load_csv_clean(world_paths.module1_dir / "biomes_summary.csv") if world_paths.module1_dir else []
    m1_pockets = load_csv_clean(world_paths.module1_dir / "unique_pockets.csv") if world_paths.module1_dir else []

    m2_pair = load_json_clean(world_paths.module2_dir / "world_realm_pair.json", {}) if world_paths.module2_dir else {}
    m2_chem = load_csv_clean(world_paths.module2_dir / "biome_chemistries.csv") if world_paths.module2_dir else []
    m2_solvents = load_csv_clean(world_paths.module2_dir / "unique_solvent_registry.csv") if world_paths.module2_dir else []

    # Index Module 2 solvents by (solvent_id) and (pocket_id)
    solvent_by_id: Dict[str, Dict[str, Any]] = {}
    solvent_by_pocket: Dict[str, Dict[str, Any]] = {}
    for s in m2_solvents:
        if s.get("solvent_id"):
            solvent_by_id[s["solvent_id"]] = s
        if s.get("pocket_id"):
            solvent_by_pocket[s["pocket_id"]] = s

    # Provenance & Sterile Checks
    m0_mode = manifest.get("module0_mode") or ledger.get("module0_mode") or world_summary.get("module0_mode", "UNKNOWN")
    m0_fallback = bool(manifest.get("module0_is_fallback", False))
    viability = world_summary.get("world_viability") or m2_pair.get("world_viability") or ("STERILE_WORLD" if wid == "nyx_sterile" else "VIABLE_LIFE")
    bias_mode = world_summary.get("bias_mode") or ("EARTH_STRICT" if wid == "earth_prime" else ("UNBIASED_ALIEN" if wid in {"cryogenic_silane", "nyx_sterile"} else "RELATABLE_ALIEN"))
    maturity_reason = (world_summary.get("maturity_status") or {}).get("reason", "")
    is_sterile = (viability == "STERILE_WORLD") or (maturity_reason == "STERILE_PASSTHROUGH_GATE")

    anomalies: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if not m0_ctx.loaded_from_disk:
        warnings.append("Module 0 directory not found in input; using embedded 0E fallback constants.")
    if m0_mode == "INJECTED_TEST_SNAPSHOT":
        warnings.append("Upstream Module 3A ran with module0_mode=INJECTED_TEST_SNAPSHOT (require_live_module0=False).")
    if not world_paths.module2_dir:
        warnings.append("Module 2 directory not found for world; relying on embedded mini_biome_spec in unique_entities_registry.")

    # Conservation Ledger Audit
    ledger_audit = ledger.get("audit") or snapshot.get("conservation_audit") or {}
    conserved = bool(ledger_audit.get("conserved", False))
    max_mass_res = float(ledger_audit.get("max_mass_residual", 0.0) or 0.0)
    max_energy_res = float(ledger_audit.get("max_energy_residual", 0.0) or 0.0)
    if not conserved and not is_sterile:
        anomalies.append({"code": "CONSERVATION_FAILED", "severity": "HIGH", "detail": ledger_audit})

    # Organ Consolidation & Beauty Floor Audit across species_registry
    organ_violations = 0
    beauty_floor_failures = 0
    grace_scores: List[float] = []
    trophic_guilds_present = set()
    species_by_lineage: Dict[str, Dict[str, Any]] = {}

    for sp in species_rows:
        lid = sp.get("lineage_id", "")
        species_by_lineage[lid] = sp
        trophic_guilds_present.add(sp.get("trophic_guild", ""))
        organs = safe_json_loads(sp.get("organs"), [])
        if isinstance(organs, list) and len(organs) > 24:
            organ_violations += 1
            anomalies.append({"code": "ORGAN_LIMIT_EXCEEDED", "severity": "MEDIUM", "entity_uid": lid, "organ_count": len(organs)})
        meets_bf = parse_bool(sp.get("meets_beauty_floor"), True)
        if not meets_bf:
            beauty_floor_failures += 1
        try:
            grace_scores.append(float(sp.get("grace_posture_score", 0.0)))
        except Exception:
            pass

    # Trophic completeness check
    missing_guilds: List[str] = []
    if not is_sterile:
        if "PRIMARY_PRODUCER" not in trophic_guilds_present and not any(f.get("trophic_guild") == "PRIMARY_PRODUCER" for f in flora_rows):
            missing_guilds.append("PRIMARY_PRODUCER")
        if "DECOMPOSER" not in trophic_guilds_present and not any(f.get("trophic_guild") == "DECOMPOSER" for f in flora_rows):
            missing_guilds.append("DECOMPOSER")
        if not any("CONSUMER" in g or "PREDATOR" in g for g in trophic_guilds_present):
            missing_guilds.append("CONSUMER_OR_PREDATOR")
        if missing_guilds:
            anomalies.append({"code": "TROPHIC_INCOMPLETE", "severity": "HIGH", "missing_guilds": missing_guilds})
    else:
        # Sterile passthrough check: physical life must be 0
        if len(species_rows) > 0 or len(creature_rows) > 0 or len(flora_rows) > 0:
            anomalies.append({
                "code": "STERILE_PASSTHROUGH_VIOLATION",
                "severity": "CRITICAL",
                "detail": f"Sterile world {wid} contains physical life records.",
            })

    # Join-integrity check: creature source_lineage_id -> species_registry
    missing_lineage_refs = 0
    for cr in creature_rows:
        slid = cr.get("source_lineage_id", "")
        if slid and slid not in species_by_lineage:
            missing_lineage_refs += 1
    if missing_lineage_refs > 0:
        anomalies.append({"code": "MISSING_SOURCE_LINEAGE_REF", "severity": "MEDIUM", "count": missing_lineage_refs})

    # Check Unique Solvent join integrity
    missing_recipe_links = 0
    for uid, urec in runq_map.items():
        sid = urec.get("solvent_id", "")
        pid = urec.get("pocket_id", "")
        mini = safe_json_loads(urec.get("mini_biome_spec"), {})
        if not mini and sid not in solvent_by_id and pid not in solvent_by_pocket:
            missing_recipe_links += 1
    if missing_recipe_links > 0:
        anomalies.append({"code": "MISSING_UNIQUE_SOLVENT_SPEC", "severity": "MEDIUM", "count": missing_recipe_links})

    audit_report = {
        "world_id": wid,
        "server_id": world_paths.server_id,
        "world_viability": viability,
        "bias_mode": bias_mode,
        "is_sterile_passthrough": is_sterile,
        "module0_loaded_from_disk": m0_ctx.loaded_from_disk,
        "module0_mode": m0_mode,
        "module0_is_fallback": m0_fallback,
        "module1_attached": bool(world_paths.module1_dir),
        "module2_attached": bool(world_paths.module2_dir),
        "conservation": {
            "conserved": conserved,
            "max_mass_residual": max_mass_res,
            "max_energy_residual": max_energy_res,
        },
        "ecological_integrity": {
            "trophic_guilds_present": sorted(g for g in trophic_guilds_present if g),
            "missing_guilds": missing_guilds,
            "organ_limit_max": 24,
            "organ_limit_violations": organ_violations,
            "beauty_floor_failures": beauty_floor_failures,
            "avg_grace_posture_score": round(sum(grace_scores) / len(grace_scores), 4) if grace_scores else None,
            "trophic_edge_count": len(trophic_edges),
            "migration_event_count": len(migration_events),
        },
        "entity_counts": {
            "evolved_lineages": len(species_rows),
            "world_creatures": len(creature_rows),
            "world_wildlife_cohorts": len(wildlife_rows),
            "stationary_flora": len(flora_rows),
            "adoptable_companions": len(companion_rows),
            "player_species_slots": len(player_slots_raw.get("slots", [])) if isinstance(player_slots_raw, dict) else 0,
            "realm_non_unique": len(rnu_map),
            "realm_unique": len(runq_map),
        },
        "warnings": warnings,
        "anomalies": anomalies,
        "audit_passed": len([a for a in anomalies if a.get("severity") in {"HIGH", "CRITICAL"}]) == 0,
    }

    bundle = {
        "manifest": manifest,
        "snapshot": snapshot,
        "species_rows": species_rows,
        "species_by_lineage": species_by_lineage,
        "creature_rows": creature_rows,
        "wildlife_rows": wildlife_rows,
        "flora_rows": flora_rows,
        "companion_rows": companion_rows,
        "player_slots": player_slots_raw.get("slots", []) if isinstance(player_slots_raw, dict) else [],
        "realm_non_unique": list(rnu_map.values()),
        "realm_unique": list(runq_map.values()),
        "trophic_edges": trophic_edges,
        "migration_events": migration_events,
        "m1_state": m1_state,
        "m1_biomes": {b.get("biome_id", ""): b for b in m1_biomes if b.get("biome_id")},
        "m1_pockets": {p.get("pocket_id", ""): p for p in m1_pockets if p.get("pocket_id")},
        "m2_pair": m2_pair,
        "m2_chem": {c.get("biome_id", ""): c for c in m2_chem if c.get("biome_id")},
        "solvent_by_id": solvent_by_id,
        "solvent_by_pocket": solvent_by_pocket,
        "env_biomes": {b.get("biome_id", ""): b for b in snapshot.get("environmental_biomes", []) if isinstance(b, dict)},
        "bias_mode": bias_mode,
        "is_sterile": is_sterile,
    }
    return audit_report, bundle


# ============================================================================
# Consolidated component: storage.py
# ============================================================================

import hashlib
import json
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCIENTIFIC_MODIFIERS = [
    # Latin/Greek epithets (species epithets)
    "abyssalis", "borealis", "australis", "silicens", "boranis", "sulfuris",
    "cryonis", "pelagicus", "montanus", "gelidus", "ferricus", "littoralis",
    "velox", "tectus", "luminis", "altus", "profundus", "vagus",
    "viridis", "caeruleus", "aetheris", "lapideus", "fluens", "rigidus",
    "crystallinus", "resonans", "tenuis", "obscurus", "radiatus", "flexilis",
    "compactus", "serpens", "volatilis", "nivalis", "ignis", "umbrosus",
    "lucidus", "tenebrae", "marinus", "terrestris", "aerialis", "fossilis",
    "spinatus", "plumosus", "glacialis", "vaporus", "harmonicus", "symbioticus",
    "polymorphus", "reticulatus", "filamentus", "orbicularis", "angularis",
    "striatus", "punctatus", "ventosus", "aquosus", "siliceus", "carbonicus",
    "nitrogenus", "phosphorus", "mercurialis", "argentus", "aureus", "ferreus",
]

GENUS_PREFIXES = [
    "Neo", "Para", "Bathy", "Proto", "Aero", "Litho", "Crypto", "Xeno",
    "Hyper", "Hypo", "Meta", "Ortho", "Pseudo", "Epi", "Endo", "Exo",
    "Micro", "Macro", "Tetra", "Hexa", "Poly", "Mono", "Di", "Tri",
]

COMMON_ADJECTIVES = [
    "Deep", "Crested", "Pale", "Ashen", "Tidal", "Ridged", "Glass", "Amber",
    "Frost", "Vault", "Dusk", "Drift", "Spire", "Basin", "Cinder", "Gilded",
    "Silt", "Veiled", "Banded", "Hollow", "Spined", "Plumed", "Mire", "Peak",
    "Mist", "Shard", "Ember", "Brine", "Lumen", "Shadow", "Coral", "Basalt",
    "Vapor", "Crystal", "Moss", "Iron", "Copper", "Silver", "Obsidian", "Jade",
    "Storm", "Quiet", "Wild", "Still", "Bright", "Dim", "Swift", "Slow",
    "Ancient", "Young", "Tall", "Low", "Wide", "Narrow", "Sharp", "Soft",
]

GAME_EPITHETS = [
    "Warden", "Sovereign", "Shade", "Valkyr", "Herald", "Sentinel", "Phantom",
    "Strider", "Weaver", "Stalker", "Golem", "Aegis", "Whisper", "Spark",
    "Keeper", "Runner", "Dancer", "Binder", "Caller", "Watcher", "Breaker",
    "Shaper", "Walker", "Flyer", "Diver", "Climber", "Singer", "Hunter",
]


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").strip().lower()).strip()


class StateStore:
    """
    Crash-safe SQLite checkpoint store + dual collision-free name registry +
    persistent Lore Canon ledger for non-contradicting continuity across batches/sessions.
    """

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self._init_tables()

    def _init_tables(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS completed_entities (
                entity_uid TEXT PRIMARY KEY,
                world_id TEXT NOT NULL,
                entity_category TEXT NOT NULL,
                input_hash TEXT NOT NULL,
                result_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_comp_world_cat
                ON completed_entities(world_id, entity_category);

            CREATE TABLE IF NOT EXISTS name_registry (
                scope_key TEXT NOT NULL,
                name_type TEXT NOT NULL,
                norm_name TEXT NOT NULL,
                raw_name TEXT NOT NULL,
                entity_uid TEXT NOT NULL,
                PRIMARY KEY (scope_key, name_type, norm_name)
            );

            CREATE TABLE IF NOT EXISTS lore_canon (
                canon_key TEXT PRIMARY KEY,
                world_id TEXT NOT NULL,
                canon_type TEXT NOT NULL,   -- WORLD_FOUNDATION | BIOME | LINEAGE | ENTITY
                biome_id TEXT,
                source_lineage_id TEXT,
                scientific_common_name TEXT,
                scientific_binomial TEXT,
                game_display_name TEXT,
                canon_summary TEXT NOT NULL,
                facts_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_canon_world_biome
                ON lore_canon(world_id, biome_id, canon_type);
            CREATE INDEX IF NOT EXISTS idx_canon_lineage
                ON lore_canon(source_lineage_id);
            """
        )
        self.conn.commit()

    def is_completed(self, entity_uid: str, input_hash: str) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT input_hash, result_json FROM completed_entities WHERE entity_uid = ?",
            (entity_uid,),
        )
        row = cur.fetchone()
        if row and row[0] == input_hash:
            return json.loads(row[1])
        return None

    def _is_name_taken(self, scopes: List[str], name_type: str, candidate: str, entity_uid: str) -> bool:
        norm = _norm_name(candidate)
        if not norm:
            return True
        placeholders = ",".join("?" for _ in scopes)
        cur = self.conn.execute(
            f"SELECT entity_uid FROM name_registry WHERE scope_key IN ({placeholders}) AND name_type = ? AND norm_name = ?",
            (*scopes, name_type, norm),
        )
        return any(r[0] != entity_uid for r in cur.fetchall())

    def _disambiguate_phrase(self, scopes_check: List[str], name_type: str, raw: str, entity_uid: str, vocab: List[str]) -> Tuple[str, bool]:
        digest = hashlib.sha256(f"{name_type}::{entity_uid}".encode("utf-8")).hexdigest()
        seed_int = int(digest[:8], 16)
        cand = " ".join(raw.strip().split())
        if not self._is_name_taken(scopes_check, name_type, cand, entity_uid):
            return cand, False
        words = cand.split()
        base_tail = " ".join(words[-2:]) if len(words) >= 2 else cand
        for idx in range(len(vocab)):
            adj = vocab[(seed_int + idx) % len(vocab)]
            trial = f"{adj} {base_tail}"
            if len(trial.split()) > 4:
                trial = f"{adj} {words[-1]}"
            if not self._is_name_taken(scopes_check, name_type, trial, entity_uid):
                return trial, True
        return f"{base_tail} {digest[:4].upper()}", True

    def reserve_dual_names(
        self,
        *,
        entity_uid: str,
        world_id: str,
        entity_category: str,
        scientific_common_name: str,
        scientific_binomial: str,
        game_display_name: str,
        server_id: str = "",
    ) -> Tuple[str, str, str, bool]:
        """
        Atomically reserves collision-free scientific_common_name, scientific_binomial,
        and game_display_name. Enforces per-world uniqueness and server-wide uniqueness for Realm_Unique.
        """
        scopes = [f"WORLD::{world_id}"]
        if entity_category == "Realm_Unique":
            scopes.append(f"GLOBAL_UNIQUE::{server_id}")
        scopes_check = scopes if entity_category == "Realm_Unique" else scopes + [f"GLOBAL_UNIQUE::{server_id}"]

        final_sci, d1 = self._disambiguate_phrase(scopes_check, "SCI_COMMON", scientific_common_name, entity_uid, COMMON_ADJECTIVES)
        final_game, d2 = self._disambiguate_phrase(scopes_check, "GAME_DISPLAY", game_display_name, entity_uid, GAME_EPITHETS)

        digest = hashlib.sha256(entity_uid.encode("utf-8")).hexdigest()
        seed_int = int(digest[:8], 16)
        cand_bin = " ".join(scientific_binomial.strip().split())
        d3 = False
        if self._is_name_taken(scopes_check, "BINOMIAL", cand_bin, entity_uid):
            d3 = True
            genus = cand_bin.split()[0].capitalize() if cand_bin.split() else "Xenon"
            resolved_b = None
            for idx in range(len(SCIENTIFIC_MODIFIERS)):
                ep = SCIENTIFIC_MODIFIERS[(seed_int + idx) % len(SCIENTIFIC_MODIFIERS)]
                trial_b = f"{genus} {ep}"
                if not self._is_name_taken(scopes_check, "BINOMIAL", trial_b, entity_uid):
                    resolved_b = trial_b
                    break
            if resolved_b is None:
                # Last-resort: compound a clean Latin genus with prefix + epithet (never hex/digits)
                prefix = GENUS_PREFIXES[seed_int % len(GENUS_PREFIXES)]
                base_genus = genus if genus and genus[0].isalpha() else "Xenomorphus"
                compound_genus = f"{prefix}{base_genus.lower()}" if not base_genus.lower().startswith(prefix.lower()) else base_genus
                compound_genus = compound_genus[0].upper() + compound_genus[1:]
                ep2 = SCIENTIFIC_MODIFIERS[(seed_int // 7) % len(SCIENTIFIC_MODIFIERS)]
                trial_final = f"{compound_genus} {ep2}"
                if not self._is_name_taken(scopes_check, "BINOMIAL", trial_final, entity_uid):
                    resolved_b = trial_final
                else:
                    ep3 = SCIENTIFIC_MODIFIERS[(seed_int // 13 + 3) % len(SCIENTIFIC_MODIFIERS)]
                    resolved_b = f"{compound_genus} {ep3}"
            cand_bin = resolved_b

        for sc in scopes:
            for nt, val in (("SCI_COMMON", final_sci), ("BINOMIAL", cand_bin), ("GAME_DISPLAY", final_game)):
                self.conn.execute(
                    "INSERT OR REPLACE INTO name_registry(scope_key, name_type, norm_name, raw_name, entity_uid) VALUES (?, ?, ?, ?, ?)",
                    (sc, nt, _norm_name(val), val, entity_uid),
                )

        return final_sci, cand_bin, final_game, (d1 or d2 or d3)

    # ---- Lore Canon Continuity Ledger ----
    def upsert_canon(
        self,
        *,
        canon_key: str,
        world_id: str,
        canon_type: str,
        canon_summary: str,
        facts: Dict[str, Any],
        biome_id: str = "",
        source_lineage_id: str = "",
        scientific_common_name: str = "",
        scientific_binomial: str = "",
        game_display_name: str = "",
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO lore_canon
                (canon_key, world_id, canon_type, biome_id, source_lineage_id,
                 scientific_common_name, scientific_binomial, game_display_name,
                 canon_summary, facts_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    canon_key, world_id, canon_type, biome_id, source_lineage_id,
                    scientific_common_name, scientific_binomial, game_display_name,
                    canon_summary, json.dumps(facts, ensure_ascii=False), now,
                ),
            )

    def get_continuity_context(
        self,
        *,
        world_id: str,
        biome_id: str = "",
        source_lineage_id: str = "",
    ) -> Dict[str, Any]:
        """Pulls canonical facts from SQLite so new lore never contradicts earlier established lore."""
        out: Dict[str, Any] = {}

        # World foundation
        cur = self.conn.execute(
            "SELECT canon_summary, facts_json FROM lore_canon WHERE world_id = ? AND canon_type = 'WORLD_FOUNDATION' LIMIT 1",
            (world_id,),
        )
        wf = cur.fetchone()
        if wf:
            out["world_canon"] = wf[0]

        # Parent lineage canon (crucial for World_Creature, Adoptable_Companion, Player_Slot, Stationary_Flora)
        if source_lineage_id:
            cur = self.conn.execute(
                "SELECT scientific_common_name, scientific_binomial, game_display_name, canon_summary FROM lore_canon WHERE canon_type = 'LINEAGE' AND source_lineage_id = ? LIMIT 1",
                (source_lineage_id,),
            )
            pl = cur.fetchone()
            if pl:
                out["parent_lineage_canon"] = {
                    "scientific_common_name": pl[0],
                    "scientific_binomial": pl[1],
                    "game_display_name": pl[2],
                    "established_history": pl[3],
                }

        # Biome cohabitants already named (prevent repeating tropes & keep ecology coherent)
        if biome_id:
            cur = self.conn.execute(
                """
                SELECT game_display_name, scientific_binomial, canon_summary
                FROM lore_canon
                WHERE world_id = ? AND biome_id = ? AND canon_type IN ('LINEAGE', 'ENTITY')
                ORDER BY rowid DESC LIMIT 4
                """,
                (world_id, biome_id),
            )
            rows = cur.fetchall()
            if rows:
                out["recent_biome_canon"] = [
                    f"{r[0]} ({r[1]}): {r[2][:160]}" for r in rows
                ]

        return out

    def get_world_canon(self, world_id: str) -> List[Dict[str, Any]]:
        cur = self.conn.execute(
            """
            SELECT canon_key, canon_type, biome_id, source_lineage_id,
                   scientific_common_name, scientific_binomial, game_display_name,
                   canon_summary, facts_json, updated_at
            FROM lore_canon WHERE world_id = ? ORDER BY rowid ASC
            """,
            (world_id,),
        )
        return [
            {
                "canon_key": r[0], "canon_type": r[1], "biome_id": r[2], "source_lineage_id": r[3],
                "scientific_common_name": r[4], "scientific_binomial": r[5], "game_display_name": r[6],
                "canon_summary": r[7], "facts": json.loads(r[8]), "updated_at": r[9],
            }
            for r in cur.fetchall()
        ]

    def save_completed_batch(self, records: List[Dict[str, Any]]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            for rec in records:
                self.conn.execute(
                    """
                    INSERT OR REPLACE INTO completed_entities
                    (entity_uid, world_id, entity_category, input_hash, result_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec["entity_uid"],
                        rec["world_id"],
                        rec["entity_category"],
                        rec["input_hash"],
                        json.dumps(rec, ensure_ascii=False),
                        now,
                    ),
                )

    def get_world_records(self, world_id: str, entity_category: Optional[str] = None) -> List[Dict[str, Any]]:
        if entity_category:
            cur = self.conn.execute(
                "SELECT result_json FROM completed_entities WHERE world_id = ? AND entity_category = ? ORDER BY rowid ASC",
                (world_id, entity_category),
            )
        else:
            cur = self.conn.execute(
                "SELECT result_json FROM completed_entities WHERE world_id = ? ORDER BY rowid ASC",
                (world_id,),
            )
        return [json.loads(r[0]) for r in cur.fetchall()]

    def get_all_names(self) -> List[Dict[str, str]]:
        cur = self.conn.execute("SELECT scope_key, name_type, norm_name, raw_name, entity_uid FROM name_registry ORDER BY scope_key, name_type, norm_name")
        return [
            {"scope_key": r[0], "name_type": r[1], "norm_name": r[2], "raw_name": r[3], "entity_uid": r[4]}
            for r in cur.fetchall()
        ]

    def export_consistent_snapshot(self, dest_path: Path) -> Path:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_conn = sqlite3.connect(str(dest_path))
        try:
            self.conn.backup(dest_conn)
        finally:
            dest_conn.close()
        return dest_path

    def close(self) -> None:
        self.conn.close()


class GoogleDriveSync:
    """Single-user OAuth Google Drive client for step-by-step checkpoint & output syncing."""

    def __init__(self, token_path: Path, root_folder_id: str):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        self.token_path = Path(token_path)
        self.root_folder_id = root_folder_id.strip()
        self._folder_cache: Dict[Tuple[str, str], str] = {}

        creds = Credentials.from_authorized_user_file(str(self.token_path))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        self.service = build("drive", "v3", credentials=creds, cache_discovery=False)

    def _retry(self, fn):
        delay = 2.0
        for attempt in range(5):
            try:
                return fn()
            except Exception as e:
                if attempt == 4:
                    raise
                print(f"[gdrive] transient error ({e}), retrying in {delay:.1f}s...")
                time.sleep(delay)
                delay *= 2.0

    def ensure_subfolder(self, parent_id: str, name: str) -> str:
        key = (parent_id, name)
        if key in self._folder_cache:
            return self._folder_cache[key]
        q = f"name='{name}' and '{parent_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
        res = self._retry(lambda: self.service.files().list(q=q, fields="files(id,name)").execute())
        files = res.get("files", [])
        if files:
            fid = files[0]["id"]
        else:
            meta = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]}
            created = self._retry(lambda: self.service.files().create(body=meta, fields="id").execute())
            fid = created["id"]
        self._folder_cache[key] = fid
        return fid

    def ensure_nested_folder(self, parts: List[str]) -> str:
        curr = self.root_folder_id
        for p in parts:
            curr = self.ensure_subfolder(curr, p)
        return curr

    def find_file(self, folder_id: str, filename: str) -> Optional[str]:
        q = f"name='{filename}' and '{folder_id}' in parents and trashed=false"
        res = self._retry(lambda: self.service.files().list(q=q, fields="files(id,name)").execute())
        files = res.get("files", [])
        return files[0]["id"] if files else None

    def upload_file(self, local_path: Path, folder_parts: List[str], remote_name: Optional[str] = None) -> str:
        from googleapiclient.http import MediaFileUpload

        local_path = Path(local_path)
        name = remote_name or local_path.name
        folder_id = self.ensure_nested_folder(folder_parts)
        existing_id = self.find_file(folder_id, name)

        def _do():
            media = MediaFileUpload(str(local_path), resumable=True)
            if existing_id:
                return self.service.files().update(fileId=existing_id, media_body=media, fields="id").execute()
            return self.service.files().create(body={"name": name, "parents": [folder_id]}, media_body=media, fields="id").execute()

        return self._retry(_do)["id"]

    def download_file_if_exists(self, folder_parts: List[str], remote_name: str, local_dest: Path) -> bool:
        from googleapiclient.http import MediaIoBaseDownload

        curr = self.root_folder_id
        for p in folder_parts:
            q = f"name='{p}' and '{curr}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
            res = self._retry(lambda: self.service.files().list(q=q, fields="files(id)").execute())
            files = res.get("files", [])
            if not files:
                return False
            curr = files[0]["id"]
        file_id = self.find_file(curr, remote_name)
        if not file_id:
            return False

        local_dest = Path(local_dest)
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = local_dest.with_suffix(local_dest.suffix + ".tmp")

        def _dl():
            req = self.service.files().get_media(fileId=file_id)
            with tmp.open("wb") as fh:
                downloader = MediaIoBaseDownload(fh, req)
                done = False
                while not done:
                    _, done = downloader.next_chunk()

        self._retry(_dl)
        tmp.replace(local_dest)
        return True


# ============================================================================
# Consolidated component: llm_engine.py
# ============================================================================

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


SYSTEM_PROMPT = """You are Module 3B (Scientific Naturalist, World-Lore Historian, Game Ability Namer, Puzzle Designer & 0E Shrinkwrap Tagger).

OUTPUT FORMAT: Strict JSON object ONLY: {"items": [ ... ]} — zero text outside JSON.

FIELD RUBRIC (follow strictly for EVERY entity):
1. entity_uid: Copy EXACTLY from input.
2. Dual Entity Naming (NO underscores, NO IDs/hashes):
   - scientific_common_name: Grounded naturalist common name (2–4 words, Title Case, e.g., "Deep-Trench Boron Skimmer").
   - scientific_binomial: Valid Latin/Greek binomial "Genus species" (e.g., "Boronectes abyssalis"). Vary Genus roots creatively across entities; never reuse a genus already present in canon_continuity.recent_biome_canon.
   - game_display_name: Evocative in-world / gaming title faithful to chemistry & biome (2–4 words, Title Case, e.g., "Ammonia-Mist Wing"). Vary game-display prefixes; avoid repeating names listed in canon_continuity.recent_biome_canon.
   - game_title_epithet: Short mythic/ecological epithet (e.g., "The Trench Drifter", "Keeper of the Gel Seal").
3. Fact-Based Storytelling & Canon Continuity:
   - Check canon_continuity (world_canon, parent_lineage_canon, recent_biome_canon). NEVER contradict parent lineage traits, biome chemistry, solvent/polymer, or established cohabitants.
   - causal_biography: 2–4 accurate naturalist sentences explaining how this entity evolved/formed (citing lineage edges, migrations, solvent/polymer, survival instinct trigger, or pocket physics).
   - field_story_note: 2–3 vivid, immersive natural-history vignette sentences (how explorers/wildlife witness it behaving in its habitat or interacting with neighboring species—100% consistent with facts; ZERO invented powers).
4. Dual Ability Naming (ability_lore):
   - For EVERY ability in input.abilities_context (copy ability_id & primitive_id EXACTLY):
     * scientific_ability_name: Grounded biophysical/exotic name (e.g., "Convective Thermal Venting", "Crystal Matrix Bond-Lock").
     * game_ability_name: Punchy gaming-world ability name strictly faithful to the real primitive & backlash—do NOT invent unrelated fantasy spells like "Smite" or "Teleport" unless the primitive is actually radiant/spatial!
     * ability_description: 1–2 concise sentences stating trigger, physical/exotic effect, and biological backlash.
   - If abilities_context is empty, return [].
5. capture_clues: 3 to 5 progressive capture steps (habitat/phase window -> sensory/vulnerability counter via governing_stat_id & mechanic_type -> survival instinct surge & fatigue exploit -> containment). NEVER leak raw IDs or hashes.
6. backbone_analyzer_clues:
   - ONLY for entity_category == "Realm_Unique" (2–4 clues translating pocket_spec_clean: carrier element, catalysts, harmonic Hz, thermal/pressure window, pocket geometry, state primitive); otherwise []. NEVER leak recipe_hash or UNQ_ IDs.
7. companion_hints:
   - ONLY for entity_category == "Adoptable_Companion" (2–3 lines scaled to intelligence_score: >=0.45 tactical surge/vulnerability warnings, <0.45 sensory/gradient cues); otherwise [].
8. Shrinkwrap Tagging:
   - If shrinkwrap_scoring.shrinkwrap_eligible == false -> shrinkwrap_archetype_id=null, classification_confidence=0.0.
   - If true -> pick ONLY from ["Humanoid", "Quadruped_Mammal", "Avian", "Cetacean", "Arthropod"] guided by candidate_scores, with confidence 0.50–0.99 and concise rationale.
9. BOUNDARY RULE: NO main-storyline plots, quests, or factions (never mention Prime Transit Anomaly, Guardian Faction, First Contact, Realm Bleed Wars, or Kevlar Hegemony).

1-SHOT EXAMPLE:
{"items": [{"entity_uid": "EX_1", "scientific_common_name": "Trench Polar Skimmer", "scientific_binomial": "Vitrodrilus abyssalis", "game_display_name": "Abyssal Glassfin", "game_title_epithet": "The Pressure Dancer", "causal_biography": "Native to the deep trench basin, this polysaccharide swimmer diverged from benthic grazers through endosymbiotic uptake of elastic membrane traits. Adapted to continuous polar water, it triggers a fight surge under critical danger followed by brief metabolic fatigue.", "field_story_note": "Deep-trench observers recognize Glassfins by the faint refractive ripple left when they bank around thermal vents. Solitary outside spawning tides, they scatter juvenile spore-clouds whenever heavy predators cross their pressure lane.", "ability_lore": [{"ability_id": "EX_1::AB_1", "primitive_id": "KINETIC_BURST", "scientific_ability_name": "Elastic Hydrostatic Impulse", "game_ability_name": "Riptide Surge", "ability_description": "Triggered on predation engagement, compressing caudal membranes for a sudden kinetic lunge at the cost of post-surge stamina drain."}], "capture_clues": ["Track refractive wakes in the deep trench basin during continuous polar currents.", "Sync acoustic pulse timing using high perception to break its glide rhythm.", "Wait out its fight-surge burst before locking the containment tether during fatigue."], "backbone_analyzer_clues": [], "companion_hints": [], "shrinkwrap_archetype_id": "Cetacean", "classification_confidence": 0.89, "classification_rationale": "Bilateral aquatic swimmer with streamlined body and single appendage pair matches Cetacean."}]}"""


def _extract_json_block(text: str) -> str:
    s = text.strip()
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.DOTALL).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", s, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    first_brace = s.find("{")
    last_brace = s.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        return s[first_brace : last_brace + 1]
    return s


def _compact_item_context(ctx: Dict[str, Any]) -> Dict[str, Any]:
    ce = ctx.get("causal_evidence") or {}
    chem = ce.get("biome_chem") or {}
    clim = ce.get("m1_climate") or {}

    compact_ce = {
        "lineage_history": ce.get("lineage_history_summary", ""),
        "migrations": f"{ce.get('migration_count', 0)} events ({ce.get('migration_summary', 'none')})",
        "survival_instinct": ce.get("survival_instinct_summary", ""),
    }
    if isinstance(chem, dict) and chem:
        compact_ce["biome_environment"] = {
            k: chem.get(k)
            for k in ("habitat_medium_type", "dominant_cycle_mechanism", "temperature_K", "pressure_atm", "gravity_g", "top_polymer_id", "top_solvent_id")
            if chem.get(k) is not None
        }
    elif isinstance(clim, dict) and clim:
        compact_ce["biome_environment"] = {
            k: clim.get(k)
            for k in ("biome_archetype", "mean_temp_K", "pressure_atm", "hazard_level")
            if clim.get(k) is not None
        }

    out: Dict[str, Any] = {
        "entity_uid": ctx["entity_uid"],
        "world_id": ctx["world_id"],
        "entity_category": ctx["entity_category"],
        "biome_label": ctx.get("biome_label"),
        "polymer_id": ctx.get("polymer_id"),
        "solvent_label": ctx.get("solvent_label"),
        "phase_window": ctx.get("phase_window"),
        "trophic_guild": ctx.get("trophic_guild"),
        "locomotion_mode": ctx.get("locomotion_mode"),
        "structural_form": ctx.get("structural_form"),
        "abilities_context": ctx.get("abilities_context", []),
        "canon_continuity": ctx.get("canon_continuity", {}),
        "causal_evidence": compact_ce,
        "capture_chain_summary": ctx.get("capture_chain_summary", []),
        "shrinkwrap_scoring": ctx.get("shrinkwrap_scoring", {}),
    }
    for opt_k in (
        "creature_category", "creature_tier", "rarity", "morphology_summary",
        "pocket_spec_clean", "intelligence_score", "passive_domains",
        "realm_level", "primary_primitive_id", "primary_exotic_primitive_id",
    ):
        if ctx.get(opt_k) is not None:
            out[opt_k] = ctx[opt_k]
    return out


class DailyQuotaExhaustedError(RuntimeError):
    """Raised when Gemini API free daily/hard quota is exhausted so pipeline stops cleanly without DLQ fallback."""


class GeminiGenAIEngine:
    """Google GenAI API engine with free-tier RPM pacing, server-busy backoff, and clean daily-quota pause."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-3.1-flash-lite-preview",
        max_tokens: int = 8192,
        rpm_limit: float = 12.0,
    ):
        from google import genai
        from google.genai import types

        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when llm_backend='gemini'")
        self.client = genai.Client(api_key=api_key)
        self.types = types
        self.model_name = model_name
        self.resolved_repo_id = model_name
        self.max_tokens = max_tokens
        self.min_interval_s = (60.0 / rpm_limit) if rpm_limit > 0 else 0.0
        self._last_call_ts = 0.0
        self._use_response_schema = True
        print(f"[llm:gemini] Initialized model={self.model_name} | pacing={rpm_limit} RPM ({self.min_interval_s:.1f}s/req)")

    def _pace(self) -> None:
        if self.min_interval_s <= 0:
            return
        elapsed = time.monotonic() - self._last_call_ts
        if elapsed < self.min_interval_s:
            time.sleep(self.min_interval_s - elapsed)

    def _call_llm(self, user_prompt: str, temperature: float = 0.35) -> str:
        delay = 5.0
        for attempt in range(7):
            self._pace()
            try:
                cfg_kw: Dict[str, Any] = {
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": temperature,
                    "top_p": 0.9,
                    "response_mime_type": "application/json",
                    "max_output_tokens": self.max_tokens,
                }
                if self._use_response_schema:
                    cfg_kw["response_schema"] = BatchEnrichmentResponse

                self._last_call_ts = time.monotonic()
                resp = self.client.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=self.types.GenerateContentConfig(**cfg_kw),
                )
                return resp.text or ""
            except Exception as e:
                msg = str(e)
                low = msg.lower()
                if self._use_response_schema and ("schema" in low or "invalid_argument" in low):
                    print(f"[llm:gemini] response_schema rejected ({e}); falling back to JSON mime mode.")
                    self._use_response_schema = False
                    continue

                # Daily quota / zero limit -> stop cleanly so Drive saves progress for tomorrow
                if any(k in low for k in ("perday", "per_day", "daily", "limit: 0")):
                    raise DailyQuotaExhaustedError(f"Gemini daily/hard quota reached: {msg}") from e

                is_transient = any(k in low for k in ("429", "resource_exhausted", "503", "unavailable", "overloaded", "timeout", "deadline"))
                if not is_transient and attempt >= 2:
                    raise
                if attempt == 6:
                    if "429" in low or "resource_exhausted" in low:
                        raise DailyQuotaExhaustedError(f"Persistent 429 quota limit after retries: {msg}") from e
                    raise

                # Honor server-suggested retry delay if present
                m_retry = re.search(r"retry\s*(?:in|after)?\s*([0-9]+(?:\.[0-9]+)?)\s*s", low)
                wait_s = float(m_retry.group(1)) + 1.5 if m_retry else delay
                wait_s = min(90.0, max(3.0, wait_s))
                print(f"[llm:gemini] Rate limit / server busy (attempt {attempt+1}/7): waiting {wait_s:.1f}s...")
                time.sleep(wait_s)
                delay = min(90.0, delay * 1.8)
        raise RuntimeError("Unreachable")

    def enrich_batch(self, items_ctx: List[Dict[str, Any]]) -> List[EntityLLMEnrichment]:
        compact = [_compact_item_context(c) for c in items_ctx]
        user_prompt = (
            f"Enrich all {len(compact)} entities below. Return JSON {{\"items\": [...]}} strictly grounded in the facts & canon_continuity:\n"
            f"{json.dumps(compact, ensure_ascii=False)}"
        )
        raw = self._call_llm(user_prompt)
        parsed = BatchEnrichmentResponse.model_validate_json(_extract_json_block(raw))
        return parsed.items

    def repair_single(self, item_ctx: Dict[str, Any], error_msg: str) -> EntityLLMEnrichment:
        compact = _compact_item_context(item_ctx)
        prompt = (
            f"Repair JSON for this single entity. Previous validation error: {error_msg}\n"
            "Return STRICT JSON {\"items\": [{...}]} with NO leaked IDs or hashes:\n"
            f"{json.dumps(compact, ensure_ascii=False)}"
        )
        raw = self._call_llm(prompt, temperature=0.2)
        parsed = BatchEnrichmentResponse.model_validate_json(_extract_json_block(raw))
        if not parsed.items:
            raise ValueError("Empty items array in repair response")
        return parsed.items[0]






















































































class MockDeterministicLLMEngine:
    """Offline CPU deterministic generator (--no-llm) for tests & fast local dry runs."""

    ROOTS_GENUS = [
        "Bathynectes", "Cryonema", "Boroniscus", "Silicorhabdus", "Thalassodon",
        "Aerosiphon", "Lithovora", "Mycelorhis", "Sulfuraster", "Pelagoceras",
        "Piezomorphus", "Xenoplax", "Geothallus", "Pyrochelys", "Ferronectes",
    ]
    ROOTS_SPECIES = [
        "profundis", "canopiensis", "littoralis", "montanus", "nivalis",
        "tectonica", "resonans", "elastica", "chitinosa", "pelagica",
        "crystallina", "aerostatica", "ferrica", "symbiotica", "halophila",
    ]
    SCI_NOUNS = ["Strider", "Drifter", "Skimmer", "Mat", "Grazer", "Weft", "Siphon", "Crawler", "Glider", "Raptor"]
    SCI_QUALS = ["Trench", "Ridge", "Canopy", "Basin", "Coast", "Alpine", "Gel", "Ferro", "Vapor", "Lattice"]
    GAME_TITLES = ["Skylark", "Glassfin", "Cinderwing", "Tidebinder", "Frostweaver", "Veilrunner", "Duskstalker", "Crystalback"]

    def enrich_batch(self, items_ctx: List[Dict[str, Any]]) -> List[EntityLLMEnrichment]:
        return [self.generate_one(ctx) for ctx in items_ctx]

    def repair_single(self, item_ctx: Dict[str, Any], error_msg: str) -> EntityLLMEnrichment:
        return self.generate_one(item_ctx)

    def generate_one(self, ctx: Dict[str, Any]) -> EntityLLMEnrichment:
        uid = ctx["entity_uid"]
        h = int(hashlib.sha256(uid.encode("utf-8")).hexdigest()[:12], 16)
        cat = ctx["entity_category"]
        biome_clean = (ctx.get("biome_label") or ctx.get("world_id") or "native").replace("_", " ").title()
        polymer = (ctx.get("polymer_id") or "exotic").replace("_", " ").lower()
        solvent = ctx.get("solvent_label") or "ambient fluid"
        loco = (ctx.get("locomotion_mode") or "sessile").replace("_", " ").lower()
        guild = (ctx.get("trophic_guild") or "realm").replace("_", " ").lower()

        tag_syll = chr(65 + (h >> 10) % 26) + chr(97 + (h >> 15) % 20) + str((h >> 20) % 90 + 10)
        sci_common = f"{self.SCI_QUALS[h % len(self.SCI_QUALS)]} {tag_syll} {self.SCI_NOUNS[(h >> 5) % len(self.SCI_NOUNS)]}"
        game_name = f"{self.SCI_QUALS[(h >> 3) % len(self.SCI_QUALS)]}-{self.GAME_TITLES[(h >> 8) % len(self.GAME_TITLES)]} {tag_syll}"
        epithet = f"The {biome_clean} {self.SCI_NOUNS[(h >> 5) % len(self.SCI_NOUNS)]}"
        binomial = f"{self.ROOTS_GENUS[h % len(self.ROOTS_GENUS)]} {self.ROOTS_SPECIES[(h >> 7) % len(self.ROOTS_SPECIES)]}"

        causes = ctx.get("causal_evidence", {})
        mig_count = causes.get("migration_count", 0)
        edge_summary = causes.get("lineage_history_summary") or f"evolved as a {guild} using {polymer} structural polymers in {solvent}"
        instinct = causes.get("survival_instinct_summary") or "regulated metabolic conservation under environmental stress"
        parent_canon = (ctx.get("canon_continuity") or {}).get("parent_lineage_canon")
        parent_note = f" Descending from {parent_canon['game_display_name']} ({parent_canon['scientific_binomial']}), it" if parent_canon else " It"

        bio = (
            f"Endemic to the {biome_clean} zone of {ctx['world_id'].replace('_', ' ')}, this {cat.replace('_', ' ').lower()} "
            f"{edge_summary}.{parent_note} is adapted for {loco} activity with {mig_count} recorded dispersal events, "
            f"responding to critical threats via {instinct}."
        )
        story = (
            f"Field surveys in {biome_clean} trace {game_name} through shifting {solvent} currents during its {ctx.get('phase_window', 'ambient')} window. "
            f"Local organisms react rapidly when its {instinct} engages."
        )

        ab_lore: List[AbilityLoreItem] = []
        for ab in (ctx.get("abilities_context") or [])[:6]:
            prim = str(ab.get("primitive_id") or "RESONANCE")
            prim_title = prim.replace("_", " ").title()
            trig = str(ab.get("trigger") or "threat").replace("_", " ").lower()
            back = str(ab.get("backlash") or "stamina drain").replace("_", " ").lower()
            ab_lore.append(AbilityLoreItem(
                ability_id=ab["ability_id"],
                primitive_id=prim,
                scientific_ability_name=f"{prim_title} Modulation",
                game_ability_name=f"{prim_title} Surge",
                ability_description=f"Activates on {trig} to project {prim_title.lower()} force, incurring {back}.",
            ))

        chain = ctx.get("capture_chain_summary") or []
        clues = [f"Step 1 (Habitat): Locate specimens in {biome_clean} during the {ctx.get('phase_window', 'ambient')} cycle window."]
        if chain:
            for idx, step in enumerate(chain[:3], start=2):
                clues.append(
                    f"Step {idx} ({step.get('mechanic_type', 'OBSERVE')}): Exploit {step.get('vulnerability_axis', 'sensory')} vulnerability "
                    f"via {step.get('governing_stat_id', 'perception')} calibration against {step.get('ambient_hazard', 'local')} interference."
                )
        else:
            clues.append(f"Step 2 (Approach): Dampen acoustic and chemical disturbance across the {solvent} boundary.")
            clues.append(f"Step 3 (Counter): Wait out post-stress fatigue following {instinct} before applying containment.")
        if len(clues) < 3:
            clues.append("Step 3 (Containment): Stabilize tether tension once metabolic surge subsides.")

        backbone_clues: List[str] = []
        if cat == "Realm_Unique":
            spec = ctx.get("pocket_spec_clean") or {}
            carrier = spec.get("base_carrier_element", "oxygen")
            cats = ", ".join(spec.get("trace_catalysts", ["carbon"]))
            freq = spec.get("harmonic_freq_hz", 400.0)
            tw = spec.get("thermal_window_K", [270, 310])
            pw = spec.get("pressure_window_atm", [1.0, 2.0])
            geom = (spec.get("habitat_geometry_hint") or "shielded pocket").replace("_", " ").lower()
            state_p = (spec.get("state_primitive_id") or "compound gel").replace("_", " ").lower()
            backbone_clues = [
                f"Carrier Signature: Analyzer detects a {carrier}-anchored {state_p} matrix stabilized by trace {cats}.",
                f"Harmonic Lock: Tune resonator near {float(freq):.1f} Hz inside the {geom} chamber.",
                f"Phase Window: Maintain thermal envelope {tw[0]}–{tw[1]} K and pressure {pw[0]}–{pw[1]} atm.",
            ]

        comp_hints: List[str] = []
        if cat == "Adoptable_Companion":
            intel = float(ctx.get("intelligence_score", 0.25))
            if intel >= 0.45:
                comp_hints = [
                    f"High-Cognition Guidance: Tracks {biome_clean} resource gradients and warns prior to predator surges.",
                    f"Tactical Aid: Highlights {solvent}-coupled vulnerability windows during multi-step capture attempts.",
                ]
            else:
                comp_hints = [
                    f"Field Instinct: Detects stable micro-habitats within {biome_clean} using {polymer} sensory receptors.",
                    "Passive Support: Assists stamina recovery between foraging encounters.",
                ]

        sw = ctx.get("shrinkwrap_scoring", {})
        sw_elig = bool(sw.get("shrinkwrap_eligible", False))
        arch = sw.get("recommended_archetype") if sw_elig else None
        cand_scores = sw.get("candidate_scores") or {}
        conf = float(cand_scores.get(arch, 0.0)) if arch else 0.0

        return EntityLLMEnrichment(
            entity_uid=uid,
            scientific_common_name=sci_common,
            scientific_binomial=binomial,
            game_display_name=game_name,
            game_title_epithet=epithet,
            causal_biography=bio,
            field_story_note=story,
            ability_lore=ab_lore,
            capture_clues=clues[:5],
            backbone_analyzer_clues=backbone_clues,
            companion_hints=comp_hints,
            shrinkwrap_archetype_id=arch,
            classification_confidence=round(min(0.99, max(0.55, conf + 0.35)) if sw_elig else 0.0, 3),
            classification_rationale=sw.get("eligibility_reason", "Deterministic 0E scoring."),
        )


# ============================================================================
# Consolidated component: pipeline.py
# ============================================================================

import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from tqdm import tqdm









def _stable_hash(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return f"v3b2::{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]}"


def _clean_biome_label(biome_id: str) -> str:
    if not biome_id:
        return "ambient habitat"
    parts = biome_id.split("_")
    for idx, p in enumerate(parts):
        if len(p) == 3 and p.startswith("b") and p[1:].isdigit():
            return " ".join(parts[idx + 1 :])
    return biome_id.replace("_", " ")


def _extract_abilities_context(raw_graphs: Any, fallback_primitives: Optional[List[str]] = None, uid_prefix: str = "") -> List[Dict[str, Any]]:
    graphs = safe_json_loads(raw_graphs, [])
    out: List[Dict[str, Any]] = []
    seen_prims = set()
    if isinstance(graphs, list):
        for idx, g in enumerate(graphs[:6]):
            if isinstance(g, dict) and g.get("primitive_id"):
                prim = str(g["primitive_id"])
                seen_prims.add(prim)
                backlash = g.get("biological_backlash") or {}
                out.append({
                    "ability_id": str(g.get("ability_id") or f"{uid_prefix}::AB_{idx}_{prim}"),
                    "primitive_id": prim,
                    "domain": g.get("ability_domain", "PHYSICAL"),
                    "trigger": g.get("trigger", "ON_ENGAGE"),
                    "matter_state_target": g.get("matter_state_target", "ALL"),
                    "backlash": backlash.get("backlash_type", "STAMINA_DRAIN") if isinstance(backlash, dict) else "NONE",
                })
    for idx, prim in enumerate(fallback_primitives or []):
        p = str(prim).strip()
        if p and p not in seen_prims:
            seen_prims.add(p)
            out.append({
                "ability_id": f"{uid_prefix}::PRIM_{p}",
                "primitive_id": p,
                "domain": "EXOTIC_REALM",
                "trigger": "ON_RESONANCE",
                "matter_state_target": "COMPOUND",
                "backlash": "ENTROPY_DRAIN",
            })
    return out[:6]


def _summarize_lineage_edges(lineage_id: str, edges: List[Dict[str, str]]) -> str:
    if not lineage_id or not edges:
        return ""
    init_modes, target_modes = [], []
    for e in edges:
        if e.get("initiator_id") == lineage_id:
            init_modes.append(f"{e.get('interaction_mode', '')} ({e.get('inherited_node_or_ability', '')})")
        elif e.get("target_id") == lineage_id:
            target_modes.append(f"{e.get('interaction_mode', '')} ({e.get('outcome', '')})")
    parts = []
    if target_modes:
        parts.append("emerged/shaped via " + ", ".join(sorted(set(target_modes))[:3]))
    if init_modes:
        parts.append("exhibited " + ", ".join(sorted(set(init_modes))[:3]))
    return "; ".join(parts)


def _summarize_migrations(lineage_id: str, migrations: List[Dict[str, str]]) -> Tuple[int, str]:
    rel = [m for m in migrations if m.get("lineage_id") == lineage_id]
    if not rel:
        return 0, "no cross-biome migration recorded"
    outcomes = [f"{_clean_biome_label(m.get('from_biome_id',''))}->{_clean_biome_label(m.get('to_biome_id',''))}:{m.get('outcome','')}" for m in rel[:3]]
    return len(rel), "; ".join(outcomes)


def _build_capture_summary(raw_chain: Any) -> List[Dict[str, Any]]:
    chain = safe_json_loads(raw_chain, [])
    if not isinstance(chain, list):
        return []
    out = []
    for s in chain[:5]:
        if isinstance(s, dict):
            sp = s.get("scaled_params") or {}
            out.append({
                "step_index": s.get("step_index"),
                "vulnerability_axis": s.get("vulnerability_axis"),
                "mechanic_type": sp.get("mechanic_type") or s.get("minigame_template_id"),
                "governing_stat_id": sp.get("governing_stat_id"),
                "ambient_hazard": (s.get("ambient_hazard") or "").replace("_", " ").lower(),
            })
    return out


def _sanitize_enrichment(
    enr: EntityLLMEnrichment,
    sw_scoring: Dict[str, Any],
    forbidden_tokens: List[str],
) -> Tuple[EntityLLMEnrichment, List[str]]:
    issues: List[str] = []
    elig = bool(sw_scoring.get("shrinkwrap_eligible", False))
    if not elig:
        enr.shrinkwrap_archetype_id = None
        enr.classification_confidence = 0.0
    elif enr.shrinkwrap_archetype_id not in HERO_ARCHETYPES:
        enr.shrinkwrap_archetype_id = sw_scoring.get("recommended_archetype")

    ab_text = " ".join(f"{a.scientific_ability_name} {a.game_ability_name} {a.ability_description}" for a in enr.ability_lore)
    text_blob = " ".join([
        enr.scientific_common_name,
        enr.scientific_binomial,
        enr.game_display_name,
        enr.game_title_epithet,
        enr.causal_biography,
        enr.field_story_note,
        ab_text,
        *enr.capture_clues,
        *enr.backbone_analyzer_clues,
        *enr.companion_hints,
    ])
    issues.extend(check_no_internal_leaks(text_blob, forbidden_tokens))
    return enr, issues


def _seed_world_canon(world_id: str, bundle: Dict[str, Any], audit_report: Dict[str, Any], store: StateStore) -> None:
    """Seeds planetary & biome foundation canon in SQLite before any creature lore is generated."""
    m2_pair = bundle.get("m2_pair") or {}
    em = m2_pair.get("emergent_params") or {}
    polymers = ", ".join(em.get("distinct_polymers", [])) or "exotic polymers"
    solvents = ", ".join(em.get("distinct_solvents", [])) or "ambient solvents"
    if audit_report["is_sterile_passthrough"]:
        wf_summary = f"{world_id} is a sterile world (STERILE_PASSTHROUGH_GATE) devoid of physical biology, hosting only phase-locked realm phenomena."
    else:
        wf_summary = f"{world_id} ({bundle['bias_mode']}) sustains life built on {polymers} in {solvents} across {len(bundle['env_biomes'])} biomes."
    store.upsert_canon(
        canon_key=f"WORLD::{world_id}",
        world_id=world_id,
        canon_type="WORLD_FOUNDATION",
        canon_summary=wf_summary,
        facts={"bias_mode": bundle["bias_mode"], "sterile": audit_report["is_sterile_passthrough"], "polymers": polymers, "solvents": solvents},
    )


def build_world_tasks(
    world_id: str,
    server_id: str,
    bundle: Dict[str, Any],
    max_per_cat: Optional[int] = None,
) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    bias_mode = bundle["bias_mode"]
    edges = bundle["trophic_edges"]
    migrations = bundle["migration_events"]
    species_by_lin = bundle["species_by_lineage"]
    env_biomes = bundle["env_biomes"]
    m1_biomes = bundle["m1_biomes"]
    m2_chem = bundle["m2_chem"]
    solvent_by_id = bundle["solvent_by_id"]
    solvent_by_pocket = bundle["solvent_by_pocket"]

    snap = bundle.get("snapshot") or {}
    snap_rnu = {r.get("entity_id"): r for r in snap.get("realm_non_unique_entities", []) if isinstance(r, dict) and r.get("entity_id")}
    snap_runq = {r.get("unique_id"): r for r in snap.get("realm_unique_entities", []) if isinstance(r, dict) and r.get("unique_id")}

    def _add_limit(lst: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return lst[:max_per_cat] if max_per_cat else lst

    # 1. Evolved Lineages
    for sp in _add_limit(bundle["species_rows"]):
        lid = sp["lineage_id"]
        bid = sp.get("origin_biome_id", "")
        bp = safe_json_loads(sp.get("body_plan_3d"), {})
        sw_pull = float(sp["effective_shrinkwrap_pull"]) if sp.get("effective_shrinkwrap_pull") else None
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Evolved_Lineage", bias_mode=bias_mode,
            structural_form=sp.get("structural_form", ""), locomotion_mode=sp.get("locomotion_mode", ""),
            symmetry_hint=sp.get("symmetry_hint", ""), body_plan_3d=bp, effective_shrinkwrap_pull=sw_pull,
            tech_capable_flag=parse_bool(sp.get("tech_capable_flag")),
            human_targeted_mechanisms=safe_json_loads(sp.get("human_targeted_mechanisms"), []),
        )
        instinct = safe_json_loads(sp.get("survival_instinct"), {})
        inst_str = f"{instinct.get('mode', 'CONSERVATION')} on {instinct.get('trigger', 'stress')}" if isinstance(instinct, dict) and instinct else "sessile tolerance"
        mig_cnt, mig_desc = _summarize_migrations(lid, migrations)
        tasks.append({
            "entity_uid": lid, "world_id": world_id, "server_id": server_id,
            "entity_category": "Evolved_Lineage", "source_lineage_id": lid,
            "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "polymer_id": sp.get("polymer_id", ""), "solvent_label": sp.get("solvent_id", ""),
            "phase_window": sp.get("phase_window", "CONTINUOUS"), "trophic_guild": sp.get("trophic_guild", ""),
            "locomotion_mode": sp.get("locomotion_mode", ""), "structural_form": sp.get("structural_form", ""),
            "abilities_context": _extract_abilities_context(sp.get("ability_graphs"), uid_prefix=lid),
            "capture_chain_summary": _build_capture_summary(sp.get("capture_puzzle_chain")),
            "causal_evidence": {
                "lineage_history_summary": _summarize_lineage_edges(lid, edges),
                "migration_count": mig_cnt, "migration_summary": mig_desc,
                "survival_instinct_summary": inst_str,
                "biome_chem": m2_chem.get(bid, env_biomes.get(bid, {})), "m1_climate": m1_biomes.get(bid, {}),
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [lid, server_id],
            "preserved_hooks": {
                "lineage_id": lid, "server_id": server_id, "world_id": world_id, "bias_mode": bias_mode,
                "grace_posture_score": sp.get("grace_posture_score"),
                "meets_beauty_floor": parse_bool(sp.get("meets_beauty_floor"), True),
                "effective_shrinkwrap_pull": sw_pull, "tech_capable_flag": parse_bool(sp.get("tech_capable_flag")),
                "passive_utility_domain": safe_json_loads(sp.get("passive_utility_domain"), []),
                "adaptive_tech_counter_hook": safe_json_loads(sp.get("adaptive_tech_counter_hook"), {}),
                "reserved_behavior_hooks": safe_json_loads(sp.get("reserved_behavior_hooks"), {}),
                "reserved_relation_hooks": safe_json_loads(sp.get("reserved_relation_hooks"), {}),
                "storyline_stub": None,
            },
        })

    # 2. Player Species Slots
    for sl in _add_limit(bundle["player_slots"]):
        sid_slot = sl["slot_id"]
        ref_lin = sl.get("reference_lineage_id", "")
        sp = species_by_lin.get(ref_lin, {})
        bid = sp.get("origin_biome_id", "")
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Player_Species_Slot", bias_mode=bias_mode,
            structural_form=sp.get("structural_form", "PLAYER_ARCHETYPE"),
            locomotion_mode=sp.get("locomotion_mode", "TERRESTRIAL_ARTICULATED"),
            symmetry_hint=sp.get("symmetry_hint", "BILATERAL"),
            body_plan_3d=safe_json_loads(sp.get("body_plan_3d"), {}),
            effective_shrinkwrap_pull=float(sp["effective_shrinkwrap_pull"]) if sp.get("effective_shrinkwrap_pull") else None,
            tech_capable_flag=True,
        )
        tasks.append({
            "entity_uid": sid_slot, "world_id": world_id, "server_id": server_id,
            "entity_category": "Player_Species_Slot", "source_lineage_id": ref_lin,
            "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "polymer_id": sl.get("polymer_id", ""), "solvent_label": sl.get("solvent_id", ""),
            "phase_window": sp.get("phase_window", "CONTINUOUS"), "trophic_guild": sp.get("trophic_guild", "OMNIVORE"),
            "locomotion_mode": sp.get("locomotion_mode", "TERRESTRIAL_ARTICULATED"),
            "abilities_context": _extract_abilities_context(sp.get("ability_graphs"), uid_prefix=sid_slot),
            "causal_evidence": {
                "lineage_history_summary": _summarize_lineage_edges(ref_lin, edges),
                "migration_count": _summarize_migrations(ref_lin, migrations)[0],
                "survival_instinct_summary": "playable baseline metabolic adaptability",
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [sid_slot, ref_lin, server_id],
            "preserved_hooks": {
                "slot_id": sid_slot, "reference_lineage_id": ref_lin, "server_id": server_id,
                "world_id": world_id, "polymer_id": sl.get("polymer_id"), "solvent_id": sl.get("solvent_id"),
                "storyline_stub": None,
            },
        })

    # 3. Adoptable Companions
    for cmp_row in _add_limit(bundle["companion_rows"]):
        cid = cmp_row["companion_id"]
        lid = cmp_row.get("lineage_id", "")
        sp = species_by_lin.get(lid, {})
        sp_stats = safe_json_loads(sp.get("stats"), {})
        intel_score = float(sp_stats.get("intelligence", 0.2)) if isinstance(sp_stats, dict) else 0.2
        bid = cmp_row.get("biome_id", "")
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Adoptable_Companion", bias_mode=bias_mode,
            structural_form=sp.get("structural_form", "COMPANION_FAUNA"),
            locomotion_mode=sp.get("locomotion_mode", "TERRESTRIAL_ARTICULATED"),
            symmetry_hint=sp.get("symmetry_hint", "BILATERAL"),
            body_plan_3d=safe_json_loads(sp.get("body_plan_3d"), {}),
            effective_shrinkwrap_pull=float(sp["effective_shrinkwrap_pull"]) if sp.get("effective_shrinkwrap_pull") else None,
            tech_capable_flag=parse_bool(sp.get("tech_capable_flag")),
        )
        tasks.append({
            "entity_uid": cid, "world_id": world_id, "server_id": server_id,
            "entity_category": "Adoptable_Companion", "source_lineage_id": lid,
            "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "polymer_id": cmp_row.get("polymer_id", ""), "solvent_label": cmp_row.get("solvent_id", ""),
            "phase_window": sp.get("phase_window", "CONTINUOUS"), "trophic_guild": sp.get("trophic_guild", "COMPANION"),
            "locomotion_mode": sp.get("locomotion_mode", ""),
            "intelligence_score": intel_score, "passive_domains": cmp_row.get("passive_domains_pipe", ""),
            "abilities_context": _extract_abilities_context(sp.get("ability_graphs"), uid_prefix=cid),
            "capture_chain_summary": _build_capture_summary(sp.get("capture_puzzle_chain")),
            "causal_evidence": {
                "lineage_history_summary": _summarize_lineage_edges(lid, edges),
                "migration_count": _summarize_migrations(lid, migrations)[0],
                "survival_instinct_summary": "social-taming affinity and cooperative signaling",
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [cid, lid, cmp_row.get("source_wildlife_id", ""), server_id],
            "preserved_hooks": {
                "companion_id": cid, "source_wildlife_id": cmp_row.get("source_wildlife_id"),
                "lineage_id": lid, "server_id": server_id, "world_id": world_id,
                "passive_utility_domain": cmp_row.get("passive_domains_pipe"),
                "adoption_policy": cmp_row.get("adoption_policy"), "intelligence_score": intel_score,
                "tech_capable_flag": parse_bool(sp.get("tech_capable_flag")),
                "reserved_behavior_hooks": safe_json_loads(sp.get("reserved_behavior_hooks"), {}),
                "reserved_relation_hooks": safe_json_loads(sp.get("reserved_relation_hooks"), {}),
                "storyline_stub": None,
            },
        })

    # 4. Stationary Flora
    for fl in _add_limit(bundle["flora_rows"]):
        fid = fl.get("flora_id") or fl.get("wildlife_id") or fl.get("lineage_id", "")
        lid = fl.get("lineage_id", "")
        sp = species_by_lin.get(lid, {})
        bid = fl.get("biome_id", "")
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Stationary_Flora", bias_mode=bias_mode,
            structural_form=fl.get("structural_form", ""), locomotion_mode="SESSILE_ANCHOR",
            symmetry_hint=sp.get("symmetry_hint", "RADIAL"),
        )
        tasks.append({
            "entity_uid": fid, "world_id": world_id, "server_id": server_id,
            "entity_category": "Stationary_Flora", "source_lineage_id": lid,
            "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "polymer_id": fl.get("polymer_id", ""), "solvent_label": fl.get("solvent_id", ""),
            "phase_window": sp.get("phase_window", "CONTINUOUS"),
            "trophic_guild": fl.get("trophic_guild", "PRIMARY_PRODUCER"),
            "locomotion_mode": "SESSILE_ANCHOR", "structural_form": fl.get("structural_form", ""),
            "abilities_context": _extract_abilities_context(sp.get("ability_graphs"), uid_prefix=fid),
            "capture_chain_summary": _build_capture_summary(sp.get("capture_puzzle_chain")),
            "causal_evidence": {
                "lineage_history_summary": _summarize_lineage_edges(lid, edges),
                "migration_count": 0,
                "survival_instinct_summary": f"sessile anchoring via {fl.get('support_type', 'vascular scaffold')} and {fl.get('metabolic_pathway', 'autotrophy')}",
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [fid, lid, server_id],
            "preserved_hooks": {
                "flora_id": fid, "lineage_id": lid, "server_id": server_id, "world_id": world_id,
                "meets_beauty_floor": parse_bool(sp.get("meets_beauty_floor"), True),
                "flora_render_defaults": safe_json_loads(sp.get("flora_render_defaults"), {}),
                "passive_utility_domain": safe_json_loads(sp.get("passive_utility_domain"), []),
                "storyline_stub": None,
            },
        })

    # 5. Realm Non-Unique
    for rnu in _add_limit(bundle["realm_non_unique"]):
        eid = rnu.get("entity_id") or rnu.get("unique_id", "")
        sn = snap_rnu.get(eid, {})
        prim = rnu.get("primary_primitive_id", "")
        ab_raw = rnu.get("ability_graphs") or sn.get("ability_graphs")
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Realm_Non_Unique", bias_mode=bias_mode,
            structural_form=rnu.get("realm_level", "REALM_FIELD"), locomotion_mode="REALM_DRIFT",
            symmetry_hint="RADIAL",
        )
        tasks.append({
            "entity_uid": eid, "world_id": world_id, "server_id": server_id,
            "entity_category": "Realm_Non_Unique", "biome_id": "",
            "biome_label": f"{rnu.get('realm_level', 'ambient')} realm layer",
            "realm_level": rnu.get("realm_level", ""), "primary_primitive_id": prim,
            "trophic_guild": f"{rnu.get('realm_level', '')} resonance entity",
            "locomotion_mode": "phase-coupled drift",
            "abilities_context": _extract_abilities_context(ab_raw, fallback_primitives=[prim], uid_prefix=eid),
            "causal_evidence": {
                "lineage_history_summary": f"condensed within the {rnu.get('realm_level', 'AIR')} realm layer via {prim or 'exotic'} coupling (purity {rnu.get('purity_score')})",
                "migration_count": 0,
                "survival_instinct_summary": "phase-bleed stabilization and energy equilibrium",
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [eid, rnu.get("family_id", ""), server_id],
            "preserved_hooks": {
                "entity_id": eid, "family_id": rnu.get("family_id"), "server_id": server_id,
                "world_id": world_id, "realm_level": rnu.get("realm_level"),
                "primary_primitive_id": prim, "storyline_stub": None,
            },
        })

    # 6. Realm Unique (1-of-1 locked)
    for u in _add_limit(bundle["realm_unique"]):
        uid = u.get("unique_id") or u.get("entity_id", "")
        sn = snap_runq.get(uid, {})
        sid_sol = u.get("solvent_id", "")
        pid = u.get("pocket_id", "")
        bid = u.get("biome_id", "")
        mini = safe_json_loads(u.get("mini_biome_spec"), {})
        m2_sol = solvent_by_id.get(sid_sol) or solvent_by_pocket.get(pid) or {}
        em_p = safe_json_loads(u.get("emergent_params"), {})
        unlocked_prims = [x for x in str(m2_sol.get("unlocked_exotic_primitives_pipe", "")).split("|") if x]
        prim = u.get("primary_exotic_primitive_id", "")
        if prim and prim not in unlocked_prims:
            unlocked_prims.insert(0, prim)
        ab_raw = u.get("ability_graphs") or sn.get("ability_graphs")
        pocket_clean = {
            "base_carrier_element": mini.get("base_carrier_element") or m2_sol.get("base_carrier_element", "O"),
            "trace_catalysts": mini.get("trace_catalysts") or [x for x in str(m2_sol.get("trace_catalysts_pipe", "")).split("|") if x],
            "harmonic_freq_hz": mini.get("harmonic_freq_hz") or m2_sol.get("harmonic_freq_hz"),
            "pressure_window_atm": mini.get("pressure_window_atm") or [m2_sol.get("p_min_atm"), m2_sol.get("p_max_atm")],
            "thermal_window_K": mini.get("thermal_window_K") or [m2_sol.get("t_min_K"), m2_sol.get("t_max_K")],
            "habitat_geometry_hint": mini.get("habitat_geometry_hint") or m2_sol.get("habitat_geometry_hint"),
            "state_primitive_id": em_p.get("state_primitive_id") or m2_sol.get("state_primitive_id"),
            "isolation_shield_score": mini.get("isolation_shield_score") or u.get("isolation_shield_score"),
        }
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="Realm_Unique", bias_mode=bias_mode,
            structural_form=u.get("realm_level", "COMPOUND"), locomotion_mode="POCKET_BOUND",
            symmetry_hint="RADIAL",
        )
        recipe_hash = u.get("recipe_hash", "")
        tasks.append({
            "entity_uid": uid, "world_id": world_id, "server_id": server_id,
            "realm_pair_id": u.get("realm_pair_id", f"PAIR_{world_id}"),
            "entity_category": "Realm_Unique", "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "realm_level": u.get("realm_level", "COMPOUND"), "primary_exotic_primitive_id": prim,
            "pocket_spec_clean": pocket_clean,
            "abilities_context": _extract_abilities_context(ab_raw, fallback_primitives=unlocked_prims, uid_prefix=uid),
            "capture_chain_summary": _build_capture_summary(u.get("capture_puzzle_chain")),
            "trophic_guild": "singular compound realm entity",
            "locomotion_mode": "pocket-resonant suspension",
            "causal_evidence": {
                "lineage_history_summary": f"formed inside an isolated {pocket_clean['habitat_geometry_hint']} micro-pocket anchored by {pocket_clean['base_carrier_element']} {pocket_clean['state_primitive_id']}",
                "migration_count": 0,
                "survival_instinct_summary": f"pocket shielding (score {pocket_clean['isolation_shield_score']}) and {prim} discharge",
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [uid, sid_sol, recipe_hash, u.get("lock_scope_key", ""), u.get("ability_signature", ""), server_id],
            "preserved_hooks": {
                "unique_id": uid, "server_id": server_id, "world_id": world_id,
                "realm_pair_id": u.get("realm_pair_id"), "lock_scope_key": u.get("lock_scope_key"),
                "solvent_id": sid_sol, "pocket_id": pid, "recipe_hash": recipe_hash,
                "single_owner_lock": parse_bool(u.get("single_owner_lock"), True),
                "ability_signature": u.get("ability_signature"), "storyline_stub": None,
            },
        })

    # 7. World Creatures (Apex first, then Lower-Level)
    sorted_creatures = sorted(
        bundle["creature_rows"],
        key=lambda r: (0 if "APEX" in str(r.get("creature_category", "")).upper() else 1, r.get("creature_id", "")),
    )
    for cr in _add_limit(sorted_creatures):
        cid = cr["creature_id"]
        slid = cr.get("source_lineage_id", "")
        sp = species_by_lin.get(slid, {})
        bid = cr.get("home_biome_id", "")
        morph = safe_json_loads(cr.get("morphology_blueprint"), {})
        sw_pull = float(sp["effective_shrinkwrap_pull"]) if sp.get("effective_shrinkwrap_pull") else None
        sw_scoring = score_shrinkwrap_candidates(
            entity_category="World_Creature", bias_mode=bias_mode,
            structural_form=sp.get("structural_form", cr.get("trophic_role", "")),
            locomotion_mode=cr.get("locomotion_mode", ""),
            symmetry_hint=morph.get("symmetry_hint", sp.get("symmetry_hint", "")),
            body_plan_3d=safe_json_loads(sp.get("body_plan_3d"), {}), morphology_blueprint=morph,
            effective_shrinkwrap_pull=sw_pull, tech_capable_flag=parse_bool(sp.get("tech_capable_flag")),
            human_targeted_mechanisms=safe_json_loads(sp.get("human_targeted_mechanisms"), []),
        )
        instinct = safe_json_loads(sp.get("survival_instinct"), {})
        inst_str = f"{instinct.get('mode', 'EVASION')} triggered by {instinct.get('trigger', 'threat')}" if isinstance(instinct, dict) and instinct else "adaptive flight/defense response"
        mig_cnt, mig_desc = _summarize_migrations(slid, migrations)
        tasks.append({
            "entity_uid": cid, "world_id": world_id, "server_id": server_id,
            "entity_category": "World_Creature",
            "creature_category": cr.get("creature_category", "WORLD_LOWER_LEVEL"),
            "creature_tier": cr.get("creature_tier", "1"), "rarity": cr.get("rarity", "COMMON"),
            "source_lineage_id": slid, "biome_id": bid, "biome_label": _clean_biome_label(bid),
            "polymer_id": cr.get("polymer_id", ""), "solvent_label": cr.get("solvent_id", ""),
            "phase_window": sp.get("phase_window", "CONTINUOUS"), "trophic_guild": cr.get("trophic_role", ""),
            "locomotion_mode": cr.get("locomotion_mode", ""),
            "morphology_summary": {
                "body_plan_id": morph.get("body_plan_id"), "appendage_count": morph.get("appendage_count"),
                "symmetry_hint": morph.get("symmetry_hint"), "support_system": morph.get("support_system"),
                "sensory_system": morph.get("sensory_system"), "mass_kg": cr.get("mass_kg"),
            },
            "abilities_context": _extract_abilities_context(sp.get("ability_graphs"), uid_prefix=cid),
            "capture_chain_summary": _build_capture_summary(sp.get("capture_puzzle_chain")),
            "causal_evidence": {
                "lineage_history_summary": _summarize_lineage_edges(slid, edges),
                "migration_count": mig_cnt, "migration_summary": mig_desc, "survival_instinct_summary": inst_str,
            },
            "shrinkwrap_scoring": sw_scoring,
            "forbidden_tokens": [cid, slid, server_id],
            "preserved_hooks": {
                "creature_id": cid, "source_lineage_id": slid, "server_id": server_id, "world_id": world_id,
                "creature_category": cr.get("creature_category"), "creature_tier": cr.get("creature_tier"),
                "rarity": cr.get("rarity"), "bias_mode": bias_mode,
                "grace_posture_score": sp.get("grace_posture_score"),
                "meets_beauty_floor": parse_bool(sp.get("meets_beauty_floor"), True),
                "effective_shrinkwrap_pull": sw_pull, "tech_capable_flag": parse_bool(sp.get("tech_capable_flag")),
                "passive_utility_domain": safe_json_loads(sp.get("passive_utility_domain"), []),
                "adaptive_tech_counter_hook": safe_json_loads(sp.get("adaptive_tech_counter_hook"), {}),
                "reserved_behavior_hooks": safe_json_loads(sp.get("reserved_behavior_hooks"), {}),
                "reserved_relation_hooks": safe_json_loads(sp.get("reserved_relation_hooks"), {}),
                "storyline_stub": None,
            },
        })

    return tasks


def export_world_outputs(
    world_id: str,
    server_id: str,
    audit_report: Dict[str, Any],
    bundle: Dict[str, Any],
    store: StateStore,
    out_dir: Path,
) -> Path:
    w_out = out_dir / world_id
    w_out.mkdir(parents=True, exist_ok=True)
    (w_out / "audit_report.json").write_text(json.dumps(audit_report, indent=2, ensure_ascii=False), encoding="utf-8")

    all_recs = store.get_world_records(world_id)
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for rec in all_recs:
        by_cat.setdefault(rec["entity_category"], []).append(rec)

    # Propagate lineage enrichments to world_wildlife_registry cohorts
    lin_lookup = {r["entity_uid"]: r for r in by_cat.get("Evolved_Lineage", [])}
    wildlife_enriched: List[Dict[str, Any]] = []
    for w_row in bundle["wildlife_rows"]:
        lid = w_row.get("lineage_id", "")
        parent = lin_lookup.get(lid, {})
        wildlife_enriched.append({
            "entity_uid": w_row.get("wildlife_id", lid), "world_id": world_id, "server_id": server_id,
            "entity_category": "World_Wildlife", "lineage_id": lid,
            "population_id": w_row.get("population_id"), "biome_id": w_row.get("biome_id"),
            "trophic_guild": w_row.get("trophic_guild"),
            "scientific_common_name": parent.get("scientific_common_name", ""),
            "scientific_binomial": parent.get("scientific_binomial", ""),
            "game_display_name": parent.get("game_display_name", ""),
            "game_title_epithet": parent.get("game_title_epithet", ""),
            "causal_biography": parent.get("causal_biography", ""),
            "field_story_note": parent.get("field_story_note", ""),
            "ability_lore": parent.get("ability_lore", []),
            "capture_clues": parent.get("capture_clues", []),
            "shrinkwrap_eligible": parent.get("shrinkwrap_eligible", False),
            "shrinkwrap_archetype_id": parent.get("shrinkwrap_archetype_id"),
            "biomass": w_row.get("biomass"), "individual_count": w_row.get("individual_count"),
            "preserved_hooks": parent.get("preserved_hooks", {"storyline_stub": None}),
            "storyline_stub": None,
        })

    # Shrinkwrap manifest
    sw_entries = []
    for rec in all_recs:
        hooks = rec.get("preserved_hooks") or {}
        sw_entries.append({
            "entity_uid": rec["entity_uid"], "entity_category": rec["entity_category"],
            "scientific_common_name": rec["scientific_common_name"],
            "game_display_name": rec["game_display_name"],
            "bias_mode": bundle["bias_mode"], "shrinkwrap_eligible": rec["shrinkwrap_eligible"],
            "shrinkwrap_archetype_id": rec["shrinkwrap_archetype_id"],
            "classification_confidence": rec["classification_confidence"],
            "classification_rationale": rec["classification_rationale"],
            "candidate_scores": rec.get("candidate_scores", {}),
            "effective_shrinkwrap_pull": hooks.get("effective_shrinkwrap_pull"),
            "grace_posture_score": hooks.get("grace_posture_score"),
            "meets_beauty_floor": hooks.get("meets_beauty_floor"),
        })
    (w_out / "shrinkwrap_manifest.json").write_text(
        json.dumps({"world_id": world_id, "bias_mode": bundle["bias_mode"], "entities": sw_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Export Lore Chronicle (JSON + Markdown) from SQLite lore_canon
    canon_rows = store.get_world_canon(world_id)
    (w_out / "world_lore_chronicle.json").write_text(
        json.dumps({"world_id": world_id, "schema_version": SCHEMA_VERSION, "entries": canon_rows}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    md_lines = [f"# Natural History & Field Chronicle: {world_id}", ""]
    for c in canon_rows:
        if c["canon_type"] == "WORLD_FOUNDATION":
            md_lines.extend([f"## Planetary Foundation", c["canon_summary"], ""])
        else:
            md_lines.extend([
                f"### {c['game_display_name']} (*{c['scientific_binomial']}*) — {c['scientific_common_name']}",
                f"- **Scope:** `{c['canon_type']}` | **Biome:** `{c['biome_id'] or 'realm'}`",
                f"- {c['canon_summary']}",
                "",
            ])
    (w_out / "world_lore_chronicle.md").write_text("\n".join(md_lines), encoding="utf-8")

    cat_file_map = {
        "Evolved_Lineage": "enriched_evolved_lineages",
        "World_Creature": "enriched_world_creatures",
        "Stationary_Flora": "enriched_stationary_flora",
        "Adoptable_Companion": "enriched_adoptable_companions",
        "Player_Species_Slot": "enriched_player_species_slots",
        "Realm_Non_Unique": "enriched_realm_non_unique",
        "Realm_Unique": "enriched_realm_unique",
    }

    def _write_table(stem: str, rows: List[Dict[str, Any]]) -> None:
        with (w_out / f"{stem}.jsonl").open("w", encoding="utf-8") as jf:
            for r in rows:
                jf.write(json.dumps(r, ensure_ascii=False) + "\n")
        flat_fields = [
            "entity_uid", "world_id", "server_id", "entity_category",
            "scientific_common_name", "scientific_binomial",
            "game_display_name", "game_title_epithet",
            "causal_biography", "field_story_note", "ability_lore_json",
            "capture_clues_json", "backbone_analyzer_clues_json", "companion_hints_json",
            "shrinkwrap_eligible", "shrinkwrap_archetype_id", "classification_confidence",
            "generation_source", "preserved_hooks_json", "storyline_stub",
        ]
        with (w_out / f"{stem}.csv").open("w", encoding="utf-8", newline="") as cf:
            writer = csv.DictWriter(cf, fieldnames=flat_fields)
            writer.writeheader()
            for r in rows:
                writer.writerow({
                    "entity_uid": r.get("entity_uid", ""), "world_id": r.get("world_id", world_id),
                    "server_id": r.get("server_id", server_id), "entity_category": r.get("entity_category", ""),
                    "scientific_common_name": r.get("scientific_common_name", ""),
                    "scientific_binomial": r.get("scientific_binomial", ""),
                    "game_display_name": r.get("game_display_name", ""),
                    "game_title_epithet": r.get("game_title_epithet", ""),
                    "causal_biography": r.get("causal_biography", ""),
                    "field_story_note": r.get("field_story_note", ""),
                    "ability_lore_json": json.dumps(r.get("ability_lore", []), ensure_ascii=False),
                    "capture_clues_json": json.dumps(r.get("capture_clues", []), ensure_ascii=False),
                    "backbone_analyzer_clues_json": json.dumps(r.get("backbone_analyzer_clues", []), ensure_ascii=False),
                    "companion_hints_json": json.dumps(r.get("companion_hints", []), ensure_ascii=False),
                    "shrinkwrap_eligible": r.get("shrinkwrap_eligible", False),
                    "shrinkwrap_archetype_id": r.get("shrinkwrap_archetype_id") or "",
                    "classification_confidence": r.get("classification_confidence", 0.0),
                    "generation_source": r.get("generation_source", ""),
                    "preserved_hooks_json": json.dumps(r.get("preserved_hooks", {}), ensure_ascii=False),
                    "storyline_stub": "",
                })

    for cat_key, stem in cat_file_map.items():
        _write_table(stem, by_cat.get(cat_key, []))
    _write_table("enriched_world_wildlife", wildlife_enriched)

    manifest_3b = {
        "schema_version": SCHEMA_VERSION, "world_id": world_id, "server_id": server_id,
        "module0_mode": audit_report["module0_mode"],
        "is_sterile_passthrough": audit_report["is_sterile_passthrough"],
        "audit_passed": audit_report["audit_passed"],
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "counts_exported": {k: len(by_cat.get(k, [])) for k in cat_file_map},
        "world_wildlife_propagated": len(wildlife_enriched),
        "lore_canon_entries": len(canon_rows),
        "storyline_stub": None,
    }
    (w_out / "module3b_manifest.json").write_text(json.dumps(manifest_3b, indent=2, ensure_ascii=False), encoding="utf-8")
    return w_out


def run_pipeline(cfg: RunConfig) -> Dict[str, Any]:
    start_ts = time.monotonic()
    cfg.work_dir.mkdir(parents=True, exist_ok=True)
    extract_dir = cfg.work_dir / "extracted_inputs"
    ckpt_dir = cfg.work_dir / "checkpoints"
    out_dir = cfg.work_dir / "outputs"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    db_path = ckpt_dir / "module3b_state_v2.sqlite"
    dlq_path = ckpt_dir / "failed_batches_v2.jsonl"

    drive: Optional[GoogleDriveSync] = None
    if cfg.gdrive_folder_id and (not cfg.token_path or not cfg.token_path.exists()):
        raise FileNotFoundError(
            "Google Drive sync was requested, but the OAuth token file is missing. "
            "Set GDRIVE_TOKEN_PATH or pass --drive-token."
        )
    if cfg.gdrive_folder_id and cfg.token_path and cfg.token_path.exists():
        print(f"[drive] Connecting Google Drive OAuth -> folder_id={cfg.gdrive_folder_id}")
        drive = GoogleDriveSync(cfg.token_path, cfg.gdrive_folder_id)
        if drive.download_file_if_exists(["checkpoints"], "module3b_state_v2.sqlite", db_path):
            print("[drive] Restored checkpoint module3b_state_v2.sqlite from Google Drive!")
        drive.download_file_if_exists(["checkpoints"], "failed_batches_v2.jsonl", dlq_path)
    else:
        print("[drive] Running locally without Google Drive sync (folder_id or token missing).")

    store = StateStore(db_path)

    def _sync_drive(world_id_to_sync: Optional[str] = None) -> None:
        if not drive:
            return
        snap_path = ckpt_dir / "module3b_state_v2_upload_snap.sqlite"
        store.export_consistent_snapshot(snap_path)
        drive.upload_file(snap_path, ["checkpoints"], "module3b_state_v2.sqlite")
        if dlq_path.exists():
            drive.upload_file(dlq_path, ["checkpoints"], "failed_batches_v2.jsonl")
        if world_id_to_sync and (out_dir / world_id_to_sync).exists():
            for fp in sorted((out_dir / world_id_to_sync).iterdir()):
                if fp.is_file():
                    drive.upload_file(fp, ["outputs", world_id_to_sync])

    uni = discover_universe(cfg.input_roots, extract_dir)
    if not uni.worlds:
        raise RuntimeError(f"No Module 3A worlds discovered under {cfg.input_roots}")
    print(f"[discovery] Found {len(uni.worlds)} worlds: {sorted(uni.worlds.keys())} (M0={bool(uni.module0_dir)}, M1={bool(uni.module1_root)}, M2={bool(uni.module2_root)})")

    ext_summary = load_json_clean((uni.server_wide_dir / "extended_run_summary.json") if uni.server_wide_dir else Path("/nonexistent"), {})
    summary_by_world = {w["world_id"]: w for w in ext_summary.get("worlds", []) if isinstance(w, dict) and "world_id" in w}
    m0_ctx = load_module0_context(uni.module0_dir)

    target_wids = sorted(cfg.target_worlds) if cfg.target_worlds else sorted(uni.worlds.keys())
    audited_worlds: Dict[str, Tuple[Dict[str, Any], Dict[str, Any]]] = {}
    for wid in target_wids:
        if wid not in uni.worlds:
            continue
        rep, bundle = audit_world(uni.worlds[wid], summary_by_world.get(wid, {}), m0_ctx)
        audited_worlds[wid] = (rep, bundle)
        _seed_world_canon(wid, bundle, rep, store)
        w_out = out_dir / wid
        w_out.mkdir(parents=True, exist_ok=True)
        (w_out / "audit_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        if drive:
            drive.upload_file(w_out / "audit_report.json", ["outputs", wid])
        print(f"[audit] {wid}: passed={rep['audit_passed']} sterile={rep['is_sterile_passthrough']} counts={rep['entity_counts']}")

    if cfg.no_llm:
        print("[llm] Using deterministic offline mode (--no-llm)")
        engine: Any = MockDeterministicLLMEngine()
        gen_tag = "MOCK_DETERMINISTIC"
    else:
        engine = GeminiGenAIEngine(
            api_key=cfg.gemini_api_key or os.environ.get("GEMINI_API_KEY", ""),
            model_name=cfg.gemini_model,
            max_tokens=cfg.max_tokens_per_batch,
            rpm_limit=cfg.gemini_rpm,
        )
        gen_tag = f"GEMINI::{cfg.gemini_model}"
    fallback_engine = MockDeterministicLLMEngine()

    total_completed_this_run = 0
    total_skipped_cached = 0
    dlq_count = 0
    stopped_early_time = False
    stopped_early_quota = False
    batches_since_sync = 0

    try:
        for wid in target_wids:
            if wid not in audited_worlds:
                continue
            rep, bundle = audited_worlds[wid]
            srv_id = uni.worlds[wid].server_id
            tasks = build_world_tasks(wid, srv_id, bundle, max_per_cat=cfg.max_entities_per_category)

            pending: List[Tuple[Dict[str, Any], str]] = []
            for t in tasks:
                prompt_ctx = {k: v for k, v in t.items() if k not in {"preserved_hooks", "forbidden_tokens"}}
                ihash = _stable_hash(prompt_ctx)
                cached = store.is_completed(t["entity_uid"], ihash)
                if cached is not None:
                    total_skipped_cached += 1
                else:
                    pending.append((t, ihash))

            print(f"[world:{wid}] total_tasks={len(tasks)} cached_skip={len(tasks)-len(pending)} pending={len(pending)}")

            for start_i in tqdm(range(0, len(pending), cfg.batch_size), desc=f"Enrich {wid}"):
                elapsed_min = (time.monotonic() - start_ts) / 60.0
                if elapsed_min >= cfg.max_session_minutes:
                    print(f"[session-cap] Reached {elapsed_min:.1f}m >= {cfg.max_session_minutes}m. Saving cleanly for resume...")
                    stopped_early_time = True
                    break

                chunk = pending[start_i : start_i + cfg.batch_size]
                batch_inputs: List[Dict[str, Any]] = []
                for t, _ in chunk:
                    ctx_in = {k: v for k, v in t.items() if k not in {"preserved_hooks", "forbidden_tokens"}}
                    # Inject live Lore Canon continuity from SQLite right before batch execution!
                    ctx_in["canon_continuity"] = store.get_continuity_context(
                        world_id=wid,
                        biome_id=t.get("biome_id", ""),
                        source_lineage_id=t.get("source_lineage_id", ""),
                    )
                    batch_inputs.append(ctx_in)

                enr_by_uid: Dict[str, EntityLLMEnrichment] = {}
                try:
                    batch_out = engine.enrich_batch(batch_inputs)
                    for item in batch_out:
                        enr_by_uid[item.entity_uid] = item
                except DailyQuotaExhaustedError as q_err:
                    print(f"[quota-pause] {q_err} — saving checkpoint to Drive cleanly for resume!")
                    stopped_early_quota = True
                    break
                except Exception as batch_err:
                    print(f"[llm] Batch parse error ({batch_err}); falling back to individual repair...")

                completed_records: List[Dict[str, Any]] = []
                for idx_in_chunk, (t, ihash) in enumerate(chunk):
                    uid = t["entity_uid"]
                    item = enr_by_uid.get(uid)
                    item_source = gen_tag
                    prompt_ctx = batch_inputs[idx_in_chunk]
                    sw_sc = t["shrinkwrap_scoring"]
                    forb = t.get("forbidden_tokens", [])

                    issues: List[str] = ["missing_from_batch"] if item is None else []
                    if item is not None:
                        item, issues = _sanitize_enrichment(item, sw_sc, forb)

                    if issues:
                        repaired_ok = False
                        quota_hit = False
                        for _ in range(2):
                            try:
                                cand = engine.repair_single(prompt_ctx, "; ".join(issues))
                                cand, cand_issues = _sanitize_enrichment(cand, sw_sc, forb)
                                if not cand_issues:
                                    item = cand
                                    repaired_ok = True
                                    break
                                issues = cand_issues
                            except DailyQuotaExhaustedError as q_err:
                                print(f"[quota-pause] {q_err} — saving checkpoint to Drive cleanly for resume!")
                                stopped_early_quota = True
                                quota_hit = True
                                break
                            except Exception as r_err:
                                issues = [str(r_err)]
                        if quota_hit:
                            break
                        if not repaired_ok:
                            dlq_count += 1
                            with dlq_path.open("a", encoding="utf-8") as df:
                                df.write(json.dumps({"entity_uid": uid, "world_id": wid, "issues": issues}) + "\n")
                            item = fallback_engine.generate_one(prompt_ctx)
                            item, _ = _sanitize_enrichment(item, sw_sc, forb)
                            item_source = "DETERMINISTIC_FALLBACK_AFTER_DLQ"

                    final_sci, final_bin, final_game, was_disamb = store.reserve_dual_names(
                        entity_uid=uid, world_id=wid, entity_category=t["entity_category"],
                        scientific_common_name=item.scientific_common_name,
                        scientific_binomial=item.scientific_binomial,
                        game_display_name=item.game_display_name,
                        server_id=srv_id,
                    )

                    rec = {
                        "entity_uid": uid, "world_id": wid, "server_id": srv_id,
                        "entity_category": t["entity_category"], "input_hash": ihash,
                        "scientific_common_name": final_sci,
                        "scientific_binomial": final_bin,
                        "game_display_name": final_game,
                        "game_title_epithet": item.game_title_epithet,
                        "common_name": final_sci,
                        "binomial_name": final_bin,
                        "name_disambiguated": was_disamb,
                        "causal_biography": item.causal_biography,
                        "field_story_note": item.field_story_note,
                        "ability_lore": [a.model_dump() for a in item.ability_lore],
                        "capture_clues": item.capture_clues,
                        "backbone_analyzer_clues": item.backbone_analyzer_clues,
                        "companion_hints": item.companion_hints,
                        "shrinkwrap_eligible": bool(sw_sc.get("shrinkwrap_eligible", False)),
                        "shrinkwrap_archetype_id": item.shrinkwrap_archetype_id,
                        "classification_confidence": item.classification_confidence,
                        "classification_rationale": item.classification_rationale,
                        "candidate_scores": sw_sc.get("candidate_scores", {}),
                        "generation_source": item_source,
                        "preserved_hooks": t["preserved_hooks"],
                        "storyline_stub": None,
                    }
                    completed_records.append(rec)

                    # Record into SQLite Lore Canon immediately for downstream entities
                    canon_type = "LINEAGE" if t["entity_category"] == "Evolved_Lineage" else "ENTITY"
                    store.upsert_canon(
                        canon_key=f"{canon_type}::{uid}",
                        world_id=wid,
                        canon_type=canon_type,
                        biome_id=t.get("biome_id", ""),
                        source_lineage_id=t.get("source_lineage_id", ""),
                        scientific_common_name=final_sci,
                        scientific_binomial=final_bin,
                        game_display_name=final_game,
                        canon_summary=f"{item.causal_biography} {item.field_story_note}".strip(),
                        facts={
                            "category": t["entity_category"],
                            "abilities": [a.game_ability_name for a in item.ability_lore],
                            "shrinkwrap": item.shrinkwrap_archetype_id,
                        },
                    )

                if completed_records:
                    store.save_completed_batch(completed_records)
                    total_completed_this_run += len(completed_records)
                batches_since_sync += 1
                if stopped_early_quota:
                    break

                if batches_since_sync >= cfg.sync_every_n_batches:
                    # Always upload SQLite checkpoint immediately (fast, crash-safe); export full CSV/JSONL every 5 batches
                    full_export = ((start_i // cfg.batch_size) + 1) % 5 == 0
                    if full_export:
                        export_world_outputs(wid, srv_id, rep, bundle, store, out_dir)
                    _sync_drive(wid if full_export else None)
                    batches_since_sync = 0

            export_world_outputs(wid, srv_id, rep, bundle, store, out_dir)
            _sync_drive(wid)
            batches_since_sync = 0

            if stopped_early_time or stopped_early_quota:
                break

    finally:
        names_all = store.get_all_names()
        names_csv = out_dir / "global_name_registry.csv"
        with names_csv.open("w", encoding="utf-8", newline="") as nf:
            w = csv.DictWriter(nf, fieldnames=["scope_key", "name_type", "norm_name", "raw_name", "entity_uid"])
            w.writeheader()
            w.writerows(names_all)

        global_canon = {wid: store.get_world_canon(wid) for wid in audited_worlds}
        canon_json = out_dir / "global_lore_canon.json"
        canon_json.write_text(json.dumps(global_canon, indent=2, ensure_ascii=False), encoding="utf-8")

        summary_3b = {
            "schema_version": SCHEMA_VERSION,
            "completed_this_run": total_completed_this_run,
            "skipped_cached": total_skipped_cached,
            "dlq_fallbacks": dlq_count,
            "stopped_early_for_session_cap": stopped_early_time,
            "stopped_early_for_daily_quota": stopped_early_quota,
            "global_name_entries": len(names_all),
            "worlds_audited": sorted(audited_worlds.keys()),
            "storyline_stub": None,
        }
        (out_dir / "module3b_server_summary.json").write_text(json.dumps(summary_3b, indent=2), encoding="utf-8")
        _sync_drive(None)
        if drive:
            drive.upload_file(names_csv, ["outputs"])
            drive.upload_file(canon_json, ["outputs"])
            drive.upload_file(out_dir / "module3b_server_summary.json", ["outputs"])
        store.close()

    return summary_3b

import argparse

# ============================================================================
# Local command-line entry point
# ============================================================================

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="genosx-module3b",
        description="Module 3B Gemini lore/prompt generation with Drive checkpoints and resume.",
    )
    parser.add_argument("--input-roots", nargs="+", required=True,
                        help="Module 3A full_extended input directory, or one or more input directories/ZIPs.")
    parser.add_argument("--work-dir", default="runs/3b_lore",
                        help="Local persistent work directory for SQLite checkpoints and generated outputs.")
    parser.add_argument("--drive-folder-id", default=os.environ.get("GDRIVE_FOLDER_ID") or None,
                        help="Google Drive destination folder ID (or set GDRIVE_FOLDER_ID).")
    parser.add_argument("--drive-token", default=os.environ.get("GDRIVE_TOKEN_PATH") or None,
                        help="Path to Google OAuth authorized-user token JSON (or set GDRIVE_TOKEN_PATH).")
    parser.add_argument("--gemini-model", default=os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite-preview"))
    parser.add_argument("--gemini-rpm", type=float, default=float(os.environ.get("GEMINI_RPM", "12")))
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--sync-every", type=int, default=1,
                        help="Upload SQLite checkpoint after this many batches; 1 is the safest resume setting.")
    parser.add_argument("--max-minutes", type=int, default=620,
                        help="Stop cleanly after this many minutes so a later run can resume.")
    parser.add_argument("--max-per-category", type=int, default=None)
    parser.add_argument("--worlds", nargs="*", default=None)
    parser.add_argument("--max-tokens-per-batch", type=int, default=8192)
    parser.add_argument("--no-llm", action="store_true",
                        help="Use deterministic offline generation for tests/dry runs; no Gemini calls are made.")
    args = parser.parse_args(argv)

    token_path = Path(args.drive_token).expanduser() if args.drive_token else None
    cfg = RunConfig(
        input_roots=[Path(value).expanduser() for value in args.input_roots],
        work_dir=Path(args.work_dir).expanduser(),
        gdrive_folder_id=args.drive_folder_id,
        token_path=token_path,
        gemini_model=args.gemini_model,
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip() or None,
        gemini_rpm=args.gemini_rpm,
        max_tokens_per_batch=args.max_tokens_per_batch,
        batch_size=args.batch_size,
        sync_every_n_batches=args.sync_every,
        max_session_minutes=args.max_minutes,
        no_llm=args.no_llm,
        target_worlds=args.worlds,
        max_entities_per_category=args.max_per_category,
    )
    summary = run_pipeline(cfg)
    print("\n=== MODULE 3B RUN SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
