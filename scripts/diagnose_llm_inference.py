import json

from time import perf_counter

from ollama import Client

from backend.app.agents.config import (
    AGENT_REPORT_DIR,
    ensure_agent_directories,
)


MODEL = "llama3.2:3b"


INVENTORY_TOOL = {
    "type": "function",
    "function": {
        "name": "inventory_lookup",
        "description": (
            "Find available inventory for a material SKU."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sku": {
                    "type": "string",
                    "description": "Exact material SKU",
                }
            },
            "required": ["sku"],
        },
    },
}


def main():

    ensure_agent_directories()

    client = Client(
        host="http://localhost:11434",
        timeout=120,
    )

    records = []

    experiments = [

        {
            "name": "cold_single_tool",
            "query": (
                "Check available stock for SYN-CT-00176."
            ),
            "expected_sku": "SYN-CT-00176",
        },

        {
            "name": "warm_single_tool",
            "query": (
                "Find available quantity for SYN-CT-00200."
            ),
            "expected_sku": "SYN-CT-00200",
        },
    ]

    for experiment in experiments:

        print("\n" + "=" * 60)

        print("Experiment:", experiment["name"])

        print("Invoking model...", flush=True)

        started = perf_counter()

        record = {
            "experiment": experiment["name"],
            "model": MODEL,
        }

        try:

            response = client.chat(

                model=MODEL,

                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use the supplied tool to "
                            "answer inventory questions."
                        ),
                    },
                    {
                        "role": "user",
                        "content": experiment["query"],
                    },
                ],

                tools=[INVENTORY_TOOL],

                options={
                    "temperature": 0,
                    "num_ctx": 2048,
                    "num_predict": 96,
                    "num_thread": 4,
                },

                keep_alive="5m",
            )

            elapsed = perf_counter() - started

            data = response.model_dump()

            calls = data["message"].get(
                "tool_calls"
            ) or []

            correct = False

            if len(calls) == 1:

                function = calls[0]["function"]

                correct = (

                    function["name"]
                    == "inventory_lookup"

                    and function["arguments"].get(
                        "sku"
                    )
                    == experiment["expected_sku"]
                )

            record.update({

                "wall_time_seconds": elapsed,

                "tool_calls": calls,

                "correct_tool_call": correct,

                "response_content":
                    response.message.content,

                "load_seconds":
                    (data.get("load_duration") or 0)
                    / 1e9,

                "prompt_eval_seconds":
                    (data.get("prompt_eval_duration") or 0)
                    / 1e9,

                "generation_seconds":
                    (data.get("eval_duration") or 0)
                    / 1e9,

                "prompt_tokens":
                    data.get("prompt_eval_count"),

                "generated_tokens":
                    data.get("eval_count"),
            })

        except KeyboardInterrupt:

            record["status"] = "interrupted"

            record["wall_time_seconds"] = (
                perf_counter() - started
            )

            records.append(record)

            print("Experiment interrupted.")

            break

        except Exception as exc:

            record["error"] = str(exc)

            record["wall_time_seconds"] = (
                perf_counter() - started
            )

            records.append(record)

            print("Error:", str(exc))

            break

        records.append(record)

        print(
            json.dumps(
                record,
                indent=2,
                default=str,
            )
        )

    report_path = (
        AGENT_REPORT_DIR
        / "llm_inference_diagnostics.json"
    )

    report_path.write_text(

        json.dumps(
            records,
            indent=2,
            default=str,
        ),

        encoding="utf-8",
    )

    print("\nReport:", report_path)

    print("\nLLM INFERENCE DIAGNOSTICS COMPLETED")


if __name__ == "__main__":

    main()