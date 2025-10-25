import { TopBar } from "./components/TopBar";
import { MetricCard } from "./components/MetricCard";
import { SuggestionBox } from "./components/SuggestionBox";
import { NextQuestionsBox } from "./components/NextQuestionsBox";
import { MessageCircle, Pause, Activity, Gauge } from "lucide-react";
import { useHUDWebSocket } from "./hooks/useHUDWebSocket";

function App() {
  // Connect to backend HUD WebSocket
  const GATEWAY_URL = "wss://localhost:8000";
  const { data: hudData, isConnected, error } = useHUDWebSocket(`${GATEWAY_URL}/ws/hud`);

  // Use real-time data if available, fallback to mock data
  const metrics = [
    {
      icon: MessageCircle,
      label: "Fillers",
      value: hudData ? `${Math.round(hudData.trigger_rate_per_min)}/min` : "12/min",
      color: "red" as const
    },
    {
      icon: Pause,
      label: "Pauses",
      value: hudData ? `${Math.round(hudData.pause_ratio * 100)}%` : "23%",
      color: "blue" as const
    },
    {
      icon: Activity,
      label: "Tension",
      value: hudData ? `${Math.round(hudData.tension * 100)}%` : "45%",
      color: "yellow" as const
    },
    {
      icon: Gauge,
      label: "Pace",
      value: hudData ? `${Math.round(hudData.pace_wpm)} wpm` : "145 wpm",
      color: "green" as const
    },
  ];

  const suggestions = hudData?.suggestions && hudData.suggestions.length > 0
    ? hudData.suggestions
    : [
        "Slow down your speech slightly.",
        "Maintain softer tone when asking situational questions.",
        "Allow more time for candidate to respond.",
        "Consider asking follow-up questions about team dynamics.",
      ];

  const nextQuestions = hudData?.next_questions && hudData.next_questions.length > 0
    ? hudData.next_questions
    : [
        "Can you walk me through a recent team challenge?",
        "How did you resolve conflict with a coworker?",
        "Tell me about a time you had to adapt to significant changes.",
      ];

  return (
    <div className="min-h-screen w-full bg-transparent flex items-center justify-center p-8 relative overflow-hidden">
      {/* Connection Status Indicator */}
      <div className="absolute top-4 right-4 flex items-center gap-2 bg-black/40 backdrop-blur-md px-4 py-2 rounded-full">
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
        <span className="text-white text-sm font-medium">
          {isConnected ? 'Live Data' : error ? `Error: ${error}` : 'Connecting...'}
        </span>
      </div>

      {/* Main HUD Container */}
      <div className="relative w-full max-w-7xl aspect-video">
        {/* Top Bar */}
        <TopBar agentName="InterViewAR" candidateName="John Doe" />

        {/* Metrics Row */}
        <div className="grid grid-cols-4 gap-4 mt-6 px-8">
          {metrics.map((metric, index) => (
            <MetricCard
              key={metric.label}
              icon={metric.icon}
              label={metric.label}
              value={metric.value}
              color={metric.color}
              delay={index * 0.1}
            />
          ))}
        </div>

        {/* Bottom Section: Suggestions and Next Questions */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-8 px-8">
          <SuggestionBox suggestions={suggestions} />
          <NextQuestionsBox questions={nextQuestions} />
        </div>
      </div>
    </div>
  );
}

export default App;
