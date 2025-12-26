# Requirements Document

## Introduction

This feature provides a test script for the Worldbuilding Agent that processes a Chinese novel (《大唐第一家丁》) to extract worldbuilding data and generates an interactive HTML visualization of the results. The test script will use the existing DeepAgent framework to analyze the novel's world settings including era, geography, society, power systems, factions, locations, artifacts, and visual guidelines.

## Glossary

- **Worldbuilding_Agent**: The AI agent responsible for extracting world-setting information from novel text
- **Novel_Agent**: The AI agent responsible for splitting novels into chapters
- **Character_Agent**: The AI agent responsible for extracting character information from chapters
- **OutputManager**: The unified output management system for organizing project artifacts
- **DeepAgent**: The underlying agent framework used by all agents in this system
- **Test_Script**: The Python script that orchestrates the testing workflow
- **HTML_Viewer**: The interactive web page that visualizes worldbuilding data
- **Worldbuilding_Data**: The JSON structure containing all extracted world-setting information

## Requirements

### Requirement 1: Novel Chapter Splitting

**User Story:** As a developer, I want to split the test novel into chapters, so that the worldbuilding agent can process them.

#### Acceptance Criteria

1. WHEN the test script is executed, THE Novel_Agent SHALL split the novel file "test-xiaoshuo/《大唐第一家丁》作者：君如意.txt" into individual chapter files
2. WHEN chapters are split, THE Novel_Agent SHALL save them to a project directory with proper indexing
3. WHEN chapter splitting completes, THE Test_Script SHALL report the number of chapters created
4. IF the novel file does not exist, THEN THE Test_Script SHALL display an error message and exit gracefully

### Requirement 2: Character Extraction

**User Story:** As a developer, I want to extract character information before worldbuilding analysis, so that the worldbuilding agent can reference character data.

#### Acceptance Criteria

1. WHEN chapters are available, THE Character_Agent SHALL extract character information from the chapters
2. WHEN character extraction completes, THE Character_Agent SHALL save results to characters.json
3. WHEN character extraction completes, THE Test_Script SHALL report the number of characters found
4. IF character extraction fails, THEN THE Test_Script SHALL log the error and continue with worldbuilding analysis

### Requirement 3: Worldbuilding Analysis

**User Story:** As a developer, I want to analyze the novel's worldbuilding elements, so that I can understand the story's setting.

#### Acceptance Criteria

1. WHEN character data is available, THE Worldbuilding_Agent SHALL analyze all chapters for worldbuilding elements
2. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract era settings including period type, period name, and historical events
3. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract geography settings including world scope and main regions
4. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract society settings including political structure and social classes
5. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract power system settings if applicable
6. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract faction information including names, types, and relationships
7. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract important locations with visual descriptions
8. WHEN analysis runs, THE Worldbuilding_Agent SHALL extract important artifacts if present
9. WHEN analysis runs, THE Worldbuilding_Agent SHALL generate visual guidelines including aesthetic keywords and color palette
10. WHEN analysis completes, THE Worldbuilding_Agent SHALL save results to worldbuilding.json

### Requirement 4: HTML Visualization Generation

**User Story:** As a developer, I want to view the worldbuilding data in an interactive HTML page, so that I can easily explore the extracted information.

#### Acceptance Criteria

1. WHEN worldbuilding analysis completes, THE Test_Script SHALL generate an HTML visualization file
2. WHEN generating HTML, THE HTML_Viewer SHALL display statistics including chapter count, processed chapters, and detected novel type
3. WHEN generating HTML, THE HTML_Viewer SHALL display era information with historical events timeline
4. WHEN generating HTML, THE HTML_Viewer SHALL display geography information with regions
5. WHEN generating HTML, THE HTML_Viewer SHALL display society information with social classes
6. WHEN generating HTML, THE HTML_Viewer SHALL display power system information if available
7. WHEN generating HTML, THE HTML_Viewer SHALL display faction cards with relationships
8. WHEN generating HTML, THE HTML_Viewer SHALL display location cards with visual descriptions
9. WHEN generating HTML, THE HTML_Viewer SHALL display artifact cards if available
10. WHEN generating HTML, THE HTML_Viewer SHALL display visual guidelines with color palette samples
11. WHEN generating HTML, THE HTML_Viewer SHALL include a search function to filter content
12. WHEN generating HTML, THE HTML_Viewer SHALL use Bootstrap for responsive styling
13. WHEN generating HTML, THE HTML_Viewer SHALL embed the worldbuilding JSON data directly in the HTML file

### Requirement 5: Test Execution and Reporting

**User Story:** As a developer, I want clear progress reporting during test execution, so that I can monitor the analysis process.

#### Acceptance Criteria

1. WHEN the test script starts, THE Test_Script SHALL display a header with the test name and novel title
2. WHEN each processing step begins, THE Test_Script SHALL display the step name and status
3. WHEN each processing step completes, THE Test_Script SHALL display success or failure status with timing information
4. WHEN all processing completes, THE Test_Script SHALL display a summary with total execution time
5. WHEN all processing completes, THE Test_Script SHALL display the path to the generated HTML file
6. IF any step fails, THEN THE Test_Script SHALL display the error message and continue if possible

### Requirement 6: Configuration Options

**User Story:** As a developer, I want to configure test parameters, so that I can control the analysis scope.

#### Acceptance Criteria

1. WHEN running the test script, THE Test_Script SHALL accept a --chapters parameter to limit the number of chapters processed
2. WHEN running the test script, THE Test_Script SHALL accept a --output parameter to specify the output directory
3. WHEN running the test script, THE Test_Script SHALL use sensible defaults if parameters are not provided
4. WHEN the --chapters parameter is provided, THE Test_Script SHALL process only the specified number of chapters
