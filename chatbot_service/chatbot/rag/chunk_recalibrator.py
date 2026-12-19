"""
NutriCare AI - Safe Medical Chunk Recalibrator.

Recalibrates STEP 12.7 candidate chunks to fit Sentence Transformers' verified
effective `max_seq_length` (measured via exact HF tokenizer with truncation
disabled) without overwriting original STEP 12.7 chunks or losing medical context.

Preserves headings, warnings, negations, numerical values/units, list intros,
and table headers; removes redundant STEP 12.7 leading overlap only when verified
present in the prior chunk; never truncates indivisible content silently (marks
oversized indivisible chunks `REVIEW_REQUIRED` for exclusion from embedding).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence

from chatbot.rag.chunking_schemas import (
    CleanedContentBlock,
    MedicalTextChunk,
)
from chatbot.rag.embedding_config import (
    EXACT_TOKENIZER_METHOD,
    EmbeddingConfig,
)
from chatbot.rag.embedding_schemas import (
    DocumentCalibrationEntry,
    RecalibratedMedicalChunk,
)
from chatbot.rag.exact_tokenizer import ExactModelTokenizer
from chatbot.rag.medical_chunker import (
    _chunk_text_sha256,
    _format_chunk_text,
    _split_protected_sentences,
)
from chatbot.rag.medical_text_validator import (
    _INEQUALITY_RE,
    _NEGATION_RE,
    _NUMERIC_TOKEN_RE,
    _extract_token_counter,
)
from chatbot.rag.token_estimator import format_heading_context_prefix


class ChunkRecalibrationError(RuntimeError):
    """Raised when chunk recalibration breaches resource limits or integrity rules."""


def _strip_heading_prefix(chunk_text: str, heading_path: tuple[str, ...]) -> str:
    prefix = format_heading_context_prefix(heading_path)
    if prefix and chunk_text.startswith(prefix + "\n"):
        return chunk_text[len(prefix) + 1 :].strip()
    return chunk_text.strip()


def _deterministic_recalibrated_chunk_id(
    source_id: str,
    original_chunk_sha256: str,
    part_index: int,
    recalibrated_chunk_sha256: str,
    recalibration_version: str,
) -> str:
    seed = "|".join((
        source_id,
        original_chunk_sha256,
        str(part_index),
        recalibrated_chunk_sha256,
        recalibration_version,
    ))
    digest8 = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]
    return f"{source_id}_rchk_{part_index:04d}_{digest8}"


def _strip_verified_step12_7_overlap(
    body: str,
    parent_chunk: MedicalTextChunk,
    chunks_by_id: dict[str, MedicalTextChunk],
) -> tuple[str, bool]:
    """
    Strip leading STEP 12.7 overlap sentence ONLY if verified verbatim inside
    the referenced prior chunk in the same section.
    """
    ov = parent_chunk.overlap_metadata
    if not ov.has_leading_overlap or not ov.overlap_source_chunk_id:
        return body, False

    prev_chunk = chunks_by_id.get(ov.overlap_source_chunk_id)
    if prev_chunk is None or prev_chunk.section_id != parent_chunk.section_id:
        return body, False

    # Case 1: Overlap separated by `\n\n` (from `_flush_prose_buffer`)
    if "\n\n" in body:
        first_part, rest = body.split("\n\n", 1)
        if first_part.strip() and first_part.strip() in prev_chunk.chunk_text and rest.strip():
            return rest.strip(), True

    # Case 2: Intra-paragraph sentence overlap (from `_segment_long_prose`)
    sents = _split_protected_sentences(body)
    if len(sents) >= 2 and sents[0].strip() in prev_chunk.chunk_text:
        remainder = body[len(sents[0]) :].lstrip()
        if remainder:
            return remainder, True

    return body, False


def _split_table_chunk(
    body: str,
    parent_chunk: MedicalTextChunk,
    cleaned_blocks_by_id: dict[str, CleanedContentBlock],
    heading_path: tuple[str, ...],
    tokenizer: ExactModelTokenizer,
) -> list[tuple[str, bool, str]]:
    """Split table chunk strictly at whole-row boundaries repeating caption + headers."""
    tbl_blocks = [
        cleaned_blocks_by_id[bid]
        for bid in parent_chunk.original_block_ids
        if bid in cleaned_blocks_by_id and cleaned_blocks_by_id[bid].block_type == "table"
    ]
    if not tbl_blocks:
        # Parse formatted text lines: optional "Table: ...", optional header line containing "|", data rows
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        caption_line = lines[0] if lines and lines[0].startswith("Table:") else None
        idx = 1 if caption_line else 0
        header_line = lines[idx] if idx < len(lines) and "|" in lines[idx] else None
        data_lines = lines[idx + 1 :] if header_line else lines[idx:]
    else:
        tb = tbl_blocks[0]
        caption_line = f"Table: {tb.caption}" if tb.caption else None
        header_line = " | ".join(tb.cleaned_headers) if tb.cleaned_headers else None
        data_lines = [" | ".join(row) for row in tb.cleaned_rows]

    header_parts = [p for p in (caption_line, header_line) if p]
    header_prefix = "\n".join(header_parts)

    if not data_lines:
        res = tokenizer.count_chunk_parts(heading_path, body)
        return [(body, res.exceeds_effective_limit, "indivisible_table_without_rows")]

    parts: list[tuple[str, bool, str]] = []
    cur_rows: list[str] = []
    for row_str in data_lines:
        cand_rows = [*cur_rows, row_str]
        cand_body = (f"{header_prefix}\n" if header_prefix else "") + "\n".join(cand_rows)
        tok_res = tokenizer.count_chunk_parts(heading_path, cand_body)
        if not tok_res.exceeds_effective_limit:
            cur_rows = cand_rows
            continue

        if cur_rows:
            flush_body = (f"{header_prefix}\n" if header_prefix else "") + "\n".join(cur_rows)
            flush_res = tokenizer.count_chunk_parts(heading_path, flush_body)
            parts.append((flush_body, flush_res.exceeds_effective_limit, "recalibrated_table_row_boundary"))
            cur_rows = [row_str]
        else:
            single_body = (f"{header_prefix}\n" if header_prefix else "") + row_str
            single_res = tokenizer.count_chunk_parts(heading_path, single_body)
            reason = (
                "indivisible_table_row_exceeds_model_seq_limit"
                if single_res.exceeds_effective_limit
                else "recalibrated_table_row_boundary"
            )
            parts.append((single_body, single_res.exceeds_effective_limit, reason))
            cur_rows = []

    if cur_rows:
        tail_body = (f"{header_prefix}\n" if header_prefix else "") + "\n".join(cur_rows)
        tail_res = tokenizer.count_chunk_parts(heading_path, tail_body)
        reason = (
            "indivisible_table_row_exceeds_model_seq_limit"
            if tail_res.exceeds_effective_limit
            else "recalibrated_table_row_boundary"
        )
        parts.append((tail_body, tail_res.exceeds_effective_limit, reason))

    return parts


def _split_list_body(
    lines: list[str],
    heading_path: tuple[str, ...],
    tokenizer: ExactModelTokenizer,
) -> list[tuple[str, bool, str]]:
    """Split list body across whole bullet/numbered items preserving lead-in intro ending in ':'."""
    intro_lines: list[str] = []
    item_lines: list[str] = []
    for idx, ln in enumerate(lines):
        if not item_lines and not re.match(r"^(?:-\s+|\d+\.\s+)", ln):
            intro_lines.append(ln)
        else:
            item_lines = lines[idx:]
            break

    if not item_lines:
        return []

    intro_prefix = ("\n".join(intro_lines) + "\n") if intro_lines else ""
    parts: list[tuple[str, bool, str]] = []
    cur_items: list[str] = []

    for item in item_lines:
        cand_items = [*cur_items, item]
        cand_body = f"{intro_prefix}" + "\n".join(cand_items)
        tok_res = tokenizer.count_chunk_parts(heading_path, cand_body)
        if not tok_res.exceeds_effective_limit:
            cur_items = cand_items
            continue

        if cur_items:
            flush_body = f"{intro_prefix}" + "\n".join(cur_items)
            flush_res = tokenizer.count_chunk_parts(heading_path, flush_body)
            parts.append((flush_body, flush_res.exceeds_effective_limit, "recalibrated_list_item_boundary"))
            cur_items = [item]
            # Verify single item alone fits; if not, handle cleanly in else below
            single_cand = f"{intro_prefix}{item}"
            if tokenizer.count_chunk_parts(heading_path, single_cand).exceeds_effective_limit:
                # Split this long item cleanly without dropping intro
                sub_parts = _split_single_long_item(item, intro_prefix, heading_path, tokenizer)
                parts.extend(sub_parts)
                cur_items = []
        else:
            parts.extend(_split_single_long_item(item, intro_prefix, heading_path, tokenizer))
            cur_items = []

    if cur_items:
        tail_body = f"{intro_prefix}" + "\n".join(cur_items)
        tail_res = tokenizer.count_chunk_parts(heading_path, tail_body)
        reason = (
            "indivisible_list_item_exceeds_model_seq_limit"
            if tail_res.exceeds_effective_limit
            else "recalibrated_list_item_boundary"
        )
        parts.append((tail_body, tail_res.exceeds_effective_limit, reason))

    return parts


def _split_single_long_item(
    item: str,
    intro_prefix: str,
    heading_path: tuple[str, ...],
    tokenizer: ExactModelTokenizer,
) -> list[tuple[str, bool, str]]:
    """Split a long list bullet at protected sentence boundaries retaining bullet marker/intro."""
    m = re.match(r"^(-\s+|\d+\.\s+)(.+)$", item.strip(), flags=re.DOTALL)
    marker, core = (m.group(1), m.group(2).strip()) if m else ("- ", item.strip())
    sents = _split_protected_sentences(core)
    if len(sents) <= 1:
        body = f"{intro_prefix}{item}"
        over = tokenizer.count_chunk_parts(heading_path, body).exceeds_effective_limit
        return [(body, over, "indivisible_list_item_exceeds_model_seq_limit" if over else "recalibrated_list_item_boundary")]

    parts: list[tuple[str, bool, str]] = []
    cur: list[str] = []
    for sent in sents:
        cand_body = f"{intro_prefix}{marker}" + " ".join([*cur, sent])
        if not tokenizer.count_chunk_parts(heading_path, cand_body).exceeds_effective_limit:
            cur.append(sent)
            continue
        if cur:
            flush_body = f"{intro_prefix}{marker}" + " ".join(cur)
            flush_over = tokenizer.count_chunk_parts(heading_path, flush_body).exceeds_effective_limit
            parts.append((flush_body, flush_over, "recalibrated_list_sentence_boundary"))
            cur = [sent]
            test_single = f"{intro_prefix}{marker}{sent}"
            if tokenizer.count_chunk_parts(heading_path, test_single).exceeds_effective_limit:
                parts.append((test_single, True, "indivisible_list_statement_exceeds_model_seq_limit"))
                cur = []
        else:
            single_body = f"{intro_prefix}{marker}{sent}"
            parts.append((single_body, True, "indivisible_list_statement_exceeds_model_seq_limit"))
            cur = []

    if cur:
        tail_body = f"{intro_prefix}{marker}" + " ".join(cur)
        tail_over = tokenizer.count_chunk_parts(heading_path, tail_body).exceeds_effective_limit
        reason = (
            "indivisible_list_statement_exceeds_model_seq_limit"
            if tail_over
            else "recalibrated_list_sentence_boundary"
        )
        parts.append((tail_body, tail_over, reason))

    return parts


def _split_prose_or_mixed_body(
    body: str,
    heading_path: tuple[str, ...],
    tokenizer: ExactModelTokenizer,
) -> list[tuple[str, bool, str]]:
    """
    Split oversized body across paragraph boundaries, list item groups, and protected
    sentence boundaries without losing negations, decimals, units, or warnings.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
        has_list = any(re.match(r"^(?:-\s+|\d+\.\s+)", ln) for ln in lines)
        if has_list:
            list_parts = _split_list_body(lines, heading_path, tokenizer)
            if list_parts:
                # Emit already-sized list parts individually via sentinel wrapping below
                for lp_body, lp_over, _ in list_parts:
                    units.append(f"__LISTPART__\n{lp_body}")
                continue
        units.extend(_split_protected_sentences(para))

    parts: list[tuple[str, bool, str]] = []
    cur_sents: list[str] = []

    for unit in units:
        if unit.startswith("__LISTPART__\n"):
            if cur_sents:
                flush_body = " ".join(cur_sents)
                flush_res = tokenizer.count_chunk_parts(heading_path, flush_body)
                parts.append((
                    flush_body,
                    flush_res.exceeds_effective_limit,
                    "indivisible_statement_exceeds_model_seq_limit" if flush_res.exceeds_effective_limit else "recalibrated_sentence_boundary",
                ))
                cur_sents = []
            lp_body = unit[len("__LISTPART__\n") :]
            lp_res = tokenizer.count_chunk_parts(heading_path, lp_body)
            parts.append((
                lp_body,
                lp_res.exceeds_effective_limit,
                "indivisible_list_item_exceeds_model_seq_limit" if lp_res.exceeds_effective_limit else "recalibrated_list_item_boundary",
            ))
            continue

        cand_body = " ".join([*cur_sents, unit])
        cand_res = tokenizer.count_chunk_parts(heading_path, cand_body)
        if not cand_res.exceeds_effective_limit:
            cur_sents.append(unit)
            continue

        if cur_sents:
            flush_body = " ".join(cur_sents)
            flush_res = tokenizer.count_chunk_parts(heading_path, flush_body)
            parts.append((
                flush_body,
                flush_res.exceeds_effective_limit,
                "indivisible_statement_exceeds_model_seq_limit" if flush_res.exceeds_effective_limit else "recalibrated_sentence_boundary",
            ))
            cur_sents = [unit]
            single_res = tokenizer.count_chunk_parts(heading_path, unit)
            if single_res.exceeds_effective_limit:
                parts.append((unit, True, "indivisible_statement_exceeds_model_seq_limit"))
                cur_sents = []
        else:
            parts.append((unit, True, "indivisible_statement_exceeds_model_seq_limit"))
            cur_sents = []

    if cur_sents:
        tail_body = " ".join(cur_sents)
        tail_res = tokenizer.count_chunk_parts(heading_path, tail_body)
        parts.append((
            tail_body,
            tail_res.exceeds_effective_limit,
            "indivisible_statement_exceeds_model_seq_limit" if tail_res.exceeds_effective_limit else "recalibrated_sentence_boundary",
        ))

    return parts


def recalibrate_document_chunks(
    *,
    original_chunks: Sequence[MedicalTextChunk],
    tokenizer: ExactModelTokenizer,
    cleaned_blocks_by_id: dict[str, CleanedContentBlock] | None = None,
    config: EmbeddingConfig | None = None,
) -> tuple[tuple[RecalibratedMedicalChunk, ...], DocumentCalibrationEntry]:
    """
    Recalibrate all candidate chunks of a single document against the exact model
    tokenizer budget. Returns immutable recalibrated chunks + document summary.
    """
    cfg = config if config is not None else tokenizer.config
    if not original_chunks:
        raise ChunkRecalibrationError("Cannot recalibrate zero original chunks.")

    src_id = original_chunks[0].source_id
    org_id = original_chunks[0].organization_id
    chunks_by_id = {c.chunk_id: c for c in original_chunks}
    blocks_map = cleaned_blocks_by_id or {}

    recalibrated: list[RecalibratedMedicalChunk] = []
    global_idx = 0
    oversized_orig_count = 0
    unchanged_count = 0
    split_success_count = 0
    review_req_count = 0
    review_reasons: list[str] = []

    all_parent_blocks: set[str] = set()
    all_child_blocks: set[str] = set()

    for orig in original_chunks:
        if orig.source_id != src_id:
            raise ChunkRecalibrationError(
                f"Cross-document chunk mix prohibited: {orig.source_id} != {src_id}"
            )
        all_parent_blocks.update(orig.original_block_ids)
        orig_tok = tokenizer.count_tokens(
            orig.chunk_text,
            chunk_id=orig.chunk_id,
            source_id=orig.source_id,
        )
        raw_body = _strip_heading_prefix(orig.chunk_text, orig.heading_path)

        if not orig_tok.exceeds_effective_limit:
            unchanged_count += 1
            seg_tuples: list[tuple[str, bool, str]] = [
                (raw_body, False, "within_effective_model_sequence_limit")
            ]
        else:
            oversized_orig_count += 1
            dedup_body, stripped_ov = _strip_verified_step12_7_overlap(raw_body, orig, chunks_by_id)
            dedup_tok = tokenizer.count_chunk_parts(orig.heading_path, dedup_body)

            if not dedup_tok.exceeds_effective_limit:
                split_success_count += 1
                seg_tuples = [
                    (dedup_body, False, "removed_redundant_step12_7_overlap_to_fit_model_limit")
                ]
            else:
                has_table = any(
                    bid in blocks_map and blocks_map[bid].block_type == "table"
                    for bid in orig.original_block_ids
                ) or dedup_body.startswith("Table:")
                lines = [ln.strip() for ln in dedup_body.splitlines() if ln.strip()]
                has_list_lines = any(re.match(r"^(?:-\s+|\d+\.\s+)", ln) for ln in lines)

                if has_table:
                    seg_tuples = _split_table_chunk(
                        dedup_body, orig, blocks_map, orig.heading_path, tokenizer
                    )
                elif has_list_lines and "\n\n" not in dedup_body:
                    seg_tuples = _split_list_body(lines, orig.heading_path, tokenizer) or [
                        (dedup_body, True, "indivisible_list_item_exceeds_model_seq_limit")
                    ]
                else:
                    seg_tuples = _split_prose_or_mixed_body(
                        dedup_body, orig.heading_path, tokenizer
                    )

                if any(over for _, over, _ in seg_tuples):
                    review_req_count += 1
                else:
                    split_success_count += 1

        # Verify numerical, inequality, and negation fidelity between source body and split bodies
        source_check_body = raw_body if not orig_tok.exceeds_effective_limit else _strip_verified_step12_7_overlap(raw_body, orig, chunks_by_id)[0]
        joined_child_bodies = "\n".join(sb for sb, _, _ in seg_tuples)
        preservation_ok_parent = not (
            (_norm_tokens_diff(source_check_body, joined_child_bodies))
        )

        heading_prefix = format_heading_context_prefix(orig.heading_path)
        part_total = len(seg_tuples)

        for p_idx, (part_body, is_over, reason) in enumerate(seg_tuples):
            if len(recalibrated) >= cfg.max_calibrated_chunks_per_document:
                raise ChunkRecalibrationError(
                    f"Calibrated chunk count exceeds max_calibrated_chunks_per_document ({cfg.max_calibrated_chunks_per_document}); silent truncation prohibited."
                )

            full_text = _format_chunk_text(heading_prefix, part_body)
            exact_res = tokenizer.count_tokens(full_text, source_id=orig.source_id)

            final_q_status = (
                "REVIEW_REQUIRED"
                if is_over
                or exact_res.exceeds_effective_limit
                or orig.quality_status == "REVIEW_REQUIRED"
                or not preservation_ok_parent
                else "PASS"
            )
            if not preservation_ok_parent:
                review_reasons.append(f"Numeric/negation preservation review flagged on {orig.chunk_id}.")
            if is_over or exact_res.exceeds_effective_limit:
                review_reasons.append(
                    f"Chunk derived from {orig.chunk_id} ({exact_res.exact_total_token_count} exact tokens) exceeds effective limit ({tokenizer.effective_max_seq_length}); excluded from embedding."
                )

            r_sha = _chunk_text_sha256(full_text)
            rc_id = _deterministic_recalibrated_chunk_id(
                src_id,
                orig.chunk_sha256,
                global_idx,
                r_sha,
                cfg.recalibration_version,
            )

            all_child_blocks.update(orig.original_block_ids)
            recalibrated.append(
                RecalibratedMedicalChunk(
                    recalibrated_chunk_id=rc_id,
                    parent_chunk_id=orig.chunk_id,
                    recalibration_part_index=p_idx,
                    recalibration_part_total=part_total,
                    source_id=orig.source_id,
                    organization_id=orig.organization_id,
                    document_title=orig.document_title,
                    source_url=orig.source_url,
                    official_document_url=orig.official_document_url,
                    document_version=orig.document_version,
                    publication_date=orig.publication_date,
                    last_updated_date=orig.last_updated_date,
                    language=orig.language,
                    medical_domains=orig.medical_domains,
                    target_audience=orig.target_audience,
                    geographic_scope=orig.geographic_scope,
                    section_id=orig.section_id,
                    heading_path=orig.heading_path,
                    chunk_index=global_idx,
                    original_block_ids=orig.original_block_ids,
                    original_source_locations=orig.original_source_locations,
                    chunk_text=full_text,
                    character_count=exact_res.text_char_count,
                    word_count=exact_res.word_count,
                    original_estimated_token_count=orig.estimated_token_count,
                    exact_content_token_count=exact_res.exact_content_token_count,
                    special_token_count=exact_res.special_token_count,
                    exact_total_token_count=exact_res.exact_total_token_count,
                    token_count_method=EXACT_TOKENIZER_METHOD,
                    model_repository=cfg.model_repository,
                    model_revision=cfg.model_revision,
                    warning_context=orig.warning_context,
                    license_status=orig.license_status,
                    license_reference=orig.license_reference,
                    attribution_requirements=orig.attribution_requirements,
                    usage_restrictions=orig.usage_restrictions,
                    refresh_requirements=orig.refresh_requirements,
                    raw_file_sha256=orig.raw_file_sha256,
                    extracted_document_sha256=orig.extracted_document_sha256,
                    original_chunk_sha256=orig.chunk_sha256,
                    recalibrated_chunk_sha256=r_sha,
                    recalibration_version=cfg.recalibration_version,
                    recalibration_reason=reason,
                    quality_status=final_q_status,
                    clinical_review_status=orig.clinical_review_status,
                    ingestion_allowed=False,
                    patient_facing_allowed=False,
                    clinical_use_allowed=False,
                )
            )
            global_idx += 1

    cov_ok = all_parent_blocks.issubset(all_child_blocks) and len(recalibrated) > 0
    pres_ok = all(r.quality_status == "PASS" for r in recalibrated) or not any(
        "preservation review" in msg for msg in review_reasons
    )
    max_exact = max((r.exact_total_token_count for r in recalibrated), default=0)

    entry = DocumentCalibrationEntry(
        source_id=src_id,
        organization_id=org_id,
        original_chunk_count=len(original_chunks),
        oversized_original_chunks=oversized_orig_count,
        chunks_unchanged=unchanged_count,
        chunks_split_successfully=split_success_count,
        chunks_flagged_review_required=sum(1 for r in recalibrated if r.quality_status == "REVIEW_REQUIRED"),
        recalibrated_chunk_count=len(recalibrated),
        max_calibrated_exact_tokens=max_exact,
        source_coverage_verified=cov_ok,
        preservation_verified=pres_ok,
        output_filename=f"{src_id}.json",
        review_reasons=tuple(dict.fromkeys(review_reasons)),
    )
    return tuple(recalibrated), entry


def _norm_tokens_diff(source_text: str, child_text: str) -> bool:
    """Return True if any numeric, inequality, or negation token was lost across split."""
    for pat, lower in ((_NUMERIC_TOKEN_RE, True), (_INEQUALITY_RE, False), (_NEGATION_RE, True)):
        src_c = _extract_token_counter(pat, source_text, lower=lower)
        dst_c = _extract_token_counter(pat, child_text, lower=lower)
        if src_c - dst_c:
            return True
    return False
