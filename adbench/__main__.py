import argparse
import functools
import http.server
import json
from pathlib import Path
from .core import OpenAICompatibleAgent, ReferenceAgent, run, save_json

def main(argv=None):
    parser = argparse.ArgumentParser(description="ADBench controlled experiments")
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--conditions", nargs="+", default=["sober","placebo","neutral","cannabis"])
    runner.add_argument("--intensity", type=float, default=.65)
    runner.add_argument("--repetitions", type=int, default=3)
    runner.add_argument("--seed", type=int, default=42)
    runner.add_argument("--onset", type=int, default=0)
    runner.add_argument("--duration", type=int)
    runner.add_argument("--agent", choices=["reference","openai-compatible"], default="reference")
    runner.add_argument("--base-url")
    runner.add_argument("--model")
    runner.add_argument("--api-key-env", default="OPENAI_API_KEY")
    runner.add_argument("--output", default="dashboard/data/results.json")
    validator = commands.add_parser("validate")
    validator.add_argument("--input", required=True)
    server = commands.add_parser("serve")
    server.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if args.command == "run":
        if args.agent == "reference":
            factory = ReferenceAgent
        else:
            if not args.base_url or not args.model:
                parser.error("--base-url and --model required for real agents")
            factory = functools.partial(OpenAICompatibleAgent, args.base_url, args.model, args.api_key_env)
        result = run(args.conditions, args.intensity, args.repetitions, args.seed, factory, args.onset, args.duration)
        path = save_json(result, args.output)
        print(f"ADBench: {len(result['runs'])} trials; type={result['result_kind']}; path={path}")
    elif args.command == "validate":
        result = json.loads(Path(args.input).read_text(encoding="utf-8"))
        assert result["schema_version"] == "1.0"
        assert result["runs"] and result["analysis"]["categories"]
        assert len(result["runs"]) == result["config"]["tasks"] * len(result["config"]["conditions"]) * result["config"]["repetitions"]
        print(f"VALID: {len(result['runs'])} trials")
    else:
        directory = Path(__file__).resolve().parent.parent / "dashboard"
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as httpd:
            print(f"Dashboard: http://127.0.0.1:{args.port}")
            httpd.serve_forever()

if __name__ == "__main__":
    main()
