# Citizen Assembly Representation Survey - Complete Implementation

## User Request
Build a multi-page survey website for academic research on citizen assemblies with:
- Welcome page with survey metadata
- Background questions (Age, Gender, Living Area, Education)
- Two ranking sessions with instruction pages and drag-and-drop ranking
- Local storage persistence for all responses
- Progress indicators throughout
- Professional academic design

## Related Files
- @/polymet/data/survey-data (to create) - Survey JSON structure with all questions and metadata
- @/polymet/components/survey-progress (to create) - Progress indicator component
- @/polymet/components/survey-card (to create) - Card wrapper for survey pages
- @/polymet/components/background-question (to create) - Multiple choice question component
- @/polymet/components/ranking-candidate-card (to create) - Individual candidate card for drag-and-drop
- @/polymet/components/ranking-grid (to create) - Main drag-and-drop ranking interface
- @/polymet/components/scenario-summary (to create) - Summary box reminder component
- @/polymet/pages/survey-welcome (to create) - Welcome/cover page
- @/polymet/pages/survey-background (to create) - Background questions page
- @/polymet/pages/survey-instruction (to create) - Ranking session instruction page
- @/polymet/pages/survey-ranking (to create) - Ranking questions page
- @/polymet/pages/survey-complete (to create) - Final submission/thank you page
- @/polymet/layouts/survey-layout (to create) - Clean academic layout
- @/polymet/prototypes/citizen-assembly-survey (to create) - Main survey routing

## TODO List
- [x] Create survey data file with complete JSON structure
- [x] Create survey progress indicator component
- [x] Create survey card wrapper component
- [x] Create background question component
- [x] Create ranking candidate card component (draggable)
- [x] Create ranking grid component with drag-and-drop logic
- [x] Create scenario summary component
- [x] Create welcome page with metadata display
- [x] Create background questions page with local storage
- [x] Create instruction page for ranking sessions
- [x] Create ranking page with drag-and-drop interface
- [x] Create completion/thank you page
- [x] Create survey layout
- [x] Create prototype with complete routing flow

## Important Notes
- Local storage key: 'citizenAssemblySurveyData'
- Store responses immediately on each answer
- Progress calculation: current step / total steps
- Total steps: 1 welcome + 4 background + 2 instruction pages + 3 ranking questions = 10 steps
- Drag-and-drop library: @dnd-kit/core for React
- Rankings: 1 = BEST representative, last = LEAST representative
- Same candidates in both sessions for comparison
- Clear visual hierarchy for academic/professional design
- Responsive for desktop/tablet (primary use case)
  
## Plan Information
*This plan is created when the project is at iteration 0, and date 2025-11-09T19:39:09.397Z*
