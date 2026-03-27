"""Consistency Checker for novel content validation."""

import logging
from dataclasses import dataclass, field
from pathlib import Path

from novel_studio.core.config import create_llm
from novel_studio.utils.naming import find_chapter_file

logger = logging.getLogger(__name__)


@dataclass
class ConsistencyIssue:
    """Represents a consistency issue found during check."""

    severity: str  # "critical", "normal", "potential"
    issue_type: str
    chapter: int
    description: str
    suggestion: str


@dataclass
class ConsistencyReport:
    """Report from consistency check."""

    start_chapter: int
    end_chapter: int
    critical_issues: list[ConsistencyIssue] = field(default_factory=list)
    normal_issues: list[ConsistencyIssue] = field(default_factory=list)
    potential_risks: list[ConsistencyIssue] = field(default_factory=list)
    raw_report: str = ""

    @property
    def has_critical_issues(self) -> bool:
        return len(self.critical_issues) > 0

    @property
    def total_issues(self) -> int:
        return (
            len(self.critical_issues)
            + len(self.normal_issues)
            + len(self.potential_risks)
        )


class ConsistencyChecker:
    """Check novel content for consistency issues."""

    def check(
        self,
        project_path: Path,
        start_chapter: int,
        end_chapter: int,
        model: str | None = None,
    ) -> ConsistencyReport:
        """Execute consistency check for specified chapters.

        Args:
            project_path: Path to project directory.
            start_chapter: Start chapter number.
            end_chapter: End chapter number.
            model: Optional model name to use.

        Returns:
            ConsistencyReport with issues found.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        logger.info(
            f"Running consistency check for chapters {start_chapter}-{end_chapter}"
        )

        architecture_content = ""
        architecture_path = project_path / "architecture.txt"
        if architecture_path.exists():
            architecture_content = architecture_path.read_text(encoding="utf-8")

        character_state = ""
        character_state_json = project_path / "character_state.json"
        character_state_txt = project_path / "character_state.txt"
        if character_state_json.exists():
            character_state = character_state_json.read_text(encoding="utf-8")
        elif character_state_txt.exists():
            character_state = character_state_txt.read_text(encoding="utf-8")

        chapters_content = self._read_chapters(project_path, start_chapter, end_chapter)

        context = {
            "architecture_content": architecture_content or "无架构文件",
            "character_state": character_state or "无角色状态文件",
            "chapters_content": chapters_content,
        }

        template = load_prompt("consistency_check")
        prompt = fill_prompt(template, context)

        llm = create_llm(model)
        response = llm.invoke(prompt)
        raw_content = (
            response.content if hasattr(response, "content") else str(response)
        )
        if isinstance(raw_content, list):
            raw_content = "\n".join(str(item) for item in raw_content)

        report = self._parse_report(start_chapter, end_chapter, raw_content)

        logger.info(
            f"Consistency check complete: {len(report.critical_issues)} critical, "
            f"{len(report.normal_issues)} normal, {len(report.potential_risks)} potential"
        )

        return report

    def _read_chapters(
        self, project_path: Path, start_chapter: int, end_chapter: int
    ) -> str:
        """Read chapter contents for checking.

        Args:
            project_path: Path to project directory.
            start_chapter: Start chapter number.
            end_chapter: End chapter number.

        Returns:
            Combined chapter content string.
        """
        chapters_dir = project_path / "chapters"
        if not chapters_dir.exists():
            return "无章节文件"

        contents = []
        for i in range(start_chapter, end_chapter + 1):
            chapter_path = find_chapter_file(chapters_dir, i)
            if chapter_path is not None:
                content = chapter_path.read_text(encoding="utf-8")
                contents.append(f"--- 第{i}章 ---\n{content}\n")

        return "\n".join(contents) if contents else "无章节文件"

    def _parse_report(
        self, start_chapter: int, end_chapter: int, raw_report: str
    ) -> ConsistencyReport:
        """Parse LLM output into structured report.

        Args:
            start_chapter: Start chapter number.
            end_chapter: End chapter number.
            raw_report: Raw LLM output.

        Returns:
            Structured ConsistencyReport.
        """
        report = ConsistencyReport(
            start_chapter=start_chapter,
            end_chapter=end_chapter,
            raw_report=raw_report,
        )

        import re

        critical_section = re.search(
            r"## 严重问题.*?(?=## 一般问题|## 潜在风险|## 统计|$)",
            raw_report,
            re.DOTALL,
        )
        if critical_section:
            report.critical_issues = self._parse_issues(
                critical_section.group(0), "critical"
            )

        normal_section = re.search(
            r"## 一般问题.*?(?=## 严重问题|## 潜在风险|## 统计|$)",
            raw_report,
            re.DOTALL,
        )
        if normal_section:
            report.normal_issues = self._parse_issues(normal_section.group(0), "normal")

        risk_section = re.search(
            r"## 潜在风险.*?(?=## 严重问题|## 一般问题|## 统计|$)",
            raw_report,
            re.DOTALL,
        )
        if risk_section:
            report.potential_risks = self._parse_issues(
                risk_section.group(0), "potential"
            )

        return report

    def _parse_issues(self, section: str, severity: str) -> list[ConsistencyIssue]:
        """Parse issues from a report section.

        Args:
            section: Section text.
            severity: Issue severity.

        Returns:
            List of ConsistencyIssue objects.
        """
        import re

        issues = []

        problem_pattern = r"### (问题|风险)\d*[：:]\s*(.+?)\n- 类型[：:]\s*(.+?)\n- 位置[：:]\s*第?(\d+).*?\n- 描述[：:]\s*(.+?)\n- (?:建议|说明)[：:]\s*(.+?)(?=\n###|\n##|$)"

        for match in re.finditer(problem_pattern, section, re.DOTALL):
            _title = match.group(2).strip()
            issue_type = match.group(3).strip()
            chapter = int(match.group(4))
            description = match.group(5).strip()
            suggestion = match.group(6).strip()

            issues.append(
                ConsistencyIssue(
                    severity=severity,
                    issue_type=issue_type,
                    chapter=chapter,
                    description=description,
                    suggestion=suggestion,
                )
            )

        return issues

    def save_report(self, project_path: Path, report: ConsistencyReport) -> Path:
        """Save consistency report to file.

        Args:
            project_path: Path to project directory.
            report: ConsistencyReport to save.

        Returns:
            Path to saved report file.
        """
        reports_dir = project_path / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        report_path = (
            reports_dir
            / f"consistency_{report.start_chapter:04d}-{report.end_chapter:04d}.txt"
        )
        report_path.write_text(report.raw_report, encoding="utf-8")

        logger.info(f"Saved consistency report to: {report_path}")
        return report_path
