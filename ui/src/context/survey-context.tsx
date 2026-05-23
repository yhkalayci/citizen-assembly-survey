import React, { createContext, useContext, useState, useEffect, useMemo, ReactNode } from "react";
import { startSurvey as fetchSurvey, saveDemographics as fetchDemographicsSubmit } from "@/lib/api";
import { SurveyData } from "@/polymet/data/types";
import { COMPLETION_KEY } from "@/polymet/data/submission-utils";
import { 
  shuffleArray, 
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
  saveDemographics: (demographicInfo: any) => Promise<void>;
  setCompleted: (value: boolean) => void;
}

const SurveyContext = createContext<SurveyContextType | undefined>(undefined);

function hasGeneratedSurveyQuestions(data: SurveyData | null): boolean {
  return Boolean(
    data?.topics?.some(
      (topic) =>
        (topic.pairwise_questions?.length || 0) > 0 ||
        (topic.rating_questions?.length || 0) > 0 ||
        (topic.ranking_questions?.length || 0) > 0 ||
        (topic.attribute_selection_questions?.length || 0) > 0
    )
  );
}

export function SurveyProvider({ children }: { children: ReactNode }) {
  const [surveyData, setSurveyData] = useState<SurveyData | null>(null);
  const [browserId, setBrowserId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isCompleted, setIsCompleted] = useState(false);

  const masterAttributes = useMemo(() => {
    if (!surveyData?.topics) return [];
    
    const allKeys = new Set<string>();
    
    surveyData.topics.forEach(topic => {
        // Pairwise
        topic.pairwise_questions?.forEach(q => {
             if (q.candidate1) Object.keys(q.candidate1).forEach(k => k !== 'id' && allKeys.add(k));
        });
        // Rating
        topic.rating_questions?.forEach(q => {
             if (q.candidate) Object.keys(q.candidate).forEach(k => k !== 'id' && allKeys.add(k));
        });
        // Ranking
        topic.ranking_questions?.forEach(q => {
             q.candidates?.forEach(c => {
                 Object.keys(c).forEach(k => k !== 'id' && allKeys.add(k));
             });
        });
    });
    
    return Array.from(allKeys);
  }, [surveyData]); 

  // 2. --- GENERATE FIXED PERMUTATION (USING THE HOOK) ---
  const fixedPermutedAttributes = usePermutedAttributes(
    masterAttributes, 
    browserId || 'loading-key' 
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
      
      // Always fetch from backend
      const backendData = await fetchSurvey(id);
      
      // Check local storage
      const storedDataStr = localStorage.getItem(STORAGE_KEY);
      let shouldUseLocal = false;

      if (storedDataStr) {
          try {
            const localData = JSON.parse(storedDataStr);
            
            // Compare unique session IDs
            // If both exist and match, we use local to preserve progress.
            if (
              hasGeneratedSurveyQuestions(backendData) &&
              localData.survey_session_id && 
              backendData.survey_session_id && 
              String(localData.survey_session_id) === String(backendData.survey_session_id)
            ) {
                shouldUseLocal = true;
            }
          } catch (e) {
            console.warn("Failed to parse local storage for comparison", e);
          }
      }

      if (shouldUseLocal && storedDataStr) {
          // Use local data (resume)
          setSurveyData(JSON.parse(storedDataStr));
          // Ensure completion state is synced if we're using local data
          if (localStorage.getItem(COMPLETION_KEY) === "true") {
            setIsCompleted(true);
          }
      } else {
          // Use backend data (start fresh or resume from backend state)
          // Completely remove local storage data as requested, preserving only browser ID
          const browserIdToKeep = localStorage.getItem(BROWSER_ID_KEY);
          localStorage.clear();
          if (browserIdToKeep) {
            localStorage.setItem(BROWSER_ID_KEY, browserIdToKeep);
          }

          setSurveyData(backendData);
          localStorage.setItem(STORAGE_KEY, JSON.stringify(backendData));
          setIsCompleted(false);
      }

    } catch (err) {
      console.error("Failed to start survey:", err);
      setError("Failed to load survey data. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const saveDemographics = async (demographicInfo: any) => {
    setIsLoading(true);
    setError(null);
    try {
        if (!browserId) throw new Error("No browser ID");
        const data = await fetchDemographicsSubmit(browserId, demographicInfo);
        
        // Merge topics into surveyData
        setSurveyData(prev => {
            if (!prev) return data;
            return {
                ...prev,
                topics: data.topics,
                survey_session_id: data.survey_session_id
            };
        });
        
        // Update local storage
        const currentStored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
        const newData = { 
            ...currentStored, 
            topics: data.topics,
            survey_session_id: data.survey_session_id 
        };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(newData));
        
    } catch (err) {
        console.error("Failed to save demographics:", err);
        setError("Failed to save demographics. Please try again.");
        throw err;
    } finally {
        setIsLoading(false);
    }
  }

  const contextValue = useMemo(() => ({
    surveyData,
    browserId,
    isLoading,
    error,
    isCompleted,
    startSurvey,
    saveDemographics,
    fixedPermutedAttributes,
    setCompleted: setIsCompleted,
  }), [
    surveyData,
    browserId,
    isLoading,
    error,
    isCompleted,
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
