"""ID 검사의 공통 로직: notes/FEATURE_MAP.md와 테스트 위 주석의 ID를 읽어 형식, 중복, 어긋남을 찾는다.

ID 규칙은 CLAUDE.md 「이름 규칙」을 따른다. 이 파일은 테스트 파일이 아니라 도구다.
- test_2_ids.py, test_3_ids.py가 이 파일의 IdCheckMixin을 쓴다(검사하는 DOMAIN만 다르다).
- 매핑의 테스트 칸이 빈 행(테스트 전 기능)은 테스트 검사를 건너뛴다.
- 주석에 ID가 하나도 없는 테스트(베이스라인 뒤 고치지 않는 파일)는 어긋남으로 보지 않고 건너뛴 수만 센다.
- 지운 ID를 다시 쓰지 않는 규칙은 지운 기록이 없어 검사하지 않는다.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_FILE = ROOT / "notes" / "FEATURE_MAP.md"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")
FEATURE_ID = re.compile(rf"^F-({'|'.join(DOMAINS)})-(\d{{3}})$")
TEST_ID = re.compile(rf"^T-({'|'.join(DOMAINS)})-(\d{{3}})-({'|'.join(TYPES)})-(\d{{3}})$")
ANY_ID = re.compile(r"\b[FT]-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
DOMAIN_OF = re.compile(r"^[FT]-([A-Z]+)-")
TEST_ENTRY = re.compile(r"^(\S+)\s*->\s*(test_\w+)$")
TEST_DEF = re.compile(r"^\s*def (test_\w+)\(")


def read_map():
    """[{"fid", "feature", "tests": [(T-ID, 테스트 이름)], "bad_entries": [칸의 읽을 수 없는 조각]}]"""
    rows = []
    if not MAP_FILE.exists():
        return rows
    for line in MAP_FILE.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] == "기능 ID" or set(cells[0]) <= {"-", ":", " "}:
            continue
        tests, bad = [], []
        for piece in filter(None, (p.strip() for p in cells[3].split("<br>"))):
            match = TEST_ENTRY.match(piece)
            if match:
                tests.append((match.group(1), match.group(2)))
            else:
                bad.append(piece)
        rows.append({"fid": cells[0], "feature": cells[1], "tests": tests, "bad_entries": bad})
    return rows


def read_test_comments():
    """{테스트 이름: [(파일 경로, 바로 위 주석의 ID 목록)]} - 앱의 tests 폴더에 있는 test_*.py 전부."""
    found = {}
    for file in sorted(ROOT.glob("*/tests/test_*.py")):
        lines = file.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            match = TEST_DEF.match(line)
            if not match:
                continue
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("@"):
                j -= 1
            comment = lines[j].strip() if j >= 0 and lines[j].strip().startswith("#") else ""
            found.setdefault(match.group(1), []).append((file.relative_to(ROOT).as_posix(), ANY_ID.findall(comment)))
    return found


def in_scope(identifier, domains):
    """domains가 없으면 모두, 있으면 그 DOMAIN의 ID만. 도메인을 읽을 수 없는 ID는 늘 본다."""
    if not domains:
        return True
    match = DOMAIN_OF.match(identifier)
    return match is None or match.group(1) in domains


def check(domains=None):
    """{"format": […], "duplicates": […], "mismatch": […], "skipped": 건너뛴 테스트 수} - 문제 줄 목록."""
    rows = [r for r in read_map() if in_scope(r["fid"], domains)]
    comments = read_test_comments()
    format_problems, duplicates, mismatch = [], [], []
    skipped = 0

    if not MAP_FILE.exists():
        mismatch.append(f"매핑 파일이 없다: {MAP_FILE.relative_to(ROOT).as_posix()}")

    # 1) 형식
    for row in rows:
        feature = FEATURE_ID.match(row["fid"])
        if not feature:
            format_problems.append(f"기능 ID 형식이 맞지 않다: {row['fid']} (F-{{DOMAIN}}-{{NNN}})")
        for piece in row["bad_entries"]:
            format_problems.append(f"{row['fid']} 테스트 칸을 읽을 수 없다: {piece} (T-ID -> 테스트 이름)")
        for tid, name in row["tests"]:
            test = TEST_ID.match(tid)
            if not test:
                format_problems.append(f"테스트 ID 형식이 맞지 않다: {tid} (T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}})")
            elif feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                format_problems.append(f"{tid}의 도메인 · 기능 번호가 행의 {row['fid']}와 다르다")
    for name, places in comments.items():
        for path, ids in places:
            for identifier in ids:
                if not in_scope(identifier, domains):
                    continue
                ok = FEATURE_ID.match(identifier) if identifier.startswith("F-") else TEST_ID.match(identifier)
                if not ok:
                    format_problems.append(f"{path} {name} 주석의 ID 형식이 맞지 않다: {identifier}")

    # 2) 중복
    seen_features, seen_tests, seen_names = {}, {}, {}
    for row in rows:
        seen_features.setdefault(row["fid"], []).append(row["feature"])
        for tid, name in row["tests"]:
            seen_tests.setdefault(tid, []).append(name)
            seen_names.setdefault(name, []).append(tid)
    duplicates += [f"기능 ID가 {len(v)}행에 있다: {k}" for k, v in seen_features.items() if len(v) > 1]
    duplicates += [f"테스트 ID가 {len(v)}번 적혀 있다: {k}" for k, v in seen_tests.items() if len(v) > 1]
    duplicates += [f"테스트 {k}에 ID가 둘 이상 붙어 있다: {', '.join(v)}" for k, v in seen_names.items() if len(v) > 1]
    comment_owner = {}
    for name, places in comments.items():
        for path, ids in places:
            for identifier in ids:
                if identifier.startswith("T-") and in_scope(identifier, domains):
                    comment_owner.setdefault(identifier, []).append(f"{path}:{name}")
    duplicates += [f"테스트 ID가 주석에 {len(v)}번 있다: {k} ({', '.join(v)})" for k, v in comment_owner.items() if len(v) > 1]

    # 3) 매핑과 테스트 주석이 어긋나는 곳
    mapped_t = {tid for row in rows for tid, _ in row["tests"]}
    mapped_f = {row["fid"] for row in rows}
    for row in rows:
        for tid, name in row["tests"]:  # 테스트 칸이 빈 행은 여기 오지 않는다
            places = comments.get(name)
            if not places:
                mismatch.append(f"{row['fid']}: 매핑의 테스트 {name}({tid})가 테스트 파일에 없다")
                continue
            if all(not ids for _, ids in places):
                skipped += 1
                continue
            if not any(tid in ids and row["fid"] in ids for _, ids in places):
                shown = ", ".join(i for _, ids in places for i in ids) or "(없음)"
                mismatch.append(f"{name}: 매핑은 {row['fid']} / {tid}인데 주석은 {shown}")
    for name, places in comments.items():
        for path, ids in places:
            for identifier in ids:
                if not in_scope(identifier, domains):
                    continue
                known = mapped_t if identifier.startswith("T-") else mapped_f
                if identifier not in known:
                    mismatch.append(f"{path} {name} 주석의 {identifier}가 매핑에 없다")

    return {"format": format_problems, "duplicates": duplicates, "mismatch": mismatch, "skipped": skipped}


class IdCheckMixin:
    """테스트 클래스에 섞어 쓴다: DOMAINS에 검사할 DOMAIN을 적는다. 문제가 있으면 줄마다 보여 주며 실패한다."""

    DOMAINS = None

    def assert_no_problems(self, key):
        problems = check(self.DOMAINS)[key]
        self.assertEqual([], problems, "\n" + "\n".join(problems))

    def test_id_format(self):
        self.assert_no_problems("format")

    def test_id_duplicates(self):
        self.assert_no_problems("duplicates")

    def test_id_map_matches_test_comments(self):
        self.assert_no_problems("mismatch")
