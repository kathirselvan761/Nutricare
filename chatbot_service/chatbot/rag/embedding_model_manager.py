"""
NutriCare AI - Local Pretrained Embedding Model Manager.

Verifies pinned model identity, safetensors-only integrity, SHA256 file hashes,
configuration/tokenizer digests, Apache-2.0 license metadata, CPU-only offline
execution (`local_files_only=True`, `trust_remote_code=False`), and lazy loading.
"""

from __future__ import annotations

import gc
import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from chatbot.rag.embedding_config import (
    APPROVED_MODEL_LICENSE,
    APPROVED_MODEL_PUBLISHER,
    APPROVED_MODEL_REPOSITORY,
    EMBEDDING_SCHEMA_VERSION,
    FORBIDDEN_UNTRUSTED_MODEL_EXTENSIONS,
    PINNED_MODEL_REVISION,
    REQUIRED_MODEL_FILES,
    SPECIAL_TOKEN_OVERHEAD,
    EmbeddingConfig,
    EmbeddingConfigError,
    resolve_model_file_path,
)
from chatbot.rag.embedding_schemas import (
    EmbeddingModelMetadata,
    ModelFileIntegrityMetadata,
)
from chatbot.rag.organization_verifier import _atomic_write_json
from chatbot.rag.source_validator import compute_file_sha256


class EmbeddingModelError(RuntimeError):
    """Raised when local embedding model verification or offline loading fails."""


def _parse_readme_frontmatter_languages_and_license(readme_text: str) -> tuple[str | None, tuple[str, ...]]:
    """Extract declared license and language tags conservatively from README YAML."""
    if not readme_text.startswith("---"):
        return None, ()
    parts = readme_text.split("---", 2)
    if len(parts) < 3:
        return None, ()
    yaml_block = parts[1]

    license_val: str | None = None
    languages: list[str] = []
    in_lang_list = False
    for raw_line in yaml_block.splitlines():
        line = raw_line.strip()
        if line.startswith("license:"):
            license_val = line.split(":", 1)[1].strip()
            in_lang_list = False
        elif line == "language:" or line == "language_bcp47:":
            in_lang_list = True
        elif in_lang_list and line.startswith("- "):
            tag = line[2:].strip()
            if tag:
                languages.append(tag)
        elif line and not line.startswith("#") and ":" in line:
            in_lang_list = False

    return license_val, tuple(dict.fromkeys(languages))


def _canonical_json_bundle_sha256(file_paths: tuple[Path, ...]) -> str:
    """Compute a deterministic SHA256 over a sequence of critical model/tokenizer files."""
    hasher = hashlib.sha256()
    for p in file_paths:
        hasher.update(p.name.encode("utf-8"))
        hasher.update(b":")
        hasher.update(p.read_bytes())
        hasher.update(b"\n")
    return hasher.hexdigest()


def _scan_model_directory_security(model_dir: Path, config: EmbeddingConfig) -> None:
    """Reject missing dir, symlinks, and any prohibited pickle/.bin/.h5 weights."""
    if not model_dir.is_dir():
        raise EmbeddingModelError(f"Local embedding model directory does not exist: {model_dir}")

    for item in model_dir.rglob("*"):
        if item.is_symlink():
            raise EmbeddingModelError(f"Symlink prohibited inside model directory: {item}")
        if item.is_file():
            rel = item.relative_to(model_dir).as_posix()
            resolve_model_file_path(rel, model_dir=model_dir)
            if item.suffix.lower() in FORBIDDEN_UNTRUSTED_MODEL_EXTENSIONS:
                raise EmbeddingModelError(
                    f"Prohibited untrusted/pickle or duplicate model weight file '{rel}' found."
                )

    for req_rel in REQUIRED_MODEL_FILES:
        req_path = resolve_model_file_path(req_rel, model_dir=model_dir)
        if not req_path.is_file() or req_path.stat().st_size <= 0:
            raise EmbeddingModelError(f"Required local model file missing or empty: '{req_rel}'.")

    if config.require_safetensors_only:
        st_path = resolve_model_file_path("model.safetensors", model_dir=model_dir)
        if not st_path.is_file():
            raise EmbeddingModelError("model.safetensors is required when require_safetensors_only=True.")


def build_local_model_manifest(
    *,
    config: EmbeddingConfig | None = None,
    downloaded_at_utc: str | None = None,
    expected_lfs_hashes: dict[str, str] | None = None,
) -> EmbeddingModelMetadata:
    """Inspect verified local model files on disk and build immutable EmbeddingModelMetadata."""
    cfg = config if config is not None else EmbeddingConfig()
    model_dir = cfg.local_model_dir
    _scan_model_directory_security(model_dir, cfg)

    cfg_json = json.loads(resolve_model_file_path("config.json", model_dir=model_dir).read_text(encoding="utf-8"))
    st_cfg = json.loads(
        resolve_model_file_path("sentence_bert_config.json", model_dir=model_dir).read_text(encoding="utf-8")
    )
    pool_cfg = json.loads(
        resolve_model_file_path("1_Pooling/config.json", model_dir=model_dir).read_text(encoding="utf-8")
    )
    tok_cfg = json.loads(
        resolve_model_file_path("tokenizer_config.json", model_dir=model_dir).read_text(encoding="utf-8")
    )
    spec_tokens = json.loads(
        resolve_model_file_path("special_tokens_map.json", model_dir=model_dir).read_text(encoding="utf-8")
    )
    readme_txt = resolve_model_file_path("README.md", model_dir=model_dir).read_text(encoding="utf-8")
    readme_license, doc_langs = _parse_readme_frontmatter_languages_and_license(readme_txt)

    if readme_license != cfg.model_license:
        raise EmbeddingModelError(
            f"Model README license {readme_license!r} does not match approved license {cfg.model_license!r}."
        )

    arch_list = cfg_json.get("architectures", [])
    architecture = str(arch_list[0]) if isinstance(arch_list, list) and arch_list else str(cfg_json.get("model_type", "unknown"))
    hidden_size = int(cfg_json.get("hidden_size", 0))
    pos_limit = int(cfg_json.get("max_position_embeddings", 0))
    st_max_seq = int(st_cfg.get("max_seq_length", 0))
    pool_dim = int(pool_cfg.get("word_embedding_dimension", 0))
    tok_max_len = int(tok_cfg.get("model_max_length", 0))
    tok_class = str(tok_cfg.get("tokenizer_class", "PreTrainedTokenizerFast"))

    if hidden_size != cfg.expected_dimension or pool_dim != cfg.expected_dimension:
        raise EmbeddingModelError(
            f"Model dimension mismatch: hidden_size={hidden_size}, pooling={pool_dim}, expected={cfg.expected_dimension}."
        )
    if st_max_seq != cfg.model_max_seq_length or pos_limit != cfg.transformer_max_position_embeddings:
        raise EmbeddingModelError(
            f"Sequence configuration mismatch: sentence_bert={st_max_seq} (cfg={cfg.model_max_seq_length}), "
            f"max_position_embeddings={pos_limit} (cfg={cfg.transformer_max_position_embeddings})."
        )

    model_cfg_hash = _canonical_json_bundle_sha256((
        resolve_model_file_path("config.json", model_dir=model_dir),
        resolve_model_file_path("modules.json", model_dir=model_dir),
        resolve_model_file_path("sentence_bert_config.json", model_dir=model_dir),
        resolve_model_file_path("1_Pooling/config.json", model_dir=model_dir),
    ))
    tok_cfg_hash = _canonical_json_bundle_sha256((
        resolve_model_file_path("tokenizer_config.json", model_dir=model_dir),
        resolve_model_file_path("special_tokens_map.json", model_dir=model_dir),
        resolve_model_file_path("tokenizer.json", model_dir=model_dir),
        resolve_model_file_path("sentencepiece.bpe.model", model_dir=model_dir),
    ))

    file_records: list[ModelFileIntegrityMetadata] = []
    lfs_map = expected_lfs_hashes or {}
    for rel in REQUIRED_MODEL_FILES:
        fpath = resolve_model_file_path(rel, model_dir=model_dir)
        file_records.append(
            ModelFileIntegrityMetadata(
                filename=rel,
                size_bytes=fpath.stat().st_size,
                sha256=compute_file_sha256(fpath),
                expected_lfs_sha256=lfs_map.get(rel),
            )
        )

    total_bytes = sum(r.size_bytes for r in file_records)
    limitations: list[str] = [
        "General-domain paraphrase similarity model; NOT clinically trained or fine-tuned on medical corpora.",
        f"Sentence Transformers effective sequence length is capped at {st_max_seq} tokens ({st_max_seq - SPECIAL_TOKEN_OVERHEAD} content + {SPECIAL_TOKEN_OVERHEAD} special tokens) despite {pos_limit} positional embeddings.",
    ]
    if "ta" not in doc_langs:
        limitations.append(
            "Official Hugging Face model card lists 50+ languages but explicitly excludes Tamil ('ta') and Tanglish; multilingual tokenization does NOT establish clinical Tamil retrieval accuracy."
        )

    return EmbeddingModelMetadata(
        schema_version=EMBEDDING_SCHEMA_VERSION,
        model_repository=cfg.model_repository,
        model_publisher=cfg.model_publisher,
        model_license=cfg.model_license,
        model_revision=cfg.model_revision,
        downloaded_at_utc=downloaded_at_utc or datetime.now(timezone.utc).isoformat(),
        local_model_dir=model_dir.as_posix(),
        architecture=architecture,
        embedding_dimension=hidden_size,
        tokenizer_type=tok_class,
        tokenizer_max_length=tok_max_len,
        sentence_transformer_max_seq_length=st_max_seq,
        transformer_max_position_embeddings=pos_limit,
        special_token_overhead=cfg.special_token_overhead,
        effective_content_token_limit=st_max_seq - cfg.special_token_overhead,
        pooling_configuration=pool_cfg,
        special_tokens=spec_tokens,
        documented_languages=doc_langs or ("en",),
        known_limitations=tuple(limitations),
        cpu_compatible=True,
        local_files_only_verified=True,
        trust_remote_code=False,
        model_configuration_hash=model_cfg_hash,
        tokenizer_configuration_hash=tok_cfg_hash,
        total_storage_bytes=total_bytes,
        files=tuple(file_records),
    )


def write_model_manifest(
    metadata: EmbeddingModelMetadata,
    *,
    config: EmbeddingConfig | None = None,
) -> Path:
    """Atomically write validated `model_manifest.json` inside `local_model_dir`."""
    cfg = config if config is not None else EmbeddingConfig()
    _atomic_write_json(cfg.model_manifest_path, metadata.model_dump(mode="json"))
    return cfg.model_manifest_path


def load_and_verify_model_manifest(
    config: EmbeddingConfig | None = None,
) -> EmbeddingModelMetadata:
    """
    Fail-closed verification of `model_manifest.json` AND every local model file on disk.

    Detects missing files, unapproved models/revisions, tampered SHA256 hashes,
    changed config/tokenizer digests, or injected pickle/binary weights.
    """
    cfg = config if config is not None else EmbeddingConfig()
    _scan_model_directory_security(cfg.local_model_dir, cfg)

    if not cfg.model_manifest_path.is_file():
        raise EmbeddingModelError(f"Required model_manifest.json missing: {cfg.model_manifest_path}")

    try:
        manifest = EmbeddingModelMetadata.model_validate_json(
            cfg.model_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeDecodeError, ValidationError) as error:
        raise EmbeddingModelError(f"Invalid model_manifest.json: {error}") from None

    if manifest.model_repository != cfg.model_repository:
        raise EmbeddingModelError(
            f"Manifest repository '{manifest.model_repository}' != expected '{cfg.model_repository}'."
        )
    if manifest.model_revision != cfg.model_revision:
        raise EmbeddingModelError(
            f"Manifest revision '{manifest.model_revision}' != pinned '{cfg.model_revision}'."
        )
    if manifest.model_license != cfg.model_license:
        raise EmbeddingModelError("Manifest license mismatch.")

    recomputed = build_local_model_manifest(
        config=cfg,
        downloaded_at_utc=manifest.downloaded_at_utc,
    )
    if not hmac.compare_digest(
        recomputed.model_configuration_hash, manifest.model_configuration_hash
    ) or not hmac.compare_digest(
        recomputed.tokenizer_configuration_hash, manifest.tokenizer_configuration_hash
    ):
        raise EmbeddingModelError("Model or tokenizer configuration SHA256 mismatch against manifest.")

    expected_by_name = {f.filename: f for f in manifest.files}
    actual_by_name = {f.filename: f for f in recomputed.files}
    if set(expected_by_name.keys()) != set(actual_by_name.keys()):
        raise EmbeddingModelError("Manifest file inventory does not match required local model files.")

    for fname, exp in expected_by_name.items():
        act = actual_by_name[fname]
        if act.size_bytes != exp.size_bytes or not hmac.compare_digest(act.sha256, exp.sha256):
            raise EmbeddingModelError(
                f"Integrity mismatch for model file '{fname}' (size or SHA256 altered)."
            )

    return manifest


class EmbeddingModelManager:
    """
    Lazy-initializing, offline-enforcing manager for the local CPU embedding model.

    Never downloads files automatically during normal loading and never executes
    remote repository code (`trust_remote_code=False`, `local_files_only=True`).
    """

    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        self.config = config if config is not None else EmbeddingConfig()
        self._manifest: EmbeddingModelMetadata | None = None
        self._model: Any = None
        self._tokenizer: Any = None

    def verify_local_model(self) -> EmbeddingModelMetadata:
        """Validate manifest and every local file hash fail-closed."""
        manifest = load_and_verify_model_manifest(self.config)
        self._manifest = manifest
        return manifest

    def get_model_info(self) -> EmbeddingModelMetadata:
        """Return verified EmbeddingModelMetadata without forcing weight loading."""
        if self._manifest is None:
            return self.verify_local_model()
        return self._manifest

    def _set_offline_env(self) -> None:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["DO_NOT_TRACK"] = "1"

    def load_tokenizer(self) -> Any:
        """Lazily load verified Hugging Face tokenizer strictly from local files."""
        self.verify_local_model()
        if self._tokenizer is not None:
            return self._tokenizer

        self._set_offline_env()
        from transformers import AutoTokenizer

        try:
            tok = AutoTokenizer.from_pretrained(
                str(self.config.local_model_dir),
                local_files_only=True,
                trust_remote_code=False,
                use_fast=True,
            )
        except Exception as error:
            raise EmbeddingModelError(f"Failed to load verified offline tokenizer: {error}") from None

        self._tokenizer = tok
        return tok

    def load_model(self) -> Any:
        """Lazily load SentenceTransformer model strictly offline on CPU in eval mode."""
        manifest = self.verify_local_model()
        if self._model is not None:
            return self._model

        self._set_offline_env()
        from sentence_transformers import SentenceTransformer

        try:
            model = SentenceTransformer(
                str(self.config.local_model_dir),
                device="cpu",
                trust_remote_code=False,
                local_files_only=True,
            )
            model.eval()
        except Exception as error:
            raise EmbeddingModelError(f"Failed to load verified offline SentenceTransformer model: {error}") from None

        dim = (
            model.get_embedding_dimension()
            if callable(getattr(model, "get_embedding_dimension", None))
            else model.get_sentence_embedding_dimension()
        )
        if dim != manifest.embedding_dimension or dim != self.config.expected_dimension:
            raise EmbeddingModelError(
                f"Loaded embedding dimension {dim} != expected {self.config.expected_dimension}."
            )
        max_seq = getattr(model, "max_seq_length", None)
        if max_seq != manifest.sentence_transformer_max_seq_length:
            raise EmbeddingModelError(
                f"Loaded max_seq_length {max_seq} != expected {manifest.sentence_transformer_max_seq_length}."
            )

        self._model = model
        if self._tokenizer is None and hasattr(model, "tokenizer"):
            self._tokenizer = model.tokenizer
        return model

    def unload(self) -> None:
        """Release heavy model references cleanly in constrained RAM environments."""
        self._model = None
        self._tokenizer = None
        gc.collect()
