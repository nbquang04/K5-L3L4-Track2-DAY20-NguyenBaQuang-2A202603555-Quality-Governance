from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    """Nhận hợp đồng ODCS base và candidate đã đọc.
    Trả danh sách Change có trường, dạng thay đổi và mức tương thích.
    Đổi tên được biểu diễn bằng hai thay đổi. Xét cả enum, khóa chính và mô tả.
    Đổi status thành order_status từ 1.4.0 lên 1.5.0 tạo 2 thay đổi phá tương thích.
    kind thuộc REMOVE, ADD, TYPE, REQUIRED, ENUM, DESCRIPTION, CLASSIFICATION, PRIMARY_KEY.
    classification là BREAKING hoặc COMPATIBLE theo docs/CONTRACT_RULES.md.
    Phần cột mất và cột thêm đã cấp sẵn. Cần bổ sung cột chung và khóa chính.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    old, new = contract_columns(base), contract_columns(proposed)
    changes = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))
    # Cột chung: dùng logical_type, enum, required, description, classification.
    # Khóa chính: so contract_primary_key(base) với contract_primary_key(proposed).
    for field in sorted(old.keys() & new.keys()):
        a, b = old[field], new[field]
        comparisons = [
            ("TYPE", logical_type(a), logical_type(b), (logical_type(a), logical_type(b)) != ("int", "bigint")),
            ("REQUIRED", bool(a.get("required")), bool(b.get("required")), bool(b.get("required"))),
            ("ENUM", enum(a), enum(b), enum(b) is not None and (enum(a) is None or not set(enum(a)) <= set(enum(b)))),
            ("DESCRIPTION", a.get("description"), b.get("description"), False),
            ("CLASSIFICATION", a.get("classification"), b.get("classification"), False),
        ]
        for kind, before, after, breaking in comparisons:
            different = set(before) != set(after) if kind == "ENUM" and before is not None and after is not None else before != after
            if different:
                changes.append(Change(field, kind, "BREAKING" if breaking else "COMPATIBLE", before, after))
    before, after = contract_primary_key(base), contract_primary_key(proposed)
    if before != after:
        changes.append(Change("primary_key", "PRIMARY_KEY", "BREAKING", before, after))
    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    """Nhận danh sách Change từ phép so hợp đồng.
    Trả major, minor hoặc patch tối thiểu theo thay đổi nghiêm trọng nhất.
    Danh sách rỗng có mức tối thiểu patch.
    Thêm 1 cột optional và sửa 1 mô tả yêu cầu minor, ví dụ 1.4.0 lên 1.5.0.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if any(c.classification == "BREAKING" for c in changes):
        return "major"
    return "minor" if any(c.kind != "DESCRIPTION" for c in changes) else "patch"


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    """Nhận base, candidate, migration tùy chọn, registry phê duyệt tin cậy, ownership và các hàng fixture.
    Trả CiResult(decision, reason, fixture_check, changes). decision là PASS hoặc BLOCK.
    reason theo bảng "Thứ tự quyết định" trong docs/CONTRACT_RULES.md. Hai reason khi PASS là
    COMPATIBLE_CHANGE (không tăng major) và MIGRATION_VERIFIED (tăng major).
    fixture_check là SKIPPED khi chưa chạy fixture, PASS hoặc FAIL khi đã chạy.
    version(contract) trả bộ số (major, minor, patch). migration_matches và fixture_valid
    được cấp sẵn trong lib/contracts.py.
    Kiểm hình dạng và phiên bản trước khi kiểm phê duyệt, migration và fixture. Fixture rỗng không xác nhận migration.
    Đổi cột ở 1.5.0 bị BLOCK. Candidate 2.0.0 cần đủ phê duyệt khớp digest và fixture đạt.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if (not valid_contract(base) or not valid_contract(proposed)
            or base.document["id"] != proposed.document["id"]):
        return CiResult("BLOCK", "INVALID_CONTRACT")
    changes = classify_changes(base, proposed)
    old, new = version(base), version(proposed)
    bump = required_bump(changes)
    def blocked(reason, fixture="SKIPPED"):
        return CiResult("BLOCK", reason, fixture, changes)
    if bump == "major" and new[0] <= old[0]:
        return blocked("BREAKING_REQUIRES_MAJOR")
    if new <= old or (bump == "minor" and new[:2] <= old[:2]):
        return blocked("VERSION_BUMP_TOO_SMALL")
    major = new[0] > old[0]
    if major:
        approved = {a.consumer_id for a in trusted_approvals
                    if a.to_version == proposed.document["version"] and a.candidate_sha256 == proposed.sha256}
        if not ownership.required_consumers <= approved:
            return blocked("MISSING_CONSUMER_APPROVAL")
        if not migration_matches(base, proposed, migration):
            return blocked("MIGRATION_MISMATCH")
    if not fixture_valid(proposed, rows, migration if major else None):
        return blocked("FIXTURE_FAILED", "FAIL")
    return CiResult("PASS", "MIGRATION_VERIFIED" if major else "COMPATIBLE_CHANGE", "PASS", changes)
