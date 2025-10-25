import { motion, AnimatePresence } from "motion/react";
import { Lightbulb } from "lucide-react";
import { useState, useEffect } from "react";

interface SuggestionBoxProps {
  suggestions: string[];
}

export function SuggestionBox({ suggestions }: SuggestionBoxProps) {
  const [currentIndex, setCurrentIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentIndex((prev) => (prev + 1) % suggestions.length);
    }, 5000);

    return () => clearInterval(interval);
  }, [suggestions.length]);

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.5, delay: 0.6 }}
      className="relative backdrop-blur-xl border border-blue-400/30 rounded-3xl p-6 shadow-lg shadow-blue-500/40 w-full"
      style={{
        background: 'linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(37, 99, 235, 0.08))',
        backdropFilter: 'blur(20px)',
        boxShadow: '0 8px 32px 0 rgba(59, 130, 246, 0.3), inset 0 1px 0 rgba(96, 165, 250, 0.4)',
      }}
    >
      {/* Blue mirror reflection effect */}
      <div className="absolute inset-0 rounded-3xl bg-gradient-to-br from-blue-300/25 to-transparent opacity-60"></div>
      <div className="absolute inset-0 rounded-3xl bg-gradient-to-t from-blue-900/20 via-transparent to-blue-100/15"></div>
      
      {/* Glow pulse animation */}
      <motion.div
        animate={{ opacity: [0.3, 0.6, 0.3] }}
        transition={{ duration: 2, repeat: Infinity }}
        className="absolute inset-0 rounded-3xl bg-gradient-to-br from-violet-400/10 to-transparent"
      ></motion.div>

      <div className="relative">
        <div className="flex items-center gap-2 mb-3">
          <Lightbulb className="w-5 h-5 text-violet-400" />
          <h3 className="text-black">Suggestions</h3>
        </div>

        <div className="min-h-[60px]">
          <AnimatePresence mode="wait">
            <motion.p
              key={currentIndex}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.4 }}
              className="text-black"
            >
              {suggestions[currentIndex]}
            </motion.p>
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}
