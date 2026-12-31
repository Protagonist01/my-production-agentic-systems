"""Portable development commands. Requires Python 3.12+ and uv on PATH."""

import argparse
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKS = ("lock", "lint", "format-check", "types", "imports", "test")
RELEASE_COMMANDS = ("eval-record", "eval-compare", "eval-release")
SERVICE_COMMANDS = {
    "db-up": "up",
    "db-status": "status",
    "db-down": "down",
    "db-destroy": "destroy",
    "trial-create": "trial-create",
    "trial-reset": "trial-reset",
    "trial-drop": "trial-drop",
}


def uv_command(command: str, executable: str) -> list[str]:
    """One argument map for individual checks and the aggregate check command."""
    run = [executable, "run", "--locked", "--all-packages", "--link-mode", "copy"]
    sources = [
        "dev.py",
        "ci_checks.py",
        "service_method_readback.py",
        "cfpb_public_feed.py",
        "cfpb_operations_exercise.py",
        "amount_source_research.py",
        "olist_diagnostics.py",
        "olist_diagnostic_readback.py",
        "olist_profiling.py",
        "olist_profiled_runtime.py",
        "olist_backup_catalog.py",
        "olist_remote_recovery.py",
        "olist_routing_baseline.py",
        "olist_demo_acceptance.py",
        "olist_demo_evaluation.py",
        "olist_demo_planner.py",
        "olist_demo_host.py",
        "olist_azure_staging.py",
        "olist_azure_bootstrap.py",
        "olist_demo_budget_readback.py",
        "olist_demo_study.py",
        "olist_demo_capture.py",
        "olist_demo_continuation.py",
        "olist_demo_resilience_study.py",
        "olist_demo_semantic_v2.py",
        "olist_demo_worker.py",
        "olist_demo_fixtures.py",
        "olist_demo_recovery.py",
        "supply_diagnostics.py",
        "supply_adaptive.py",
        "supply_adaptive_study.py",
        "supply_report_pilot.py",
        "supply_reports.py",
        "supply_reliability.py",
        "supply_loss_review.py",
        "supply_reliability_study.py",
        "supply_feedback_study.py",
        "supply_feedback_delivery.py",
        "supply_trust.py",
        "supply_trust_study.py",
        "supply_trust_comparison.py",
        "supply_probe_study.py",
        "supply_freeze_study.py",
        "supply_agent.py",
        "supply_pool.py",
        "supply_cloud_store.py",
        "supply_azure.py",
        "supply_phase3.py",
        "supply_profiling.py",
        "supply_profiled_runtime.py",
        "supply_scorecard.py",
        "revenue_assessment.py",
        "revenue_evaluation.py",
        "revenue_profiling.py",
        "revenue_profiled_runtime.py",
        "revenue_protocol.py",
        "revenue_contractnli.py",
        "revenue_diagnostics.py",
        "revenue_billing_paths.py",
        "revenue_demo.py",
        "revenue_demo_web.py",
        "revenue_demo_cli.py",
        "prior_auth_intake.py",
        "prior_auth_documents.py",
        "prior_auth_profiling.py",
        "prior_auth_pipeline.py",
        "prior_auth_store.py",
        "prior_auth_scorecards.py",
        "prior_auth_sandbox.py",
        "prior_auth_demo.py",
        "prior_auth_diagnostics.py",
        "prior_auth_operator.py",
        "prior_auth_intake_readback.py",
        "prior_auth_operator_rules.py",
        "prior_auth_operator_comparison.py",
        "prior_auth_pas.py",
        "prior_auth_recovery.py",
        "prior_auth_parser_isolation.py",
        "prior_auth_parser_worker.py",
        "containers/prior-auth-parser/build.py",
        "prior_auth_payer_desk.py",
        "prior_auth_complete_citations.py",
        "prior_auth_demo_runtime.py",
        "prior_auth_live_gateway.py",
        "prior_auth_live_console.py",
        "prior_auth_live_draft.py",
        "prior_auth_demo_regression.py",
        "prior_auth_reference_service.py",
        "docs/evaluation/check_prior_auth_reference_container.py",
        "prior_auth_demo_fixtures.py",
        "prior_auth_evidence_cards.py",
        "prior_auth_demo_web.py",
        "prior_auth_demo_console.py",
        "prior_auth_reference_method.py",
        "prior_auth_study_draft.py",
        "prior_auth_study_budget.py",
        "prior_auth_study_run.py",
        "prior_auth_study_readback.py",
        "docs/evaluation/check_prior_auth_pas.py",
        "docs/evaluation/check_prior_auth_isolation.py",
        "docs/evaluation/check_prior_auth_native.py",
        "docs/evaluation/run_olist_diagnostic_baselines.py",
        "docs/evaluation/read_olist_diagnostic_baselines.py",
        "docs/evaluation/run_cfpb_diagnostic_baselines.py",
        "docs/evaluation/read_cfpb_diagnostic_baselines.py",
        "docs/evaluation/prepare_cfpb_mapping_draft.py",
        "docs/evaluation/prepare_cfpb_input_packet.py",
        "docs/evaluation/olist_conservative_experiment.py",
        "docs/evaluation/olist_native_intent_readiness.py",
        "docs/evaluation/olist_licensed_amount_audit.py",
        "docs/evaluation/olist_semantic_candidate.py",
        "docs/evaluation/olist_semantic_controls.py",
        "docs/evaluation/run_olist_semantic_comparison.py",
        "docs/evaluation/read_olist_semantic_comparison.py",
        "harness",
        "projects",
        "tests",
    ]
    commands = {
        "setup": [executable, "sync", "--locked", "--all-packages", "--link-mode", "copy"],
        "lock": [executable, "lock", "--check"],
        "lint": [*run, "python", "-m", "ruff", "check", *sources],
        "format-check": [*run, "python", "-m", "ruff", "format", "--check", *sources],
        "types": [*run, "python", "-m", "mypy"],
        "imports": [*run, "lint-imports", "--no-cache"],
        "test": [*run, "python", "-m", "pytest", "-q"],
        "build": [executable, "build", "--all-packages"],
        "audit": [*run, "python", "ci_checks.py", "audit"],
        "integration-check": [
            *run,
            "python",
            "-m",
            "agent_harness.integration_smoke",
            "offline",
            "--root",
            str(ROOT),
        ],
        "integration-live": [
            *run,
            "python",
            "-m",
            "agent_harness.integration_smoke",
            "live",
            "--root",
            str(ROOT),
        ],
        "db-check": [
            *run,
            "python",
            "-m",
            "pytest",
            "-q",
            "tests/integration",
            "-o",
            "addopts=--strict-config --strict-markers",
        ],
        "trace-check": [
            *run,
            "python",
            "-m",
            "agent_harness.trace_probe",
            "--root",
            str(ROOT),
        ],
    }
    return commands[command]


def execute(arguments: Sequence[str]) -> int:
    """Run in this checkout; no shell quoting, activation or current-directory dependency."""
    try:
        return subprocess.run(list(arguments), cwd=ROOT, check=False).returncode
    except OSError as error:
        print(f"Could not start command: {error}", file=sys.stderr)
        return 1


def source_revision() -> str:
    """A dirty checkout must not claim that its executed source equals clean HEAD."""
    git = shutil.which("git")
    if git is None:
        raise ValueError("Git is unavailable; example requires --code-revision for source exports.")
    head = subprocess.run(
        [git, "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    status = subprocess.run(
        [git, "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if head.returncode or status.returncode or not head.stdout.strip():
        raise ValueError("Cannot determine source revision; supply --code-revision explicitly.")
    return head.stdout.strip() + ("+dirty" if status.stdout.strip() else "")


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] in RELEASE_COMMANDS:
        uv = shutil.which("uv")
        if uv is None:
            print("uv is unavailable on PATH. See README setup prerequisites.", file=sys.stderr)
            return 1
        return execute(
            [
                uv,
                "run",
                "--locked",
                "--all-packages",
                "--link-mode",
                "copy",
                "python",
                "-m",
                "agent_harness.release_cli",
                *arguments,
            ]
        )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "setup",
            *CHECKS,
            "check",
            "build",
            "audit",
            "integration-check",
            "integration-live",
            "trace-check",
            "telemetry-check",
            "gateway-live",
            "eval-replay",
            "scorecard",
            "example",
            *RELEASE_COMMANDS,
            *SERVICE_COMMANDS,
            "db-check",
        ],
    )
    parser.add_argument(
        "--code-revision",
        help="Explicit reporter/example source identifier when Git is unavailable",
    )
    parser.add_argument("--trial", help="Trial identity for trial-create/reset/drop")
    parser.add_argument("--confirm-workspace", help="Exact workspace identity for db-destroy")
    report_paths = (
        "manifest",
        "manifest-pin",
        "journal",
        "report-policy",
        "output",
        "fault-plan",
        "baseline-journal",
    )
    for name in report_paths:
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--baseline-sha256")
    args = parser.parse_args(argv)
    report_values = [getattr(args, name.replace("-", "_")) for name in report_paths]
    if args.command != "scorecard" and (
        any(v is not None for v in report_values) or args.baseline_sha256 is not None
    ):
        parser.error("report flags require scorecard")
    if args.command == "scorecard":
        if any(
            getattr(args, name) is None
            for name in ("manifest", "manifest_pin", "journal", "report_policy", "output")
        ):
            parser.error(
                "scorecard requires manifest, manifest-pin, journal, report-policy and output"
            )
        if (args.baseline_journal is None) != (args.baseline_sha256 is None):
            parser.error("baseline-journal and baseline-sha256 must be paired")
    if args.code_revision is not None and args.command not in (
        "example",
        "gateway-live",
        "eval-replay",
        "telemetry-check",
        "scorecard",
    ):
        parser.error(
            "--code-revision requires example/gateway-live/eval-replay/telemetry-check/scorecard"
        )
    if args.command.startswith("trial-") != (args.trial is not None):
        parser.error("--trial is required only for trial commands")
    if args.confirm_workspace is not None and args.command != "db-destroy":
        parser.error("--confirm-workspace is only supported by db-destroy")
    uv = shutil.which("uv")
    if uv is None:
        print("uv is unavailable on PATH. See README setup prerequisites.", file=sys.stderr)
        return 1
    if args.command == "scorecard":
        try:
            revision = args.code_revision if args.code_revision is not None else source_revision()
            if not revision.strip():
                raise ValueError("--code-revision must not be empty")
        except (ValueError, OSError) as error:
            print(str(error), file=sys.stderr)
            return 1
        arguments = [
            uv,
            "run",
            "--locked",
            "--all-packages",
            "--link-mode",
            "copy",
            "python",
            "-m",
            "agent_harness.scorecard_cli",
            "--code-revision",
            revision,
        ]
        for name in report_paths:
            value = getattr(args, name.replace("-", "_"))
            if value is not None:
                arguments.extend(["--" + name, str(value)])
        if args.baseline_sha256 is not None:
            arguments.extend(["--baseline-sha256", args.baseline_sha256])
        return execute(arguments)
    if args.command in SERVICE_COMMANDS:
        arguments = [
            uv,
            "run",
            "--locked",
            "--all-packages",
            "--link-mode",
            "copy",
            "python",
            "-m",
            "agent_harness.local_services",
            SERVICE_COMMANDS[args.command],
            "--root",
            str(ROOT),
        ]
        if args.trial is not None:
            arguments.extend(["--trial", args.trial])
        if args.confirm_workspace is not None:
            arguments.extend(["--confirm-workspace", args.confirm_workspace])
        return execute(arguments)
    if args.command in ("example", "gateway-live", "eval-replay", "telemetry-check"):
        try:
            revision = args.code_revision if args.code_revision is not None else source_revision()
            if not revision.strip():
                raise ValueError("--code-revision must not be empty")
        except (ValueError, OSError) as error:
            print(str(error), file=sys.stderr)
            return 1
        return execute(
            [
                uv,
                "run",
                "--locked",
                "--all-packages",
                "--link-mode",
                "copy",
                "python",
                "-m",
                {
                    "example": "agent_harness.offline_example",
                    "gateway-live": "agent_harness.gateway_probe",
                    "eval-replay": "agent_harness.replay_example",
                    "telemetry-check": "agent_harness.telemetry_probe",
                }[args.command],
                "--code-revision",
                revision,
                *(
                    ["--lockfile", str(ROOT / "uv.lock")]
                    if args.command in ("example", "eval-replay")
                    else ["--root", str(ROOT)]
                ),
            ]
        )
    steps = CHECKS if args.command == "check" else (args.command,)
    for step in steps:
        print(f"Running {step}", flush=True)
        result = execute(uv_command(step, uv))
        if result:
            return result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
