import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { SurveyLayout } from "@/polymet/layouts/survey-layout";
import { SurveyWelcome } from "@/polymet/pages/survey-welcome";
import { SurveyBackground } from "@/polymet/pages/survey-background";
import { SurveyInstruction } from "@/polymet/pages/survey-instruction";
import { SurveyBinaryChoice } from "@/polymet/pages/survey-binary-choice";
import { SurveyRating } from "@/polymet/pages/survey-rating";
import { SurveyRanking } from "@/polymet/pages/survey-ranking";
import { SurveyAttributeSelection } from "@/polymet/pages/survey-attribute-selection";
import { SurveyComplete } from "@/polymet/pages/survey-complete";
import { SurveyProvider, useSurvey } from "@/context/survey-context";

function SurveyRouter() {
  const { isCompleted } = useSurvey();

  return (
    <Router>
      {isCompleted ? (
        <Routes>
          <Route path="*" element={<SurveyComplete />} />
        </Routes>
      ) : (
        <Routes>
          {/* Welcome page - no layout wrapper for full-screen design */}
          <Route path="/" element={<SurveyWelcome />} />

          {/* Background questions */}
          <Route
            path="/background/:questionId"
            element={
              <SurveyLayout>
                <SurveyBackground />
              </SurveyLayout>
            }
          />

          {/* Ranking session instructions */}
          <Route
            path="/instruction/:sessionId"
            element={
              <SurveyLayout>
                <SurveyInstruction />
              </SurveyLayout>
            }
          />

          {/* Binary choice questions */}
          <Route
            path="/binary-choice/:sessionId/:questionIndex"
            element={
              <SurveyLayout>
                <SurveyBinaryChoice />
              </SurveyLayout>
            }
          />

          {/* Rating questions */}
          <Route
            path="/rating/:sessionId/:questionIndex"
            element={
              <SurveyLayout>
                <SurveyRating />
              </SurveyLayout>
            }
          />

          {/* Ranking questions */}
          <Route
            path="/ranking/:sessionId/:questionIndex"
            element={
              <SurveyLayout>
                <SurveyRanking />
              </SurveyLayout>
            }
          />

          {/* Attribute selection */}
          <Route
            path="/attribute-selection/:sessionId"
            element={
              <SurveyLayout>
                <SurveyAttributeSelection />
              </SurveyLayout>
            }
          />

          {/* Completion page */}
          <Route path="/complete" element={<SurveyComplete />} />
        </Routes>
      )}
    </Router>
  );
}

export default function CitizenAssemblySurvey() {
  return (
    <SurveyProvider>
      <SurveyRouter />
    </SurveyProvider>
  );
}
