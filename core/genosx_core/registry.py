"""Strict machine-readable GenosX module contracts and capability registry."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urlsplit
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from jsonschema import Draft202012Validator
class RegistryLoadError(ValueError): pass
class PayloadValidationError(ValueError): pass
class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
class Ref(Model):
    ref: str = Field(min_length=1)
    kind: Literal["json_schema","domain_contract","documentation"] = "json_schema"
class Port(Model):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    description: str
    required: bool = True
    contract: Ref
class Dependency(Model):
    target: str
    relation: Literal["computational_input","mathematical_dependency","physical_influence","constraint","conditional_influence","temporal_transition","validation_dependency","provenance_reference"] = "computational_input"
    required: bool = True
class Capability(Model):
    capability_id: str
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    kind: Literal["calculator","analyzer","validator","generator","transformer","solver","orchestrator"]
    owner: str
    status: Literal["active","experimental","deprecated","disabled"] = "active"
    description: str
    execution_gate: Literal["none","external_production_review"] = "none"
    inputs: tuple[Port,...] = ()
    outputs: tuple[Port,...] = ()
    dependencies: tuple[Dependency,...] = ()
    implementation: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_.]*:[A-Za-z_][A-Za-z0-9_.]*$")
    deterministic: bool = True
    validation: tuple[str,...] = ()
    tags: tuple[str,...] = ()
    @model_validator(mode="after")
    def unique_ports(self):
        for ports in (self.inputs,self.outputs):
            names=[p.name for p in ports]
            if len(names)!=len(set(names)): raise ValueError("port names must be unique")
        return self
class Module(Model):
    contract_version: Literal["1.0"]
    module_id: str
    name: str
    version: str
    status: Literal["active","planned","experimental","deprecated"]
    description: str
    owns: tuple[str,...] = ()
    dependencies: tuple[Dependency,...] = ()
    source_contracts: tuple[Ref,...] = ()
    capabilities: tuple[Capability,...] = ()
class ModuleRef(Model):
    module_id: str
    contract_file: str
class Index(Model):
    registry_schema_version: Literal["1.0"]
    registry_id: str
    description: str
    modules: tuple[ModuleRef,...]
class CapabilityRegistry:
    """Read-only resolver; loading never imports or executes registered code."""
    def __init__(self,root,modules,caps): self.root,self.modules,self._caps=root,modules,caps
    @classmethod
    def load(cls,index_path):
        path=Path(index_path).resolve(); root=path.parent.parent if path.parent.name=="contracts" else path.parent
        try: index=Index.model_validate_json(path.read_text())
        except (OSError,ValidationError,ValueError) as exc: raise RegistryLoadError(f"Invalid registry index: {exc}") from exc
        if len({m.module_id for m in index.modules})!=len(index.modules): raise RegistryLoadError("Duplicate module IDs")
        modules={}; caps={}
        for ref in sorted(index.modules,key=lambda x:x.module_id):
            cp=(root/ref.contract_file).resolve()
            if not cp.is_relative_to(root): raise RegistryLoadError("Unsafe module contract path")
            try: mod=Module.model_validate_json(cp.read_text())
            except (OSError,ValidationError,ValueError) as exc: raise RegistryLoadError(f"Invalid module contract {cp}: {exc}") from exc
            if mod.module_id!=ref.module_id or mod.module_id in modules: raise RegistryLoadError("Module ID mismatch or duplicate")
            modules[mod.module_id]=mod
            for item in mod.source_contracts: cls._check(root,cp.parent,item)
            for cap in mod.capabilities:
                if cap.owner!=mod.module_id or cap.capability_id in caps: raise RegistryLoadError(f"Invalid owner or duplicate capability: {cap.capability_id}")
                for port in (*cap.inputs,*cap.outputs): cls._check(root,cp.parent,port.contract)
                caps[cap.capability_id]=(mod.module_id,mod.version,cap,cp)
        for mod in modules.values():
            for dep in mod.dependencies:
                if dep.required and dep.target not in modules: raise RegistryLoadError(f"Missing module dependency {dep.target}")
            for cap in mod.capabilities:
                for dep in cap.dependencies:
                    if dep.required and dep.target not in caps: raise RegistryLoadError(f"Missing capability dependency {dep.target}")
        return cls(root,modules,caps)
    @staticmethod
    def _check(root,base,ref):
        p=((root if ref.kind=="documentation" else base)/ref.ref.split("#",1)[0]).resolve()
        if not p.is_relative_to(root) or not p.is_file(): raise RegistryLoadError(f"Missing/unsafe reference: {ref.ref}")
        if ref.kind=="json_schema":
            try: Draft202012Validator.check_schema(json.loads(p.read_text()))
            except Exception as exc: raise RegistryLoadError(f"Invalid JSON Schema {ref.ref}: {exc}") from exc
    def list_capabilities(self,owner=None,kind=None,include_inactive=False):
        rows=[r for r in self._caps.values() if (owner is None or r[0]==owner) and (kind is None or r[2].kind==kind) and (include_inactive or r[2].status=="active")]
        return tuple(sorted(rows,key=lambda r:r[2].capability_id))
    def resolve(self,capability_id,version=None):
        if capability_id not in self._caps: raise KeyError(f"Unknown capability: {capability_id}")
        row=self._caps[capability_id]; cap=row[2]
        if version is not None and version!=cap.version: raise LookupError(f"Version mismatch: {cap.version} != {version}")
        if cap.status!="active": raise LookupError(f"Capability is {cap.status}")
        return row
    def implementation_target(self,capability_id,version=None): return tuple(self.resolve(capability_id,version)[2].implementation.split(":",1))
    def _payload_schema_validator(self, schema_path):
        schema_path = Path(schema_path).resolve()
        if not schema_path.is_relative_to(self.root.resolve()):
            raise RegistryLoadError(f"Schema path escapes repository root: {schema_path}")
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        schema.setdefault("$id", schema_path.as_uri())
        repository_root = self.root.resolve()

        def retrieve(uri):
            parsed = urlsplit(uri)
            if parsed.scheme != "file" or parsed.netloc not in {"", "localhost"}:
                raise NoSuchResource(ref=uri)
            target = Path(unquote(parsed.path)).resolve()
            if not target.is_relative_to(repository_root) or not target.is_file():
                raise NoSuchResource(ref=uri)
            try:
                contents = json.loads(target.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise NoSuchResource(ref=uri) from exc
            contents.setdefault("$id", target.as_uri())
            return Resource.from_contents(contents)

        registry = Registry(retrieve=retrieve)
        return Draft202012Validator(schema, registry=registry)

    def validate_payload(self,capability_id,direction,payload,version=None):
        if direction not in {"inputs","outputs"} or not isinstance(payload,dict): raise PayloadValidationError("Invalid direction or payload")
        row=self.resolve(capability_id,version); ports={p.name:p for p in getattr(row[2],direction)}
        errors=[f"missing {n}" for n,p in ports.items() if p.required and n not in payload]
        errors += [f"unknown port {n}" for n in set(payload)-set(ports)]
        for name,value in payload.items():
            port=ports.get(name)
            if not port or port.contract.kind!="json_schema": continue
            schema_path = (row[3].parent / port.contract.ref.split("#",1)[0]).resolve()
            try:
                validator = self._payload_schema_validator(schema_path)
                errors += [f"{name}: {e.message}" for e in validator.iter_errors(value)]
            except (OSError, ValueError, RegistryLoadError) as exc:
                raise PayloadValidationError(
                    f"{capability_id}: unable to load schema for {name}: {exc}"
                ) from exc
        if errors: raise PayloadValidationError(f"{capability_id}: "+"; ".join(errors))
