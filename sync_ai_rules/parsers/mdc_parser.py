#!/usr/bin/env python3
"""
MDC Parser plugin - parses .mdc files with YAML frontmatter.
"""

import os
import re
from typing import Any, Dict, List, Optional

import yaml

from sync_ai_rules.core.parser_interface import InputParser
from sync_ai_rules.core.rule_metadata import RuleMetadata


class MDCParser(InputParser):
    """Parser for .mdc files with YAML frontmatter."""

    @property
    def name(self) -> str:
        return "mdc"

    @property
    def source_directories(self) -> List[str]:
        """MDC parser scans .cursor/rules/ directory."""
        return [".cursor/rules"]

    def can_parse(self, file_path: str) -> bool:
        return file_path.endswith(".mdc")

    def parse(self, file_path: str, context: Dict[str, Any]) -> Optional[RuleMetadata]:
        """Parse an .mdc file and return standardized metadata."""
        try:
            with open(file_path, encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            return None

        # Extract frontmatter
        frontmatter, body = self._extract_frontmatter(content)

        # Use defaults for missing fields
        description = ""
        globs = []
        always_apply = False

        if frontmatter:
            description = frontmatter.get("description", "")
            globs = frontmatter.get("globs", [])
            always_apply = frontmatter.get("alwaysApply", False)

        # Ensure globs is a list; Cursor stores them as a comma-separated string
        if isinstance(globs, str):
            globs = [g.strip() for g in globs.split(",") if g.strip()]
        elif not isinstance(globs, list):
            globs = []

        # Generate title from filename
        filename = os.path.basename(file_path)
        title = self._kebab_to_title_case(filename)

        return RuleMetadata(
            file_path=file_path,
            relative_path=context.get("relative_path", file_path),
            title=title,
            description=description,
            scope_patterns=globs,
            always_apply=always_apply,
            category=context.get("category", "root"),
            metadata={"frontmatter": frontmatter} if frontmatter else {},
            raw_content=content,
        )

    def _extract_frontmatter(self, content: str) -> tuple[Optional[Dict], str]:
        """Extract YAML frontmatter from content."""
        pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
        match = re.match(pattern, content, re.DOTALL)

        if not match:
            return None, content

        frontmatter_str = match.group(1)
        remaining_content = match.group(2)

        try:
            frontmatter = yaml.safe_load(frontmatter_str)
        except yaml.YAMLError:
            return None, content
        # A leading "---" block that is plain text or a list (e.g. a horizontal
        # rule) is not frontmatter.
        if frontmatter is not None and not isinstance(frontmatter, dict):
            return None, content
        return frontmatter, remaining_content

    def _kebab_to_title_case(self, kebab_str: str) -> str:
        """Convert kebab-case filename to Title Case."""
        if kebab_str.endswith(".mdc"):
            kebab_str = kebab_str[:-4]

        words = kebab_str.split("-")
        return " ".join(word.capitalize() for word in words)
