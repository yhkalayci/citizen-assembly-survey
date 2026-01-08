import { useState, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Volume2, Square } from "lucide-react";
import { cn } from "@/lib/utils";

interface TextToSpeechButtonProps {
  text: string;
  className?: string;
  size?: "default" | "sm" | "lg" | "icon";
  variant?: "default" | "destructive" | "outline" | "secondary" | "ghost" | "link";
}

export function TextToSpeechButton({ 
  text, 
  className, 
  size = "icon",
  variant = "ghost" 
}: TextToSpeechButtonProps) {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const [preferredVoice, setPreferredVoice] = useState<SpeechSynthesisVoice | null>(null);

  useEffect(() => {
    const loadVoices = () => {
      const voices = window.speechSynthesis.getVoices();
      if (voices.length === 0) return;

      // Helper to find voice by criteria
      const findVoice = (predicate: (v: SpeechSynthesisVoice) => boolean) =>
        voices.find(predicate);

      const isEnglish = (v: SpeechSynthesisVoice) => v.lang.startsWith("en");
      const isUSEnglish = (v: SpeechSynthesisVoice) => v.lang.startsWith("en-US");

      // Browser-specific best voices (in priority order)
      const voicePriorities = [
        // Safari (macOS/iOS) - Apple Neural/Premium voices
        (v: SpeechSynthesisVoice) => v.name === "Samantha" && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name === "Alex" && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name === "Karen" && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name === "Daniel" && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name === "Moira" && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name === "Tessa" && isEnglish(v),

        // Chrome - Google voices
        (v: SpeechSynthesisVoice) => v.name.includes("Google US English"),
        (v: SpeechSynthesisVoice) => v.name.includes("Google UK English"),
        (v: SpeechSynthesisVoice) => v.name.includes("Google") && isEnglish(v),

        // Windows (Edge/Firefox) - Microsoft voices
        (v: SpeechSynthesisVoice) => v.name.includes("Microsoft Zira") && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name.includes("Microsoft David") && isEnglish(v),
        (v: SpeechSynthesisVoice) => v.name.includes("Microsoft") && isEnglish(v),

        // Generic premium/enhanced voices
        (v: SpeechSynthesisVoice) =>
          (v.name.includes("Premium") ||
            v.name.includes("Enhanced") ||
            v.name.includes("Natural")) &&
          isEnglish(v),

        // Fallback to any US English, then any English
        (v: SpeechSynthesisVoice) => isUSEnglish(v),
        (v: SpeechSynthesisVoice) => isEnglish(v),
      ];

      // Find the first matching voice from priority list
      let bestVoice: SpeechSynthesisVoice | undefined;
      for (const predicate of voicePriorities) {
        bestVoice = findVoice(predicate);
        if (bestVoice) break;
      }

      if (bestVoice) {
        setPreferredVoice(bestVoice);
      }
    };

    loadVoices();

    // Voices load asynchronously in Chrome/Firefox
    // Safari may have them immediately, but this handles all cases
    window.speechSynthesis.onvoiceschanged = loadVoices;

    return () => {
      window.speechSynthesis.onvoiceschanged = null;
      if (isSpeaking) {
        window.speechSynthesis.cancel();
      }
    };
  }, [isSpeaking]);

  const toggleSpeech = (e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent bubbling if inside a clickable card

    if (isSpeaking) {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
    } else {
      // Cancel any ongoing speech first
      window.speechSynthesis.cancel();

      const utterance = new SpeechSynthesisUtterance(text);
      
      if (preferredVoice) {
        utterance.voice = preferredVoice;
      }
      
      // Slightly slow down the rate for better clarity
      utterance.rate = 0.9;
      utterance.pitch = 1.0;

      utteranceRef.current = utterance;

      utterance.onend = () => {
        setIsSpeaking(false);
      };

      utterance.onerror = () => {
        setIsSpeaking(false);
      };

      window.speechSynthesis.speak(utterance);
      setIsSpeaking(true);
    }
  };

  return (
    <Button
      variant={variant}
      size={size}
      className={cn("rounded-full h-14 w-14 [&_svg]:w-8 [&_svg]:h-8", className)}
      onClick={toggleSpeech}
      title={isSpeaking ? "Stop reading" : "Read aloud"}
    >
      {isSpeaking ? (
        <Square className="fill-current" />
      ) : (
        <Volume2 />
      )}
      <span className="sr-only">{isSpeaking ? "Stop reading" : "Read aloud"}</span>
    </Button>
  );
}
