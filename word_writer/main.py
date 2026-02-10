#!/usr/bin/env python3
"""Main entry point for the Report Writer workflow."""

import sys
import os
import argparse
from pathlib import Path

from workflows.report_writer import ReportWriterWorkflow
from config import config


def main():
    """Run the Report Writer workflow."""
    parser = argparse.ArgumentParser(
        description="Report Writer - A workflow for processing Word documents with image analysis"
    )
    parser.add_argument("input_file", default="/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx",help="Input Word document to process")
    parser.add_argument(
        "-o",
        "--output",
        default="output.docx",
        help="Output Word document path (default: output.docx)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument(
        "--save-intermediate",
        metavar="DIR",
        help="Save intermediate results to directory",
    )

    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Error: Input file not found: {args.input_file}")
        sys.exit(1)

    if args.debug:
        config.DEBUG_MODE = True
        config.LOG_LEVEL = "DEBUG"

    if args.verbose:
        print(f"Processing: {args.input_file}")
        print(f"Output: {args.output}")

    try:
        workflow = ReportWriterWorkflow()
        result = workflow.run(args.input_file, args.output)

        if args.save_intermediate:
            workflow.save_intermediate_results(result, args.save_intermediate)

        if result.get("success"):
            if args.verbose:
                print(f"✓ Document generated successfully: {result.get('output_file')}")
                print(f"  Title: {result.get('title', 'N/A')}")
            return 0
        else:
            errors = result.get("errors", [])
            if args.verbose or args.debug:
                print(f"✗ Workflow failed with errors:")
                for error in errors:
                    print(f"  - {error}")
            return 1

    except Exception as e:
        if args.debug:
            import traceback

            traceback.print_exc()
        else:
            print(f"Error: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
