import {useMemo} from 'react';


  /**
 * Fisher-Yates (Knuth) Shuffle algorithm.
 * @param array - The array to shuffle.
 * @returns  A new array with elements in random order.
 */
  export function shuffleArray<T>(array: T[]): T[] {
    // Create a copy to avoid mutating the original array
    const shuffled = [...array]; 
    let currentIndex = shuffled.length;
    let randomIndex;

    // While there remain elements to shuffle.
    while (currentIndex !== 0) {
      // Pick a remaining element.
      randomIndex = Math.floor(Math.random() * currentIndex);
      currentIndex--;

      // And swap it with the current element.
      [shuffled[currentIndex], shuffled[randomIndex]] = [
        shuffled[randomIndex], shuffled[currentIndex],
      ];
    }

    return shuffled;
  };
    /**
   * Custom hook to generate and maintain a single, fixed, random permutation
   * of an attribute list when the component first mounts.
   * * @param initialAttributes The original, ordered array of attributes.
   * @returns The array of attributes in a fixed random order.
   */
const STORAGE_PREFIX = 'surveyShuffle_';

export function usePermutedAttributes<T>(initialArray: T[], browserId: string): T[] {
  
  const uniqueStorageKey = `${STORAGE_PREFIX}attributeOrder_${browserId}`; 

  const permutedOrder = useMemo(() => {
    
    // 🛑 CRITICAL CHECK: If the initial array is empty, we must return empty
    // and skip the storage/shuffle logic, otherwise we cache an empty list forever.
    if (!initialArray || initialArray.length === 0) {
      return [];
    }

    // --- 1. CHECK LOCAL STORAGE ---
    const savedOrder = localStorage.getItem(uniqueStorageKey);
    if (savedOrder) {
      try {
        // Return the saved order if found
        return JSON.parse(savedOrder) as T[]; 
      } catch (e) {
        // ... (error handling) ...
      }
    }
    
    // --- 2. SHUFFLE & SAVE (Only runs if Local Storage load fails AND initialArray is NOT empty) ---
    const shuffled = shuffleArray(initialArray);
    
    try {
        localStorage.setItem(uniqueStorageKey, JSON.stringify(shuffled));
    } catch (e) {
        console.warn("Local storage save failed:", e);
    }
    
    return shuffled;
    
  }, [browserId, initialArray, uniqueStorageKey]); 

  return permutedOrder;
};