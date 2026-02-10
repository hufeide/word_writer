# Report Writer Workflow

A comprehensive workflow for processing Word documents with image analysis using LangGraph and LLMs.

## Features

- **Document Parsing**: Parse Word documents with multi-level headings and images
- **Image Analysis**: Analyze flowchart diagrams using NVIDIA Nemotron API
- **Content Expansion**: Expand content based on image analysis and existing text
- **Content Refinement**: Refine content for consistency and accuracy
- **Document Generation**: Generate formatted Word documents

## Requirements

- Python 3.8+
- LangGraph
- python-docx
- NVIDIA Nemotron API access
- vLLM API access

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Edit `config.py` to configure API keys and endpoints:

```python
NEMOTRON_API_KEY = "your_api_key"
NEMOTRON_MODEL = "nvidia/nemotron-nano-12b-v2-vl"
NEMOTRON_BASE_URL = "https://integrate.api.nvidia.com/v1"

VLLM_BASE_URL = "http://192.168.1.212:8056"
```

## Usage

### Basic Usage

```bash
python main.py input.docx -o output.docx
```

### Advanced Usage

```bash
python main.py input.docx \
  -o output.docx \
  -v \
  --save-intermediate results/
```

### Programmatic Usage

```python
from workflows.report_writer import ReportWriterWorkflow

workflow = ReportWriterWorkflow()
result = workflow.run("input.docx", "output.docx")

if result.get("success"):
    print(f"Document generated: {result.get('output_file')}")
else:
    print(f"Errors: {result.get('errors')}")
```

## Project Structure

```
word_writer/
├── config.py                    # Configuration settings
├── requirements.txt             # Python dependencies
├── main.py                      # Entry point
├── utils/
│   └── api_clients.py           # API clients (Nemotron, vLLM)
├── document/
│   ├── __init__.py
│   ├── parser.py               # Document parsing
│   ├── formatter.py            # Content formatting
│   └── generator.py            # Document generation
├── agents/
│   ├── __init__.py
│   ├── image_analyzer.py       # Image analysis agent
│   ├── content_expander.py     # Content expansion agent
│   └── content_refiner.py      # Content refinement agent
└── workflows/
    ├── __init__.py
    └── report_writer.py        # Main workflow
```

## Workflow

1. **Parse Document**: Extract headings, paragraphs, and images
2. **Extract Images**: Identify and extract images from the document
3. **Analyze Images**: Use Nemotron API to analyze images (flowcharts, diagrams, charts)
4. **Expand Content**: Expand paragraphs using image analysis context
5. **Refine Content**: Improve consistency, accuracy, and readability
6. **Format Content**: Apply formatting rules to content
7. **Generate Document**: Create the output Word document

## Error Handling

The workflow handles errors gracefully:
- Failed API calls are retried up to 3 times
- Individual node failures don't stop the entire workflow
- Detailed error messages are collected and reported

## Parallel Processing

For large documents, sections can be processed in parallel by modifying the workflow to use `AsyncStateGraph`.

## License

MIT License
# word_writer
