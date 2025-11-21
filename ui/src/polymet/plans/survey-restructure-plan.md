# Survey Restructure Plan

## User Request
Restructure the citizen assembly survey with:
- Part 1: Demographic questions (keep as is)
- Part 2: 4 types of questions, repeated twice (permanent assembly + topic-specific):
  1. Binary choice: 2 alternatives side-by-side (6 questions)
  2. Single rating: Rate 1 alternative on 1-5 scale (6 questions)
  3. Ranking: Drag-and-drop 5 alternatives (existing component)
  4. Attribute selection: Select top 5 most important attributes from 20

## Related Files
- @/polymet/data/survey-data (to update) - Update survey structure and data
- @/polymet/components/binary-choice-card (to create) - New component for type 1
- @/polymet/components/rating-scale (to create) - New component for type 2
- @/polymet/components/attribute-selector (to create) - New component for type 4
- @/polymet/pages/survey-binary-choice (to create) - Page for binary choice questions
- @/polymet/pages/survey-rating (to create) - Page for rating questions
- @/polymet/pages/survey-attribute-selection (to create) - Page for attribute selection
- @/polymet/pages/survey-ranking (to view/update) - Existing ranking page
- @/polymet/prototypes/citizen-assembly-survey (to update) - Update routing

## TODO List
- [x] Update survey-data with new structure (4 question types × 2 scenarios)
- [x] Create binary-choice-card component (side-by-side candidate cards)
- [x] Create survey-binary-choice page (6 questions)
- [x] Create rating-scale component (1-5 scale with labels)
- [x] Create survey-rating page (6 questions)
- [x] Create attribute-selector component (select 5 from 20)
- [x] Create survey-attribute-selection page
- [x] Update prototype routing for new flow
- [x] Test complete survey flow

## Important Notes
- Keep demographic questions (Part 1) unchanged
- Each question type repeats for 2 scenarios: permanent assembly + topic-specific
- Binary choice: 2 cards side-by-side, click to select
- Rating: Single alternative with 5-point scale (Not at all, Weakly, Somewhat, Good Enough, Very Well)
- Ranking: Keep existing drag-and-drop component
- Attribute selection: 20 attributes, select top 5 most important
- Maintain back button functionality throughout
- Preserve local storage for progress tracking
  
## Plan Information
*This plan is created when the project is at iteration 5, and date 2025-11-18T17:09:44.318Z*
