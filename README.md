
# AZ4C Campus Assignment – Level 4: HR Policy Assistant

## Project Overview

The HR Policy Assistant is a Python-based question-answering system developed for the AZ4C Campus Assignment, Level 4.

The project addresses a common HR problem: employees often need information from a long employee handbook about leave policies, work-from-home rules, travel allowances, notice periods and other company policies.

Instead of manually searching the handbook, employees can ask questions in natural language and receive answers based on the handbook.

### Business Problem

Tarangini Softworks has 1,200 employees and an employee handbook containing multiple chapters, numbered sections, tables and appendices.

HR regularly receives questions such as:

- How many earned leaves do I get?
- Can I work from home on Friday?
- What is the hotel allowance limit?
- What is the notice period during probation?

The objective is to build an assistant that retrieves the relevant handbook information and provides reliable, traceable answers.

## Project Objectives

1. Answer questions using only the employee handbook.
2. Retrieve the most relevant policy section.
3. Include the section number in every supported answer.
4. Avoid generating unsupported or misleading information.
5. Respond with "Please ask HR" when the handbook does not contain sufficient information.
6. Handle exceptions, calculations, multiple conditions and outdated policies.

## Technologies Used

- Python 3.10+
- Regular Expressions
- Keyword-based Retrieval
- Pytest
- OpenAI-compatible LLM integration (optional)
- Git and GitHub

## Project Structure

```text
AZ4C-CAMPUS-L4-HR-Assistant/
│
├── assistant/
│   ├── __init__.py
│   ├── parser.py
│   ├── retriever.py
│   ├── qa.py
│   └── llm.py
│
├── data/
│   ├── generate.py
│   ├── handbook.md          # Generated locally
│   └── sample_qa.json       # Generated locally
│
├── tests/
│   ├── test_custom_evaluation.py
│   ├── test_llm_integration.py
│   ├── test_phase2_qa.py
│   ├── test_parser.py
│   └── test_sample.py
│
├── .gitignore
├── README.md
├── RESEARCH.md
└── requirements.txt
```

## How the Assistant Works

The assistant follows a handbook-based question-answering process.

1. **Handbook Loading:** Reads the employee handbook using `load_handbook()`.
2. **Parsing:** Identifies policy sections and preserves their section numbers and headings.
3. **Retrieval:** Uses keyword matching and section-specific selection to identify relevant policy content.
4. **Answer Processing:** Extracts relevant policy information and handles supported calculations, exceptions and cross-references.
5. **Response Validation:** Checks whether the handbook contains enough information to answer.
6. **Final Answer:** Returns the answer along with its corresponding policy section, or asks the employee to contact HR.

## Key Features

- Section-based handbook retrieval.
- Dynamic extraction of policy values.
- Policy-specific question handling.
- Support for differently phrased questions.
- Handling of multiple policy conditions.
- Calculation and allowance clarification.
- Current-policy prioritization over superseded policies.
- Refusal of unsupported questions.
- Section references for traceability.
- Optional OpenAI-compatible LLM integration.

## Example Questions

**Question 1:**

How many earned leaves are provided annually?

**Expected response format:**

The answer is retrieved from the relevant earned-leave policy, with its section reference.

**Question 2:**

Can I work from home during a family emergency?

The assistant retrieves the relevant WFH policy and its approval conditions.

**Question 3:**

Does the company pay for gym membership?

**Expected response:**

The handbook does not cover this. Please ask HR.

## Installation and Setup

### Requirements

- Python 3.10 or newer
- Git
- GitHub account

### 1. Clone the repository

```cmd
git clone <your-github-repository-url>
cd AZ4C-CAMPUS-L4-HR-Assistant
```

### 2. Create a virtual environment

```cmd
python -m venv .venv
```

### 3. Activate the environment

Windows CMD:

```cmd
.venv\Scripts\activate
```

### 4. Install dependencies

```cmd
python -m pip install -r requirements.txt
```

## Generate the Personalized Dataset

The employee handbook and sample question-answer dataset are personalized for each student using the email address associated with their AZ4C assignment invitation.

These generated files are not included in the GitHub repository. Generate them before running the assistant or its tests.

If the dataset has not already been generated, run:

```bash
python data/generate.py --me your.email@example.com
```

Replace `your.email@example.com` with the email address used to receive your AZ4C assignment invitation.

The script generates:

```text
data/
├── generate.py
├── handbook.md
└── sample_qa.json
```

**Important:**

- Use your own AZ4C invitation email address.
- Generate the dataset before running the tests.

## Running Tests

Run the complete test suite:

```cmd
python -m pytest -v
```

The tests cover:

- Handbook parsing
- Policy retrieval
- Question answering
- Unsupported questions
- Custom evaluation
- LLM integration

## Testing Results

Latest recorded results:

| Test Category | Result |
|---|---:|
| Full test suite | 61/61 passed |
| Custom evaluation | 30/30 passed |

These are automated test results. They should not be interpreted as independently measured factual accuracy or hidden-test performance.

## Research and Design Decisions

The project uses section-heading-based chunking because the handbook already contains numbered policy sections.

Keyword-based retrieval was selected because HR handbooks contain exact terms, section numbers, amounts and policy names. It is lightweight and does not require an external embedding service.

The implementation also uses policy-specific handling for common questions and prioritizes current policy sections over superseded appendix content.

See [RESEARCH.md](RESEARCH.md) for the comparison of chunking and retrieval approaches, evaluation methodology, limitations and future improvements.

## Challenges and Solutions

### 1. Retrieving the Correct Policy

**Challenge:** Employees may ask questions using words different from those used in the handbook.

**Solution:** Implemented section-based parsing, keyword retrieval and policy-specific question handling.

### 2. Handling Multiple Conditions

**Challenge:** Some questions involve multiple rules, exceptions or calculations.

**Solution:** Added question-specific handling and cross-section references for relevant HR policies.

### 3. Avoiding Outdated Policies

**Challenge:** The handbook contains older policy information that has been replaced.

**Solution:** Added handling to prioritize current policy sections over superseded appendix content.

### 4. Preventing Unsupported Answers

**Challenge:** The assistant must not invent an answer when the handbook does not provide the information.

**Solution:** Added a refusal response for questions that cannot be answered safely from the handbook.

## Example Execution – HR Policy Assistant

The following example demonstrates the HR Policy Assistant answering a work-from-home question using the generated employee handbook.

### Run the Assistant

Open the Python interpreter from the project root:

```cmd
python
```

Import the `answer` function and ask a question:

```python
from assistant import answer

print(answer("Can I work from home on Wednesday?"))
```

### Actual Console Output

```text
Python 3.11.3 (tags/v3.11.3:f3909b8, Apr  4 2023, 23:49:59)
[MSC v.1934 64 bit (AMD64)] on win32

>>> from assistant import answer

>>> print(answer("Can I work from home on Wednesday?"))

{
    'answer': 'You may work from home up to 3 days a week, but not on the anchor day, Wednesday, when everyone comes to the office. Record your work-from-home days on the HR portal by the previous evening. Unused work-from-home days do not carry over to the next week. (Section 5.1)',
    'section': '5.1 Hybrid work policy'
}
```

### Understanding the Output

The assistant returns a Python dictionary containing:

| Field | Description |
|---|---|
| `answer` | The policy-based response retrieved from the employee handbook |
| `section` | The relevant handbook section used to answer the question |

**What this demonstrates:**

1. The user asks a question in natural language.
2. The assistant retrieves the relevant hybrid work policy.
3. It identifies the Wednesday anchor-day restriction.
4. It includes the applicable work-from-home conditions.
5. It returns the answer with the source section reference.

This demonstrates handbook-based retrieval and traceable question answering without requiring employees to manually search the entire handbook.


## Future Improvements

- Implement hybrid keyword and vector retrieval.
- Improve semantic matching for differently phrased questions.
- Expand the evaluation dataset.
- Measure factual accuracy, section accuracy and refusal accuracy independently.
- Improve handling of complex multi-section questions.
- Add a simple web interface for employees.
- Improve conversational follow-up and clarification handling.

## AI Tools Used

ChatGPT was used as a development assistant to:

- Understand the assignment requirements.
- Compare document chunking and retrieval approaches.
- Discuss implementation strategies.
- Debug errors and review code.
- Improve test coverage and documentation.

The implementation was reviewed and tested, and the design decisions will be explained during the project demonstration.

## Assignment Deliverables

- Python HR Policy Assistant.
- Employee handbook-based retrieval.
- Automated tests in the `tests/` directory.
- Research documentation in `RESEARCH.md`.
- Public GitHub repository.
- Demonstration video (maximum 5 minutes).

## Author

**Shruti Chougale**

**Project:** HR Policy Assistant  
**Assignment:** AZ4C Campus Assignment – Level 4  
**Language:** Python  
**Domain:** Human Resources / Policy Question Answering
