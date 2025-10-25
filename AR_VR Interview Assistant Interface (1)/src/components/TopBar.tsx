import { Brain } from "lucide-react";

interface TopBarProps {
  agentName: string;
  candidateName: string;
}

export function TopBar({ agentName, candidateName }: TopBarProps) {
  return (
    <div className="flex justify-between items-center px-8 py-4">
      {/* Left: Agent Name */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-gradient-to-br from-cyan-400 to-violet-500 flex items-center justify-center shadow-lg shadow-cyan-500/50">
          <Brain className="w-5 h-5 text-white" />
        </div>
        <span className="text-cyan-400 tracking-wide">{agentName}</span>
      </div>

      {/* Right: Candidate Name */}
      <div className="flex items-center gap-2">
        <span className="text-black text-sm">Candidate:</span>
        <span className="text-black">{candidateName}</span>
      </div>
    </div>
  );
}
