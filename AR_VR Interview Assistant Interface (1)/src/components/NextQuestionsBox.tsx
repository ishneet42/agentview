import { motion } from "motion/react";
import { MessageSquare } from "lucide-react";

interface NextQuestionsBoxProps {
  questions: string[];
}

export function NextQuestionsBox({ questions }: NextQuestionsBoxProps) {
  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.5, delay: 0.8 }}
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

      <div className="relative">
        <div className="flex items-center gap-2 mb-4">
          <MessageSquare className="w-5 h-5 text-cyan-400" />
          <h3 className="text-black">Next Questions</h3>
        </div>

        <div className="space-y-3">
          {questions.map((question, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.4, delay: 0.9 + index * 0.1 }}
              className="flex items-start gap-3 group"
            >
              <div className="w-6 h-6 rounded-full bg-cyan-500/30 flex items-center justify-center flex-shrink-0 mt-0.5 group-hover:bg-cyan-500/50 transition-colors">
                <span className="text-black text-xs">{index + 1}</span>
              </div>
              <p className="text-black text-sm leading-relaxed">{question}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </motion.div>
  );
}
