# Implementation Plan: Novel Agent Test Script

## Overview

This implementation plan creates a test script for the Worldbuilding Agent that processes 《大唐第一家丁》 and generates an interactive HTML visualization. The implementation follows a modular approach with clear separation between the test runner, HTML generator, and progress reporting.

## Tasks

- [x] 1. Create the main test script structure
  - [x] 1.1 Create test script file with CLI argument parsing
    - Create `scripts/test_datang_worldbuilding_full.py`
    - Implement argparse for --chapters and --output parameters
    - Set up default values (chapters=10, output=./test_output)
    - _Requirements: 6.1, 6.2, 6.3_

  - [x] 1.2 Implement ProgressReporter class
    - Create print_header, print_step_start, print_step_complete methods
    - Implement timing display with formatted output
    - Add print_summary and print_error methods
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6_

  - [x] 1.3 Implement TestRunner class with step methods
    - Create __init__ with novel_file, output_dir, max_chapters parameters
    - Implement step_split_chapters using NovelChapterAgent
    - Implement step_extract_characters using CharacterAgent
    - Implement step_analyze_worldbuilding using WorldbuildingAgent
    - Implement run() method to orchestrate all steps
    - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 3.1, 3.10_

- [x] 2. Implement HTML Generator
  - [x] 2.1 Create HTMLGenerator class with template structure
    - Create HTML template with Bootstrap 5 styling
    - Implement __init__ to accept worldbuilding_data and novel_title
    - Create generate() method that assembles all sections
    - _Requirements: 4.1, 4.12_

  - [x] 2.2 Implement statistics and overview sections
    - Generate stats cards for chapter count, processed chapters, novel type
    - Generate basic info section with meta data
    - _Requirements: 4.2_

  - [x] 2.3 Implement era and geography sections
    - Generate era section with period type, name, and historical events timeline
    - Generate geography section with world scope and regions
    - _Requirements: 4.3, 4.4_

  - [x] 2.4 Implement society and power system sections
    - Generate society section with political structure and social classes
    - Generate power system section with levels and abilities
    - _Requirements: 4.5, 4.6_

  - [x] 2.5 Implement faction and location cards
    - Generate faction cards with name, type, description, relationships
    - Generate location cards with visual descriptions and atmosphere
    - _Requirements: 4.7, 4.8_

  - [x] 2.6 Implement artifact cards and visual guidelines
    - Generate artifact cards with name, type, abilities
    - Generate visual guidelines with color palette samples and aesthetic keywords
    - _Requirements: 4.9, 4.10_

  - [x] 2.7 Implement search functionality and JSON embedding
    - Add search input and JavaScript search function
    - Embed worldbuilding JSON data in script tag
    - Implement save() method to write HTML file
    - _Requirements: 4.11, 4.13_

- [x] 3. Implement error handling and chapter limiting
  - [x] 3.1 Add error handling for missing novel file
    - Check if novel file exists before processing
    - Display error message and exit gracefully if not found
    - _Requirements: 1.4_

  - [x] 3.2 Add error handling for agent failures
    - Wrap each agent call in try-except
    - Log errors and continue with next step if possible
    - Collect all errors for final summary
    - _Requirements: 2.4, 5.6_

  - [x] 3.3 Implement chapter limiting logic
    - Pass max_chapters to NovelChapterAgent
    - Verify only specified number of chapters are processed
    - _Requirements: 6.4_

- [x] 4. Checkpoint - Ensure test script runs successfully
  - Run the test script with the test novel
  - Verify all outputs are generated correctly
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Write property tests
  - [x] 5.1 Write property test for worldbuilding output completeness
    - **Property 1: Worldbuilding Output Completeness**
    - **Validates: Requirements 3.2, 3.3, 3.4, 3.6, 3.7, 3.9**

  - [x] 5.2 Write property test for HTML content completeness
    - **Property 2: HTML Content Completeness**
    - **Validates: Requirements 4.2, 4.3, 4.4, 4.5, 4.7, 4.8, 4.10, 4.13**

  - [x] 5.3 Write property test for chapter limiting
    - **Property 3: Chapter Limiting**
    - **Validates: Requirements 6.4**

- [x] 6. Final integration and testing
  - [x] 6.1 Run full test with 《大唐第一家丁》
    - Execute test script with default parameters
    - Verify worldbuilding.json is generated with all fields
    - Verify HTML visualization is generated and viewable
    - _Requirements: 1.1, 3.1, 4.1_

  - [x] 6.2 Verify HTML visualization displays correctly
    - Open generated HTML in browser
    - Verify all sections render properly
    - Test search functionality
    - _Requirements: 4.2-4.13_

- [ ] 7. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties
- The test script uses existing agents (NovelChapterAgent, CharacterAgent, WorldbuildingAgent) from the codebase
