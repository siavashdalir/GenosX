import json
import zipfile
from pathlib import Path

from module3b import (
    HERO_ARCHETYPES, RunConfig, StateStore, check_no_internal_leaks,
    run_pipeline, score_shrinkwrap_candidates,
)



def _make_synthetic_universe(root: Path, as_zip: bool = True) -> Path:
    src = root / "raw_src"
    m0 = src / "module0" / "0e"
    m0.mkdir(parents=True)
    (src / "module0" / "0d").mkdir(parents=True)
    (m0 / "anatomy_bias_db.json").write_text(json.dumps({
        "shrinkwrap_hero_archetypes": {k: {} for k in HERO_ARCHETYPES},
        "bias_modes": {"EARTH_STRICT": {}, "UNBIASED_ALIEN": {}},
    }))
    for wid in ["earth_prime", "sterile_void"]:
        m2 = src / "module2" / wid
        m2.mkdir(parents=True)
        (m2 / "unique_solvent_registry.csv").write_text(
            "world_id,solvent_id,pocket_id,biome_id,realm_level,state_primitive_id,base_carrier_element,trace_catalysts_pipe,harmonic_freq_hz,p_min_atm,p_max_atm,t_min_K,t_max_K,unlocked_exotic_primitives_pipe,habitat_geometry_hint,isolation_shield_score,recipe_hash\n"
            f"{wid},UNQ_SOL_{wid},pkt_1,{wid}_b01_basin,COMPOUND,CRYSTAL_SOLVENT_GEL,O,C|H,450.0,1.1,1.9,280.0,310.0,BOND_LOCK|COHESION_MEMORY,SHIELDED_CAVE,0.75,deadbeef1234567890abcdef\n"
        )
        (m2 / "biome_chemistries.csv").write_text("biome_id,polymer_id\n")
        (m2 / "world_realm_pair.json").write_text(json.dumps({"world_id ": wid, "world_viability ": "STERILE_WORLD" if wid == "sterile_void" else "VIABLE_LIFE"}))

    fe = src / "full_extended"
    fe.mkdir(parents=True, exist_ok=True)
    (fe / "extended_run_summary.json").write_text(json.dumps({
        "worlds": [
            {"world_id": "earth_prime", "world_viability": "VIABLE_LIFE", "bias_mode": "EARTH_STRICT", "maturity_status": {"reason": "MATURITY_THRESHOLDS_MET"}},
            {"world_id": "nyx_sterile", "world_viability": "STERILE_WORLD", "bias_mode": "UNBIASED_ALIEN", "maturity_status": {"reason": "STERILE_PASSTHROUGH_GATE"}},
        ]
    }))

    nat_e = fe / "native_outputs" / "srv_test" / "earth_prime"
    cat_e = fe / "creature_catalogues" / "earth_prime"
    nat_e.mkdir(parents=True)
    cat_e.mkdir(parents=True)
    (nat_e / "module3_manifest.json").write_text(json.dumps({"world_id": "earth_prime", "server_id": "srv_test", "module0_mode": "INJECTED_TEST_SNAPSHOT"}))
    (nat_e / "conservation_ledger.json").write_text(json.dumps({"audit ": {"conserved ": True, "max_mass_residual ": 1e-14, "max_energy_residual ": 1e-14}}))
    (nat_e / "ecosystem_snapshot.json").write_text(json.dumps({"environmental_biomes": []}))
    (nat_e / "player_species_slots.json").write_text(json.dumps({"slots": [{"slot_id": "srv_test::earth_prime::PLY::1", "reference_lineage_id": "srv_test::earth_prime::LIN::1", "polymer_id": "POLYPEPTIDE", "solvent_id": "H2O"}]}))
    (nat_e / "trophic_lineage_edges.csv").write_text("server_id,world_id,generation,biome_id,interaction_mode,initiator_id,target_id,outcome,inherited_node_or_ability,purity_delta\n")
    (nat_e / "migration_events.csv").write_text("server_id,world_id,generation,lineage_id,from_biome_id,to_biome_id,outcome,attempted_biomass,surviving_biomass,transit_mortality_biomass,travel_energy_cost,reason\n")
    (nat_e / "world_wildlife_registry.csv").write_text("server_id,world_id,wildlife_id,population_id,lineage_id,biome_id,trophic_guild,biomass,individual_count\nsrv_test,earth_prime,srv_test::earth_prime::WLD::1,pop1,srv_test::earth_prime::LIN::1,earth_prime_b01_basin,APEX_PREDATOR,2.5,10\n")
    (nat_e / "stationary_flora_registry.csv").write_text("server_id,world_id,wildlife_id,lineage_id,biome_id,organism_category,structural_form,trophic_guild,metabolic_pathway,polymer_id,solvent_id,support_type,biomass,individual_count\nsrv_test,earth_prime,srv_test::earth_prime::WLD::F1,srv_test::earth_prime::LIN::F1,earth_prime_b01_basin,MULTICELLULAR_FLORA,ARBOREAL_CANOPY_ANALOGUE,PRIMARY_PRODUCER,PHOTOTROPHY_SOLVENT,POLYPEPTIDE,H2O,VASCULAR_CELLULOSE_SCAFFOLD,5.0,12\n")
    (nat_e / "adoptable_companions_registry.csv").write_text("server_id,world_id,companion_id,source_wildlife_id,lineage_id,biome_id,polymer_id,solvent_id,passive_domains_pipe,adoption_policy\nsrv_test,earth_prime,srv_test::earth_prime::CMP::1,srv_test::earth_prime::WLD::1,srv_test::earth_prime::LIN::1,earth_prime_b01_basin,POLYPEPTIDE,H2O,THERMAL_STABILIZER,SOCIAL_COMPATIBILITY_METADATA\n")
    (nat_e / "realm_non_unique_registry.csv").write_text("server_id,world_id,entity_id,family_id,realm_level,purity_score,bleed_affinity,primary_primitive_id,energy\nsrv_test,earth_prime,srv_test::earth_prime::RNU_AIR::1,fam1,AIR,0.6,0.1,BOND_LOCK,1.2\n")
    (cat_e / "species_registry.csv").write_text(
        'lineage_id,server_id,world_id,origin_biome_id,polymer_id,solvent_id,phase_window,trophic_guild,structural_form,locomotion_mode,symmetry_hint,stats,organs,ability_graphs,capture_puzzle_chain,grace_posture_score,meets_beauty_floor,effective_shrinkwrap_pull,tech_capable_flag,passive_utility_domain,adaptive_tech_counter_hook,reserved_behavior_hooks,reserved_relation_hooks\n'
        'srv_test::earth_prime::LIN::1,srv_test,earth_prime,earth_prime_b01_basin,POLYPEPTIDE,H2O,CONTINUOUS,APEX_PREDATOR,APEX_LEVIATHAN_SWIMMER,AQUATIC_SWIMMER,BILATERAL,"{""intelligence"": 0.72}","[{""organ_id"": ""o1""}]","[{""ability_id"": ""ab1"", ""primitive_id"": ""KINETIC_BURST"", ""trigger"": ""ON_PREDATION_ENGAGE"", ""biological_backlash"": {""backlash_type"": ""STAMINA_DRAIN""}}]","[]",0.81,True,0.9,False,"[]","{}","{}","{}"\n'
        'srv_test::earth_prime::LIN::F1,srv_test,earth_prime,earth_prime_b01_basin,POLYPEPTIDE,H2O,CONTINUOUS,PRIMARY_PRODUCER,ARBOREAL_CANOPY_ANALOGUE,SESSILE_ANCHOR,RADIAL,"{""intelligence"": 0.05}","[{""organ_id"": ""o1""}]","[]","[]",0.75,True,0.1,False,"[]","{}","{}","{}"\n'
        'srv_test::earth_prime::LIN::D1,srv_test,earth_prime,earth_prime_b01_basin,POLYPEPTIDE,H2O,CONTINUOUS,DECOMPOSER,SAPROTROPHIC_MYCELIAL_NETWORK,SESSILE_ANCHOR,RADIAL,"{""intelligence"": 0.05}","[{""organ_id"": ""o1""}]","[]","[]",0.75,True,0.1,False,"[]","{}","{}","{}"\n'
    )
    (cat_e / "world_creatures_registry.csv").write_text(
        'world_id,creature_id,source_lineage_id,home_biome_id,polymer_id,solvent_id,creature_category,creature_tier,trophic_role,rarity,mass_kg,locomotion_mode,morphology_blueprint\n'
        'earth_prime,WC_1,srv_test::earth_prime::LIN::1,earth_prime_b01_basin,POLYPEPTIDE,H2O,WORLD_APEX,4,APEX_PREDATOR,RARE,42.0,AQUATIC_SWIMMER,"{""appendage_count"": 2, ""symmetry_hint"": ""BILATERAL""}"\n'
    )
    (cat_e / "unique_entities_registry.csv").write_text(
        'unique_id,server_id,world_id,realm_pair_id,lock_scope_key,solvent_id,pocket_id,biome_id,realm_level,recipe_hash,primary_exotic_primitive_id,single_owner_lock,mini_biome_spec,capture_puzzle_chain,emergent_params\n'
        'srv_test::earth_prime::RUNQ_COMPOUND::1,srv_test,earth_prime,PAIR_earth_prime,lock1,UNQ_SOL_earth_prime,pkt_1,earth_prime_b01_basin,COMPOUND,deadbeef1234567890abcdef,BOND_LOCK,True,"{""base_carrier_element"": ""O"", ""trace_catalysts"": [""C""], ""harmonic_freq_hz"": 450.0, ""pressure_window_atm"": [1.1, 1.9], ""thermal_window_K"": [280, 310], ""habitat_geometry_hint"": ""SHIELDED_CAVE""}","[]","{""state_primitive_id"": ""CRYSTAL_SOLVENT_GEL""}"\n'
    )

    nat_n = fe / "native_outputs" / "srv_test" / "nyx_sterile"
    cat_n = fe / "creature_catalogues" / "nyx_sterile"
    nat_n.mkdir(parents=True)
    cat_n.mkdir(parents=True)
    (nat_n / "module3_manifest.json").write_text(json.dumps({"world_id": "nyx_sterile", "server_id": "srv_test", "module0_mode": "INJECTED_TEST_SNAPSHOT"}))
    (nat_n / "conservation_ledger.json").write_text(json.dumps({"audit": {"conserved": True, "max_mass_residual": 0.0, "max_energy_residual": 0.0}}))
    (nat_n / "ecosystem_snapshot.json").write_text(json.dumps({"environmental_biomes": []}))
    (nat_n / "player_species_slots.json").write_text(json.dumps({"slots": []}))
    (nat_n / "realm_non_unique_registry.csv").write_text("server_id,world_id,entity_id,family_id,realm_level,purity_score,bleed_affinity,primary_primitive_id,energy\nsrv_test,nyx_sterile,srv_test::nyx_sterile::RNU_AIR::1,famN,AIR,0.5,0.1,BOND_LOCK,1.0\n")
    (cat_n / "unique_entities_registry.csv").write_text(
        'unique_id,server_id,world_id,realm_pair_id,lock_scope_key,solvent_id,pocket_id,biome_id,realm_level,recipe_hash,primary_exotic_primitive_id,single_owner_lock,mini_biome_spec,capture_puzzle_chain,emergent_params\n'
        'srv_test::nyx_sterile::RUNQ_COMPOUND::1,srv_test,nyx_sterile,PAIR_nyx_sterile,lockN,UNQ_SOL_sterile_void,pkt_1,nyx_b01,COMPOUND,cafebabe1234567890abcdef,BOND_LOCK,True,"{}","[]","{}"\n'
    )

    if not as_zip:
        return src
    zip_path = root / "universe_bundle.zip"
    with zipfile.ZipFile(zip_path, "w") as z:
        for p in src.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(src))
    return zip_path


def test_leak_and_storyline_guardrail():
    issues = check_no_internal_leaks(
        "Found near srv_v25_full_catalog::earth_prime::LIN::1 during Prime Transit Anomaly with 694f8c9fe5ebb3dc679cdd98",
        ["694f8c9fe5ebb3dc679cdd98"],
    )
    assert len(issues) >= 3


def test_dual_collision_free_disambiguation(tmp_path: Path):
    store = StateStore(tmp_path / "test.sqlite")
    s1, b1, g1, d1 = store.reserve_dual_names(
        entity_uid="uid_1", world_id="earth_prime", entity_category="Realm_Unique",
        scientific_common_name="Tidal Glass Strider", scientific_binomial="Bathynectes profundis",
        game_display_name="Abyssal Glassfin", server_id="srv",
    )
    s2, b2, g2, d2 = store.reserve_dual_names(
        entity_uid="uid_2", world_id="boron_nitrogen", entity_category="Realm_Unique",
        scientific_common_name="Tidal Glass Strider", scientific_binomial="Bathynectes profundis",
        game_display_name="Abyssal Glassfin", server_id="srv",
    )
    assert not d1 and d2
    assert s1 != s2 and b1 != b2 and g1 != g2
    store.close()


def test_shrinkwrap_unbiased_vs_earth():
    sw_earth = score_shrinkwrap_candidates(
        entity_category="World_Creature", bias_mode="EARTH_STRICT",
        structural_form="APEX_LEVIATHAN_SWIMMER", locomotion_mode="AQUATIC_SWIMMER",
        symmetry_hint="BILATERAL", effective_shrinkwrap_pull=0.90,
    )
    assert sw_earth["shrinkwrap_eligible"] is True
    assert sw_earth["recommended_archetype"] == "Cetacean"

    sw_unbiased = score_shrinkwrap_candidates(
        entity_category="World_Creature", bias_mode="UNBIASED_ALIEN",
        structural_form="PLASMA_DRIFTER", locomotion_mode="AEROSTATIC_DRIFTER",
        symmetry_hint="RADIAL", effective_shrinkwrap_pull=0.10,
    )
    assert sw_unbiased["shrinkwrap_eligible"] is False
    assert sw_unbiased["recommended_archetype"] is None


def test_full_zip_pipeline_canon_abilities_and_resume(tmp_path: Path):
    zpath = _make_synthetic_universe(tmp_path, as_zip=True)
    work = tmp_path / "work"
    cfg = RunConfig(input_roots=[zpath], work_dir=work, no_llm=True, batch_size=2)
    res1 = run_pipeline(cfg)
    assert res1["completed_this_run"] > 0

    # Verify dual naming + ability_lore + canon continuity + world_lore_chronicle
    earth_creatures = [json.loads(line) for line in (work / "outputs" / "earth_prime" / "enriched_world_creatures.jsonl").read_text().splitlines()]
    assert len(earth_creatures) == 1
    c0 = earth_creatures[0]
    assert c0["scientific_common_name"] and c0["game_display_name"]
    assert len(c0["ability_lore"]) >= 1
    assert c0["ability_lore"][0]["scientific_ability_name"] != c0["ability_lore"][0]["game_ability_name"]

    chronicle = json.loads((work / "outputs" / "earth_prime" / "world_lore_chronicle.json").read_text())
    assert len(chronicle["entries"]) >= 4
    assert (work / "outputs" / "earth_prime" / "world_lore_chronicle.md").exists()
    assert (work / "outputs" / "global_lore_canon.json").exists()

    # Verify sterile passthrough & crash/resume
    nyx_audit = json.loads((work / "outputs" / "nyx_sterile" / "audit_report.json").read_text())
    assert nyx_audit["is_sterile_passthrough"] is True and nyx_audit["audit_passed"] is True
    res2 = run_pipeline(cfg)
    assert res2["completed_this_run"] == 0
    assert res2["skipped_cached"] == res1["completed_this_run"]
