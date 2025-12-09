import React, { createContext, useContext, useState, useEffect, useMemo, ReactNode } from "react";
import { startSurvey as fetchSurvey } from "@/lib/api";
import { SurveyData } from "@/polymet/data/types";
import { COMPLETION_KEY } from "@/polymet/data/submission-utils";
import { 
  shuffleArray, // Although you might not need this here, it's available
  usePermutedAttributes 
} from "@/hooks/usePermutation";

interface SurveyContextType {
  surveyData: SurveyData | null;
  browserId: string | null;
  fixedPermutedAttributes: string[];
  isLoading: boolean;
  error: string | null;
  isCompleted: boolean;
  startSurvey: () => Promise<void>;
}

const SurveyContext = createContext<SurveyContextType | undefined>(undefined);

export function SurveyProvider({ children }: { children: ReactNode }) {
  const [surveyData, setSurveyData] = useState<SurveyData | null>(null);
  const [browserId, setBrowserId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isCompleted, setIsCompleted] = useState(false);

  const masterAttributes = useMemo(() => {
    const firstTopic = surveyData?.topics?.[0];
    const firstQuestion = firstTopic?.pairwise_questions?.[0];
    
    // Safely extract the keys from the candidate object (excluding 'id')
    if (firstQuestion && firstQuestion.candidate1) {
      return Object.keys(firstQuestion.candidate1).filter(k => k !== 'id');
    }
    return [];
  }, [surveyData]); // Dependency is surveyData. This list only changes if the survey data changes.

  // 2. --- GENERATE FIXED PERMUTATION (USING THE HOOK) ---
  // Call the hook UNCONDITIONALLY. 
  // It handles Local Storage persistence using the unique browserId.
  const fixedPermutedAttributes = usePermutedAttributes(
    masterAttributes, 
    browserId || 'loading-key' // Pass the unique ID for persistence
  );

  const STORAGE_KEY = "citizenAssemblySurveyData_v2";
  const BROWSER_ID_KEY = "citizenAssemblyBrowserId";

  useEffect(() => {
    // Load from local storage on mount
    const storedId = localStorage.getItem(BROWSER_ID_KEY);
    if (storedId) {
      setBrowserId(storedId);
    }
    const storedData = localStorage.getItem(STORAGE_KEY);
    if (storedData) {
      setSurveyData(JSON.parse(storedData));
    }
    const completed = localStorage.getItem(COMPLETION_KEY);
    if (completed === "true") {
      setIsCompleted(true);
    }
  }, []);

  const startSurvey = async () => {
    setIsLoading(true);
    setError(null);
    try {
      let id = browserId;
      if (!id) {
        id = `browser-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
        localStorage.setItem(BROWSER_ID_KEY, id);
        setBrowserId(id);
      }

      // Only fetch if we don't have data or if we want to refresh (here assuming we want to fetch if not present)
      // If we already have data in storage, maybe we don't need to fetch? 
      // But the StartSurveyView creates a NEW surveyer if we call it.
      // We should only call it if we don't have active survey data.
      // If browser_id exists, maybe we should check if we have data.
      
      if (!surveyData) {
        const data = await fetchSurvey(id);
        setSurveyData(data);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
      }
    } catch (err) {
      console.error("Failed to start survey:", err);
      setError("Failed to load survey data. Please try again.");
      // Clear potentially corrupted data
      // localStorage.removeItem(STORAGE_KEY);
    } finally {
      setIsLoading(false);
    }
  };
  const contextValue = useMemo(() => ({
    surveyData,
    browserId,
    isLoading,
    error,
    isCompleted,
    startSurvey,
    fixedPermutedAttributes, // 🚨 Expose the stable, shuffled list
  }), [
    surveyData,
    browserId,
    isLoading,
    error,
    isCompleted,
    // Add the new dependency to ensure context updates when the list is ready
    fixedPermutedAttributes
  ]);

  return (
    <SurveyContext.Provider
      value={contextValue}
    >
      {children}
    </SurveyContext.Provider>
  );
}

export function useSurvey() {
  const context = useContext(SurveyContext);
  if (context === undefined) {
    throw new Error("useSurvey must be used within a SurveyProvider");
  }
  return context;
}
