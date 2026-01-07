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
      
      // Try to find a high-quality English voice
      // Priority: Google -> Premium/Enhanced/Natural -> Default English
      const bestVoice = 
        voices.find(v => v.name.includes("Google") && v.lang.startsWith("en")) ||
        voices.find(v => (v.name.includes("Premium") || v.name.includes("Enhanced") || v.name.includes("Natural")) && v.lang.startsWith("en")) ||
        voices.find(v => v.lang.startsWith("en-US")) ||
        voices.find(v => v.lang.startsWith("en"));

      if (bestVoice) {
        setPreferredVoice(bestVoice);
      }
    };

    loadVoices();
    
    // Chrome loads voices asynchronously
    window.speechSynthesis.onvoiceschanged = loadVoices;

    // Cleanup on unmount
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
