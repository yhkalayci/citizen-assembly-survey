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
  export function usePermutedAttributes<T>(initialAttributes: T[], fixedKey: string | number): T[] {
    // 1. Use useMemo to ensure the shuffle only happens once per component lifetime.
    // The empty dependency array [] makes it run only on the initial render.
    const permutedOrder = useMemo(() => {
      return shuffleArray(initialAttributes);
    }, [fixedKey]); // Dependency is included if the initial list *could* change

    return permutedOrder;
    };