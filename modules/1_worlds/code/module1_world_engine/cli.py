from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .v3_engine import generate_world, generate_many, validate_world_output


def main(argv=None) -> int:
    p=argparse.ArgumentParser(prog="module1-world-engine",description="Strict Module 1 v3 planetary generator")
    sub=p.add_subparsers(dest="command",required=True)
    g=sub.add_parser("generate",help="Generate one world")
    g.add_argument("--config",required=True); g.add_argument("--output",required=True)
    g.add_argument("--module0-data-dir",required=True); g.add_argument("--module0-archive")
    g.add_argument("--grid-rows",type=int); g.add_argument("--grid-cols",type=int)
    g.add_argument("--approval-file",help="Signed production-readiness attestation JSON stored outside the checkout")
    g.add_argument("--expected-commit-sha",help="Exact 40-character reviewed commit SHA")
    m=sub.add_parser("generate-many",help="Generate all worlds in a JSON array or directory of config JSONs")
    m.add_argument("--configs",required=True); m.add_argument("--output-root",required=True)
    m.add_argument("--module0-data-dir",required=True); m.add_argument("--module0-archive")
    m.add_argument("--grid-rows",type=int); m.add_argument("--grid-cols",type=int)
    m.add_argument("--approval-file",help="Signed production-readiness attestation JSON stored outside the checkout")
    m.add_argument("--expected-commit-sha",help="Exact 40-character reviewed commit SHA")
    v=sub.add_parser("validate",help="Validate a generated world bundle")
    v.add_argument("--world-dir",required=True)
    a=p.parse_args(argv)
    try:
      if a.command=="validate":
        print(json.dumps(validate_world_output(a.world_dir),indent=2)); return 0
      if a.command=="generate":
        cfg=json.loads(Path(a.config).read_text(encoding="utf-8"))
        approval=None
        if a.approval_file:
          approval_path=Path(a.approval_file).expanduser().resolve()
          repository=Path(__file__).resolve().parents[4]
          if approval_path == repository or repository in approval_path.parents:
            raise ValueError("Approval attestation must be stored outside the GenosX source checkout")
          approval=json.loads(approval_path.read_text(encoding="utf-8"))
        if not a.expected_commit_sha:
          raise ValueError("--expected-commit-sha is required for full-world generation")
        override=(a.grid_rows,a.grid_cols) if a.grid_rows and a.grid_cols else None
        result=generate_world(
          cfg,a.output,module0_data_dir=a.module0_data_dir,
          module0_archive_path=a.module0_archive,grid_override=override,
          production_approval=approval,expected_commit_sha=a.expected_commit_sha,
        )
        print(json.dumps(result,indent=2)); return 0
      cp=Path(a.configs)
      configs=[json.loads(x.read_text(encoding="utf-8")) for x in sorted(cp.glob("*.json"))] if cp.is_dir() else json.loads(cp.read_text(encoding="utf-8"))
      approval=None
      if a.approval_file:
        approval_path=Path(a.approval_file).expanduser().resolve()
        repository=Path(__file__).resolve().parents[4]
        if approval_path == repository or repository in approval_path.parents:
          raise ValueError("Approval attestation must be stored outside the GenosX source checkout")
        approval=json.loads(approval_path.read_text(encoding="utf-8"))
      if not a.expected_commit_sha:
        raise ValueError("--expected-commit-sha is required for full-world generation")
      override=(a.grid_rows,a.grid_cols) if a.grid_rows and a.grid_cols else None
      results=generate_many(
        configs,a.output_root,module0_data_dir=a.module0_data_dir,
        module0_archive_path=a.module0_archive,grid_override=override,
        production_approval=approval,expected_commit_sha=a.expected_commit_sha,
      )
      print(json.dumps(results,indent=2)); return 0
    except Exception as exc:
      print(f"[Module1] ERROR: {exc}",file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())