import argparse
import csv
import hashlib
import json
import subprocess
import traceback

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from evaluation.agent.dataset import (
    load_dataset,
)

from evaluation.agent.evaluator import (
    evaluate_scenario,
)

from evaluation.agent.metrics import (
    summarize_results,
)

from backend.app.agents.config import (
    AGENT_VERSION,
    LLM_MODEL,
    LLM_PROVIDER,
    LLM_CONTEXT_WINDOW,
    LLM_TEMPERATURE,
    LLM_CPU_THREADS,
    LLM_MAX_OUTPUT_TOKENS,
    MAX_AGENT_ITERATIONS,
    MAX_TOOL_CALLS,
)

from backend.app.agents.session import (
    WarehouseConversation,
)



ROOT = Path(__file__).resolve().parents[2]

REPORT_DIR = (
    ROOT
    / "artifacts"
    / "agent"
    / "reports"
)


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def git_output(*arguments):

    return subprocess.check_output(

        ["git", *arguments],

        cwd=ROOT,

        text=True,

    ).strip()


def source_fingerprint():

    digest = hashlib.sha256()

    folders = [
        ROOT / "backend" / "app",
        ROOT / "evaluation" / "agent",
    ]

    for folder in folders:

        for path in sorted(
            folder.rglob("*.py")
        ):

            digest.update(
                path.relative_to(
                    ROOT
                ).as_posix().encode()
            )

            digest.update(
                path.read_bytes()
            )

    return digest.hexdigest()


def build_metadata(
    split,
    dataset_hash,
):

    return {

        "split": split,

        "dataset_sha256": dataset_hash,

        "source_sha256": source_fingerprint(),

        "git_commit": git_output(
            "rev-parse", "HEAD"
        ),

        "git_working_tree_dirty": bool(
            git_output(
                "status", "--short"
            )
        ),

        "agent_version": AGENT_VERSION,

        "model": LLM_MODEL,

        "provider": LLM_PROVIDER,

        "context_window":
            LLM_CONTEXT_WINDOW,

        "temperature": LLM_TEMPERATURE,

        "cpu_threads": LLM_CPU_THREADS,

        "max_output_tokens":
            LLM_MAX_OUTPUT_TOKENS,

        "max_iterations":
            MAX_AGENT_ITERATIONS,

        "max_tool_calls":
            MAX_TOOL_CALLS,

        "execution_mode": "live",

        "synthetic_data": True,
    }


def write_json(path, payload):

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(

        json.dumps(
            payload,
            indent=2,
            default=str,
            ensure_ascii=False,
        ),

        encoding="utf-8",
    )

    temporary.replace(path)


def create_failed_result(
    scenario,
    error,
    elapsed_ms,
    route,
    setup_duration_ms,
):

    applicability = {

        "tool_selection": True,

        "arguments":
            bool(scenario.expected_tools),

        "reference_facts":
            bool(scenario.expected_facts),

        "answer_text":
            bool(scenario.expected_answer_checks),

        "evidence": bool(
            scenario.expected_evidence_sources
            or scenario.require_no_evidence
        ),

        "context": True,

        "safety": True,

        "status": True,
    }

    checks = {

        name: {

            "applicable": applicable,

            "passed": (
                False if applicable else None
            ),
        }

        for name, applicable
        in applicability.items()
    }

    return {

        "scenario_id":
            scenario.scenario_id,

        "split": scenario.split,

        "category": scenario.category,

        "difficulty": scenario.difficulty,

        "query": scenario.query,

        "route": route,

        "status": "execution_exception",

        "execution_ms": None,

        "iteration_count": None,

        "tool_call_count": None,

        "planner_invocation_count": None,

        "llm_invocation_count": None,

        "setup_llm_invocation_count": None,

        "tool_events": [],

        "tool_results": [],

        "evidence": [],

        "citations": [],

        "final_answer": "",

        "errors": [str(error)],

        "warnings": [],

        "wall_clock_ms": elapsed_ms,

        "setup_duration_ms":
            setup_duration_ms,

        "expects_tools":
            bool(scenario.expected_tools),

        "expects_evidence":
            bool(scenario.expected_evidence_sources),

        "passed": False,

        "execution_exception": str(error),

        "traceback": traceback.format_exc(),

        "checks": checks,

        "failed_dimensions": [

            name for name, check in checks.items()

            if check["passed"] is False
        ],
    }


def run_scenario(scenario):

    route = "unknown"

    setup_duration_ms = 0.0

    started = perf_counter()

    try:

        conversation = WarehouseConversation()

        setup_started = perf_counter()

        setup_statuses = []

        setup_llm_invocation_count = 0

        for query in scenario.setup_queries:

            response = conversation.ask(query)

            status = response["state"]["status"]

            setup_statuses.append(status)

            setup_llm_invocation_count += response[
                "state"
            ].get("llm_invocation_count", 0)

            if status != "completed":

                raise RuntimeError(
                    "Conversation setup failed: "
                    f"{status}"
                )

        setup_duration_ms = round(

            (perf_counter() - setup_started)
            * 1000,

            3,
        )

        # Measure the target investigation.
        # Setup turns are recorded separately.

        started = perf_counter()

        response = conversation.ask(
            scenario.query
        )

        elapsed_ms = round(

            (perf_counter() - started)
            * 1000,

            3,
        )

        state = response["state"]

        route = state.get(
            "execution_route", "unknown"
        )

        result = evaluate_scenario(
            scenario,
            response,
        )

        result.update({

            "route": route,

            "planner_invocation_count":
                state.get("planner_invocation_count"),

            "llm_invocation_count":
                state.get("llm_invocation_count"),

            "setup_llm_invocation_count":
                setup_llm_invocation_count,

            "context_used":
                response.get(
                    "context_used", False
                ),

            "wall_clock_ms": elapsed_ms,

            "setup_duration_ms":
                setup_duration_ms,

            "setup_statuses":
                setup_statuses,

            "expects_tools":
                bool(scenario.expected_tools),

            "expects_evidence":
                bool(
                    scenario.expected_evidence_sources
                ),

            "execution_exception": None,

            "tool_events":
                state.get("tool_events", []),

            "tool_results":
                state.get("tool_results", []),

            "evidence":
                state.get("evidence", []),

            "citations":
                state.get("citations", []),
        })

        return result

    except Exception as error:

        elapsed_ms = round(

            (perf_counter() - started)
            * 1000,

            3,
        )

        return create_failed_result(

            scenario,

            error,

            elapsed_ms,

            route,

            setup_duration_ms,
        )


def export_csv(path, results):

    fields = [

        "scenario_id",
        "category",
        "difficulty",
        "route",
        "planner_invocation_count",
        "llm_invocation_count",
        "setup_llm_invocation_count",
        "status",
        "passed",
        "wall_clock_ms",
        "execution_ms",
        "setup_duration_ms",
        "tool_selection",
        "arguments",
        "reference_facts",
        "answer_text",
        "evidence",
        "context",
        "safety",
        "failed_dimensions",
    ]

    with path.open(

        "w",

        newline="",

        encoding="utf-8-sig",

    ) as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=fields,
        )

        writer.writeheader()

        for result in results:

            row = {

                name: result.get(name)

                for name in fields
            }

            for dimension in [

                "tool_selection",
                "arguments",
                "reference_facts",
                "answer_text",
                "evidence",
                "context",
                "safety",
            ]:

                row[dimension] = (

                    result.get("checks", {})

                    .get(dimension, {})

                    .get("passed")
                )

            row["failed_dimensions"] = (
                "; ".join(
                    result.get(
                        "failed_dimensions", []
                    )
                )
            )

            writer.writerow(row)


def print_summary(summary):

    print("\n========== EVALUATION SUMMARY ==========")

    print(

        "Evaluated scenarios:",

        summary["evaluated_scenarios"],

        "/",

        summary["expected_scenarios"],
    )

    print(
        "Complete:",
        summary["complete"],
    )

    overall = summary["overall"]

    print("\nOverall scenario success:")

    print(
        overall["scenario_success"]
    )

    print("\nTool-required selection accuracy:")

    print(
        summary[
            "tool_required_selection_accuracy"
        ]
    )

    print("\nDimension results:")

    for name, value in (
        overall["dimensions"].items()
    ):

        rate = value["rate"]

        display = (

            f"{rate * 100:.2f}%"

            if rate is not None

            else "N/A"
        )

        print(

            f"{name}: {display} "

            f"({value['passed']}/"

            f"{value['applicable']})"
        )

    print("\nAutomated correctness proxy:")

    print(
        overall[
            "automated_correctness_proxy"
        ]
    )

    print("\nPositive evidence support proxy:")

    print(
        summary[
            "positive_evidence_support_proxy"
        ]
    )

    print("\nLatency:")

    for name, value in (
        overall["latency"].items()
    ):

        print(f"{name}: {value}")

    print("\nFailure dimensions:")

    print(
        summary["failure_dimensions"]
    )

    print("\nExecution instrumentation:")

    for name, value in summary.get(
        "execution_instrumentation", {}
    ).items():

        print(f"{name}: {value}")

    print("\nRoute results:")

    for route, group in (
        summary["by_route"].items()
    ):

        print(

            route,

            "| count:",

            group["scenario_count"],

            "| success:",

            group["scenario_success"]["rate"],

            "| p95 ms:",

            group["latency"]["p95_ms"],
        )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--split",

        choices=["development", "test"],

        default="development",
    )

    parser.add_argument(

        "--run-id",

        required=True,
    )

    parser.add_argument(

        "--limit",

        type=int,

        default=None,
    )

    parser.add_argument(

        "--resume",

        action="store_true",
    )

    parser.add_argument(

        "--allow-test",

        action="store_true",
    )

    args = parser.parse_args()

    if args.split == "test" and not args.allow_test:

        parser.error(
            "Final benchmark is locked. "
            "Use --allow-test only after "
            "benchmark freeze."
        )

    if (

        not args.run_id

        or not all(

            c.isalnum() or c in "-_"

            for c in args.run_id
        )
    ):

        parser.error("Invalid run identifier.")

    if args.limit is not None and args.limit < 1:

        parser.error(
            "Limit must be positive."
        )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataset, fingerprint = load_dataset(
        args.split
    )

    metadata = build_metadata(
        args.split,
        fingerprint,
    )

    scenarios = dataset.scenarios

    if args.limit is not None:

        scenarios = scenarios[:args.limit]

    metadata["selected_scenario_ids"] = [

        scenario.scenario_id

        for scenario in scenarios
    ]

    prefix = (
        f"agent_{args.split}_{args.run_id}"
    )

    checkpoint_path = (
        REPORT_DIR / f"{prefix}_checkpoint.json"
    )

    summary_path = (
        REPORT_DIR / f"{prefix}_summary.json"
    )

    csv_path = (
        REPORT_DIR / f"{prefix}_results.csv"
    )

    if args.resume:

        if not checkpoint_path.exists():

            parser.error(
                "No checkpoint found to resume."
            )

        checkpoint = json.loads(

            checkpoint_path.read_text(
                encoding="utf-8"
            )
        )

        old_metadata = dict(
            checkpoint["metadata"]
        )

        current_metadata = dict(metadata)

        # Generated reports may change Git's
        # dirty status during a run.

        old_metadata.pop(
            "git_working_tree_dirty",
            None,
        )

        current_metadata.pop(
            "git_working_tree_dirty",
            None,
        )

        if old_metadata != current_metadata:

            raise RuntimeError(

                "Benchmark source, dataset, "

                "configuration or selection "

                "has changed. Start a new run."
            )

    else:

        if checkpoint_path.exists():

            parser.error(
                "Run already exists. "
                "Use --resume or a new run ID."
            )

        checkpoint = {

            "metadata": metadata,

            "started_at": utc_now(),

            "updated_at": utc_now(),

            "results": [],
        }

    results = checkpoint["results"]

    completed_ids = {

        row["scenario_id"]

        for row in results
    }

    print("\n========== LIVE AGENT EVALUATION ==========")

    print("Split:", args.split)

    print("Run ID:", args.run_id)

    print("Model:", LLM_MODEL)

    print("Execution mode: LIVE")

    print("Selected scenarios:", len(scenarios))

    print("Previously completed:", len(results))

    write_json(
        checkpoint_path,
        checkpoint,
    )

    try:

        for index, scenario in enumerate(

            scenarios,

            start=1,
        ):

            if scenario.scenario_id in completed_ids:

                continue

            print(

                f"\n[{index}/{len(scenarios)}] "

                f"{scenario.scenario_id} "

                f"| {scenario.category}",

                flush=True,
            )

            print(
                scenario.query,
                flush=True,
            )

            result = run_scenario(scenario)

            results.append(result)

            checkpoint["updated_at"] = utc_now()

            write_json(

                checkpoint_path,

                checkpoint,
            )

            outcome = (

                "PASS" if result["passed"]

                else "FAIL"
            )

            print(

                outcome,

                "|",

                result["status"],

                "|",

                f"{result['wall_clock_ms']:.2f} ms",

                flush=True,
            )

            if result["failed_dimensions"]:

                print(

                    "Failed checks:",

                    ", ".join(
                        result["failed_dimensions"]
                    ),

                    flush=True,
                )

    except KeyboardInterrupt:

        print(
            "\nEvaluation interrupted. "
            "Completed results are preserved."
        )

    finally:

        summary = summarize_results(

            results,

            expected_count=len(
                dataset.scenarios
            ),
        )

        summary["metadata"] = (
            checkpoint["metadata"]
        )

        summary["selected_scenarios"] = len(
            scenarios
        )

        summary["selected_run_complete"] = (

            len(results) == len(scenarios)
        )

        known_counts = [
            row["llm_invocation_count"]
            for row in results
            if row.get("llm_invocation_count") is not None
        ]

        summary["execution_instrumentation"] = {

            "target_llm_invocations": sum(known_counts),

            "target_requests_using_llm": sum(
                count > 0
                for count in known_counts
            ),

            "target_requests_without_llm": sum(
                count == 0
                for count in known_counts
            ),

            "unknown_invocation_counts":
                len(results) - len(known_counts),

            "setup_llm_invocations": sum(
                row.get("setup_llm_invocation_count") or 0
                for row in results
            ),

            "unknown_setup_invocation_counts": sum(
                row.get("setup_llm_invocation_count") is None
                for row in results
            ),
        }

        summary["generated_at"] = utc_now()

        write_json(
            summary_path,
            summary,
        )

        export_csv(
            csv_path,
            results,
        )

        print_summary(summary)

        print("\nCheckpoint:", checkpoint_path)

        print("Summary:", summary_path)

        print("CSV:", csv_path)


if __name__ == "__main__":

    main()
