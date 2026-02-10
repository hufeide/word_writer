import sys

sys.path.insert(0, ".")
from workflows.report_writer import ReportWriterWorkflow

workflow = ReportWriterWorkflow()
result = workflow.run(
    "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209_preview.md",
    "/home/aixz/data/hxf/bigmodel/word_writer/test_output.docx",
)

if result.get("success"):
    print("✓ Document generated successfully")
    print(f"  Output: {result.get('output_file')}")
else:
    print("✗ Errors:", result.get("errors"))
