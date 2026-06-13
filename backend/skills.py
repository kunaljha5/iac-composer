"""Mapping from selected IaC tooling to the agent skills that should be installed.

When a project selects an IaC tool, the corresponding predefined skill is installed
via `npx skills add ...` so that the relevant coding style guides are followed during
later IaC generation phases.
"""
import shutil
import subprocess

from backend.config import ROOT_DIR

# Canonical IaC tooling options surfaced to the user.
IAC_TOOLS = ["cloudformation", "cdk", "terraform"]

# iac_tool -> skill definition. Tools without an entry (e.g. "cdk") have no
# predefined skill yet and are simply skipped during installation.
IAC_SKILLS: dict[str, dict[str, str]] = {
    "terraform": {
        "skill": "terraform-style-guide",
        "repo": "https://github.com/hashicorp/agent-skills",
        "description": "HashiCorp Terraform coding style guide and conventions.",
    },
    "cloudformation": {
        "skill": "aws-cloudformation",
        "repo": "https://github.com/aws/agent-toolkit-for-aws",
        "description": "AWS CloudFormation authoring guidance from the AWS agent toolkit.",
    },
}


def _command_for(spec: dict[str, str]) -> list[str]:
    return ["npx", "skills", "add", spec["repo"], "--skill", spec["skill"]]


def command_str(spec: dict[str, str]) -> str:
    return " ".join(_command_for(spec))


def required_skills(iac_tools: list[str]) -> list[dict]:
    """Return skill metadata for the selected tools that have a predefined skill."""
    skills = []
    for tool in iac_tools:
        spec = IAC_SKILLS.get(tool)
        if spec is None:
            continue
        skills.append(
            {
                "iac_tool": tool,
                "skill": spec["skill"],
                "repo": spec["repo"],
                "command": command_str(spec),
                "description": spec["description"],
            }
        )
    return skills


def install_skills(iac_tools: list[str]) -> list[dict]:
    """Run `npx skills add ...` for each selected tool that maps to a skill.

    Commands run from the project root so skills land in this repo's .claude/skills.
    Returns one result per skill; degrades gracefully if npx is unavailable.
    """
    results = []
    npx_available = shutil.which("npx") is not None
    for skill in required_skills(iac_tools):
        spec = IAC_SKILLS[skill["iac_tool"]]
        command = _command_for(spec)
        if not npx_available:
            results.append(
                {
                    "iac_tool": skill["iac_tool"],
                    "skill": skill["skill"],
                    "command": skill["command"],
                    "success": False,
                    "returncode": None,
                    "output": "npx not found on PATH. Install Node.js to enable skill installation.",
                }
            )
            continue
        try:
            proc = subprocess.run(
                command,
                cwd=ROOT_DIR,
                capture_output=True,
                text=True,
                timeout=300,
            )
            results.append(
                {
                    "iac_tool": skill["iac_tool"],
                    "skill": skill["skill"],
                    "command": skill["command"],
                    "success": proc.returncode == 0,
                    "returncode": proc.returncode,
                    "output": (proc.stdout + proc.stderr).strip(),
                }
            )
        except subprocess.TimeoutExpired:
            results.append(
                {
                    "iac_tool": skill["iac_tool"],
                    "skill": skill["skill"],
                    "command": skill["command"],
                    "success": False,
                    "returncode": None,
                    "output": "Command timed out after 300s.",
                }
            )
    return results
