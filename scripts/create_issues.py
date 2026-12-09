"""Đăng nội dung `docs/issues/*.md` lên GitHub Issues (labels, milestones, issues).

Mặc định là **dry-run**: chỉ in những gì sẽ làm, KHÔNG gọi GitHub.

    python scripts/create_issues.py                  # xem trước
    python scripts/create_issues.py --apply          # đăng thật (cần `gh auth login`)
    python scripts/create_issues.py --apply --assign TV-01=user1 TV-02=user2 ...

Chạy lại an toàn: issue đã có cùng tiêu đề (mọi trạng thái) sẽ bị bỏ qua; label/milestone đã có được giữ nguyên.
Định dạng file issue: khối front matter `---` với các khoá `title`, `labels` (phân tách bằng dấu phẩy), `milestone`
và tuỳ chọn `issue: <số>`. Có `issue` thì script **điền nội dung vào issue đã tồn tại** đó (ghi đè nội dung, thêm nhãn,
đặt milestone, đặt lại tiêu đề; KHÔNG đổi người được gán). Không có `issue` thì tạo issue mới như trước.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ISSUES_DIR = Path(__file__).resolve().parent.parent / "docs" / "issues"

LABEL_COLORS = {
    "owner": "1D76DB",
    "area": "5319E7",
    "type": "0E8A16",
    "priority": "D93F0B",
}
MILESTONE_DESCRIPTIONS = {
    "Bài tập lớn": "Task Workspace — gắn hạn nộp thực tế vào milestone này",
}


@dataclass
class IssueSpec:
    path: Path
    title: str
    labels: list[str]
    milestone: str
    body: str
    number: int | None = None

    @property
    def owner(self) -> str | None:
        for label in self.labels:
            if label.startswith("owner:"):
                return label.split(":", 1)[1].upper()
        return None


def parse_issue(path: Path) -> IssueSpec:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError(f"{path.name}: thiếu front matter")
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    for key in ("title", "labels", "milestone"):
        if not meta.get(key):
            raise ValueError(f"{path.name}: thiếu khoá '{key}'")
    labels = [x.strip() for x in meta["labels"].split(",") if x.strip()]
    body = match.group(2).strip() + f"\n\n---\n_Nguồn: `docs/issues/{path.name}`. Quy trình: xem `CONTRIBUTING.md`._\n"
    number = int(meta["issue"]) if meta.get("issue") else None
    return IssueSpec(path, meta["title"], labels, meta["milestone"], body, number)


def load_issues() -> list[IssueSpec]:
    specs = [parse_issue(p) for p in sorted(ISSUES_DIR.glob("*.md"))]
    titles = [s.title for s in specs]
    if len(titles) != len(set(titles)):
        raise ValueError("Có tiêu đề issue bị trùng")
    return specs


def gh(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        ["gh", *args], input=input_text, capture_output=True, text=True, encoding="utf-8", check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])} lỗi: {result.stderr.strip()}")
    return result.stdout


def label_color(name: str) -> str:
    return LABEL_COLORS.get(name.split(":", 1)[0], "BFD4F2")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows mặc định không in được tiếng Việt
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="đăng thật lên GitHub (mặc định: dry-run)")
    parser.add_argument("--repo", help="owner/name; mặc định lấy từ git remote hiện tại")
    parser.add_argument(
        "--assign", nargs="*", default=[], metavar="TV-0X=github_user", help="gán người theo nhãn owner"
    )
    args = parser.parse_args()

    assignees = {k.upper(): v for k, v in (a.split("=", 1) for a in args.assign)}
    specs = load_issues()
    labels = sorted({label for s in specs for label in s.labels})
    milestones = list(dict.fromkeys(s.milestone for s in specs))
    unknown = sorted({s.milestone for s in specs} - set(MILESTONE_DESCRIPTIONS))

    print(f"{len(specs)} issues · {len(labels)} labels · {len(milestones)} milestones")
    if unknown:
        print(f"Cảnh báo: milestone chưa có mô tả trong script: {unknown}")
    for s in specs:
        who = assignees.get(s.owner or "", "-")
        action = f"cập nhật #{s.number}" if s.number else f"assignee: {who}"
        print(f"  [{s.milestone:<28}] {s.title}  ({action})")

    if not args.apply:
        print("\nDry-run: chưa tạo gì. Thêm --apply để đăng thật.")
        return 0

    repo_args = ["--repo", args.repo] if args.repo else []
    repo = args.repo or json.loads(gh("repo", "view", "--json", "nameWithOwner"))["nameWithOwner"]
    print(f"\nĐăng lên: {repo}")

    for name in labels:
        gh("label", "create", name, "--color", label_color(name), "--force", *repo_args)
    print(f"✓ labels ({len(labels)})")

    existing_ms = {m["title"] for m in json.loads(gh("api", f"repos/{repo}/milestones?state=all&per_page=100"))}
    for name in milestones:
        if name not in existing_ms:
            desc = MILESTONE_DESCRIPTIONS.get(name, "")
            gh("api", f"repos/{repo}/milestones", "-f", f"title={name}", "-f", f"description={desc}")
    print(f"✓ milestones ({len(milestones)})")

    listing = gh("issue", "list", "--state", "all", "--limit", "500", "--json", "title", *repo_args)
    existing = {i["title"] for i in json.loads(listing)}
    created = skipped = updated = 0
    for s in specs:
        if s.number:
            cmd = ["issue", "edit", str(s.number), "--title", s.title, "--body-file", "-"]
            cmd += ["--milestone", s.milestone, *repo_args]
            for label in s.labels:
                cmd += ["--add-label", label]
            gh(*cmd, input_text=s.body)
            updated += 1
            print(f"  ~ cập nhật #{s.number}  {s.title}")
            continue
        if s.title in existing:
            skipped += 1
            print(f"  = đã có: {s.title}")
            continue
        cmd = ["issue", "create", "--title", s.title, "--body-file", "-", "--milestone", s.milestone, *repo_args]
        for label in s.labels:
            cmd += ["--label", label]
        if s.owner and s.owner in assignees:
            cmd += ["--assignee", assignees[s.owner]]
        url = gh(*cmd, input_text=s.body).strip()
        created += 1
        print(f"  + {url}  {s.title}")
    print(f"Xong: tạo {created}, cập nhật {updated}, bỏ qua {skipped}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
