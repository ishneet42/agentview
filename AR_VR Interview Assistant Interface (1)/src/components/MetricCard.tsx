import { motion } from "motion/react";
import { LucideIcon } from "lucide-react";

interface MetricCardProps {
  icon: LucideIcon;
  label: string;
  value: string | number;
  color?: "green" | "yellow" | "red" | "cyan" | "blue";
  delay?: number;
}

const mirrorStyleMap = {
  green: {
    background: 'linear-gradient(135deg, rgba(34, 197, 94, 0.18), rgba(22, 163, 74, 0.1))',
    borderColor: 'rgba(74, 222, 128, 0.35)',
    boxShadow: '0 8px 32px 0 rgba(34, 197, 94, 0.4), inset 0 1px 0 rgba(134, 239, 172, 0.5)',
  },
  yellow: {
    background: 'linear-gradient(135deg, rgba(234, 179, 8, 0.18), rgba(202, 138, 4, 0.1))',
    borderColor: 'rgba(250, 204, 21, 0.35)',
    boxShadow: '0 8px 32px 0 rgba(234, 179, 8, 0.4), inset 0 1px 0 rgba(253, 224, 71, 0.5)',
  },
  red: {
    background: 'linear-gradient(135deg, rgba(239, 68, 68, 0.18), rgba(220, 38, 38, 0.1))',
    borderColor: 'rgba(248, 113, 113, 0.35)',
    boxShadow: '0 8px 32px 0 rgba(239, 68, 68, 0.4), inset 0 1px 0 rgba(252, 165, 165, 0.5)',
  },
  cyan: {
    background: 'linear-gradient(135deg, rgba(6, 182, 212, 0.18), rgba(8, 145, 178, 0.1))',
    borderColor: 'rgba(34, 211, 238, 0.35)',
    boxShadow: '0 8px 32px 0 rgba(6, 182, 212, 0.4), inset 0 1px 0 rgba(103, 232, 249, 0.5)',
  },
  blue: {
    background: 'linear-gradient(135deg, rgba(59, 130, 246, 0.18), rgba(37, 99, 235, 0.1))',
    borderColor: 'rgba(96, 165, 250, 0.35)',
    boxShadow: '0 8px 32px 0 rgba(59, 130, 246, 0.4), inset 0 1px 0 rgba(147, 197, 253, 0.5)',
  },
};

const reflectionOverlayMap = {
  green: {
    top: 'from-green-300/30',
    bottom: 'from-green-900/25',
  },
  yellow: {
    top: 'from-yellow-300/30',
    bottom: 'from-yellow-900/25',
  },
  red: {
    top: 'from-red-300/30',
    bottom: 'from-red-900/25',
  },
  cyan: {
    top: 'from-cyan-300/30',
    bottom: 'from-cyan-900/25',
  },
  blue: {
    top: 'from-blue-300/30',
    bottom: 'from-blue-900/25',
  },
};

const iconColorMap = {
  green: "text-green-400",
  yellow: "text-yellow-400",
  red: "text-red-400",
  cyan: "text-cyan-400",
  blue: "text-blue-400",
};

export function MetricCard({
  icon: Icon,
  label,
  value,
  color = "cyan",
  delay = 0,
}: MetricCardProps) {
  const mirrorStyle = mirrorStyleMap[color];
  const reflections = reflectionOverlayMap[color];

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, delay }}
      className="relative backdrop-blur-xl rounded-3xl p-6 w-full shadow-lg"
      style={{
        background: mirrorStyle.background,
        backdropFilter: 'blur(20px)',
        border: `1px solid ${mirrorStyle.borderColor}`,
        boxShadow: mirrorStyle.boxShadow,
      }}
    >
      {/* Color-specific mirror reflection effect */}
      <div className={`absolute inset-0 rounded-3xl bg-gradient-to-br ${reflections.top} to-transparent opacity-60`}></div>
      <div className={`absolute inset-0 rounded-3xl bg-gradient-to-t ${reflections.bottom} via-transparent to-white/10`}></div>
      
      <div className="relative flex flex-col items-center gap-3">
        <Icon className={`w-10 h-10 ${iconColorMap[color]}`} />
        <span className="text-black text-base">{label}</span>
        <span className={`text-4xl ${iconColorMap[color]}`}>{value}</span>
      </div>
    </motion.div>
  );
}
