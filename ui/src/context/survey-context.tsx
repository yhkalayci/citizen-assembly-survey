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
      
      if (!surveyData) {
        const data = await fetchSurvey(id);
        setSurveyData(data);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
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
                topics: data.topics
            };
        });
        
        // Update local storage
        const currentStored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
        const newData = { ...currentStored, topics: data.topics };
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
