# Design Document: Novel Agent Test Script

## Overview

This design document describes the implementation of a test script for the Worldbuilding Agent that processes the Chinese novel 《大唐第一家丁》 (The First Servant of the Great Tang Dynasty). The test script orchestrates three agents (Novel_Agent, Character_Agent, Worldbuilding_Agent) to extract worldbuilding data and generates an interactive HTML visualization.

The system follows a pipeline architecture where each agent processes the novel sequentially, with outputs from earlier stages feeding into later stages.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Test Script Pipeline                                 │
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌───────────┐ │
│  │ Novel_Agent  │───►│Character_Agent│───►│Worldbuilding │───►│   HTML    │ │
│  │   (Split)    │    │  (Extract)   │    │    Agent     │    │ Generator │ │
│  └──────────────┘    └──────────────┘    └──────────────┘    └───────────┘ │
│         │                   │                   │                   │       │
│         ▼                   ▼                   ▼                   ▼       │
│    chapters/           characters.json    worldbuilding.json    viewer.html │
│    index.json                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Components and Interfaces

### 1. Test Script Main Module (`test_datang_worldbuilding_full.py`)

The main entry point that orchestrates the entire testing workflow.

```python
class TestRunner:
    """Main test orchestrator"""
    
    def __init__(
        self,
        novel_file: str,
        output_dir: str,
        max_chapters: Optional[int] = None
    ):
        """
        Initialize test runner.
        
        Args:
            novel_file: Path to the novel text file
            output_dir: Directory for output files
            max_chapters: Maximum chapters to process (None = all)
        """
        
    def run(self) -> TestResult:
        """Execute the full test pipeline"""
        
    def step_split_chapters(self) -> StepResult:
        """Step 1: Split novel into chapters"""
        
    def step_extract_characters(self) -> StepResult:
        """Step 2: Extract character information"""
        
    def step_analyze_worldbuilding(self) -> StepResult:
        """Step 3: Analyze worldbuilding elements"""
        
    def step_generate_html(self) -> StepResult:
        """Step 4: Generate HTML visualization"""
```

### 2. HTML Generator Module

Generates the interactive HTML visualization from worldbuilding data.

```python
class HTMLGenerator:
    """Generates HTML visualization from worldbuilding data"""
    
    def __init__(self, worldbuilding_data: dict, novel_title: str):
        """
        Initialize generator.
        
        Args:
            worldbuilding_data: The worldbuilding JSON data
            novel_title: Title of the novel for display
        """
        
    def generate(self) -> str:
        """Generate complete HTML content"""
        
    def _generate_stats_section(self) -> str:
        """Generate statistics cards"""
        
    def _generate_era_section(self) -> str:
        """Generate era/timeline section"""
        
    def _generate_geography_section(self) -> str:
        """Generate geography section"""
        
    def _generate_society_section(self) -> str:
        """Generate society section"""
        
    def _generate_power_system_section(self) -> str:
        """Generate power system section"""
        
    def _generate_factions_section(self) -> str:
        """Generate faction cards"""
        
    def _generate_locations_section(self) -> str:
        """Generate location cards"""
        
    def _generate_artifacts_section(self) -> str:
        """Generate artifact cards"""
        
    def _generate_visual_guidelines_section(self) -> str:
        """Generate visual guidelines with color palette"""
        
    def save(self, output_path: str) -> None:
        """Save HTML to file"""
```

### 3. Progress Reporter

Handles console output and progress reporting.

```python
class ProgressReporter:
    """Reports progress during test execution"""
    
    def __init__(self, verbose: bool = True):
        """Initialize reporter"""
        
    def print_header(self, title: str) -> None:
        """Print test header"""
        
    def print_step_start(self, step_name: str) -> None:
        """Print step start message"""
        
    def print_step_complete(self, step_name: str, duration: float, success: bool) -> None:
        """Print step completion with timing"""
        
    def print_summary(self, results: TestResult) -> None:
        """Print final summary"""
        
    def print_error(self, message: str) -> None:
        """Print error message"""
```

## Data Models

### TestResult

```python
@dataclass
class TestResult:
    """Result of the complete test run"""
    success: bool
    total_duration: float
    chapters_count: int
    characters_count: int
    worldbuilding_summary: dict
    html_output_path: str
    errors: List[str]
```

### StepResult

```python
@dataclass
class StepResult:
    """Result of a single processing step"""
    step_name: str
    success: bool
    duration: float
    output_path: Optional[str]
    details: dict
    error: Optional[str]
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Worldbuilding Output Completeness

*For any* successful worldbuilding analysis, the output JSON SHALL contain all required top-level fields: meta, era, geography, society, power_system, factions, locations, artifacts, creatures, language_and_terms, and visual_guidelines.

**Validates: Requirements 3.2, 3.3, 3.4, 3.6, 3.7, 3.9**

### Property 2: HTML Content Completeness

*For any* generated HTML file, the content SHALL include sections for: statistics, era information, geography, society, factions, locations, and visual guidelines, where each section contains data corresponding to the worldbuilding.json input.

**Validates: Requirements 4.2, 4.3, 4.4, 4.5, 4.7, 4.8, 4.10, 4.13**

### Property 3: Chapter Limiting

*For any* test run with --chapters N parameter, the number of processed chapters SHALL be exactly min(N, total_chapters_in_novel).

**Validates: Requirements 6.4**

## Error Handling

### Error Categories

1. **Input Errors**: Novel file not found, invalid encoding
2. **Processing Errors**: Agent failures, timeout
3. **Output Errors**: Permission denied, disk full

### Error Handling Strategy

```python
def handle_step_error(step_name: str, error: Exception) -> StepResult:
    """
    Handle errors during step execution.
    
    - Log the error with full traceback
    - Return a failed StepResult
    - Allow pipeline to continue if possible
    """
```

### Graceful Degradation

- If character extraction fails, worldbuilding analysis continues without character data
- If worldbuilding analysis partially fails, HTML is generated with available data
- All errors are collected and reported in the final summary

## Testing Strategy

### Unit Tests

Unit tests verify specific examples and edge cases:

1. **HTML Generator Tests**
   - Test each section generator with sample data
   - Test empty data handling
   - Test special character escaping

2. **Progress Reporter Tests**
   - Test output formatting
   - Test timing calculations

3. **CLI Argument Tests**
   - Test --chapters parameter parsing
   - Test --output parameter parsing
   - Test default values

### Property-Based Tests

Property-based tests verify universal properties across all inputs using the `hypothesis` library:

1. **Property 1 Test**: Worldbuilding output completeness
   - Generate random worldbuilding data
   - Verify all required fields are present

2. **Property 2 Test**: HTML content completeness
   - Generate random worldbuilding data
   - Generate HTML
   - Verify all sections are present

3. **Property 3 Test**: Chapter limiting
   - Generate random chapter counts and limits
   - Verify correct number of chapters processed

### Integration Tests

1. **Full Pipeline Test**
   - Run complete pipeline with test novel
   - Verify all outputs are generated
   - Verify HTML is valid and viewable

### Test Configuration

- Property-based tests: minimum 100 iterations
- Test framework: pytest with hypothesis
- Tag format: **Feature: novel-agent-test-script, Property {number}: {property_text}**
