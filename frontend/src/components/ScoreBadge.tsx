import { getScoreColor } from "@/data/mockData";

interface ScoreBadgeProps {
  score: number;
  size?: "sm" | "md" | "lg";
  showPercent?: boolean;
}

export default function ScoreBadge({ score, size = "md", showPercent = true }: ScoreBadgeProps) {
  const colorClass = getScoreColor(score);
  const sizeClasses = {
    sm: "h-8 w-8 text-xs",
    md: "h-12 w-12 text-sm",
    lg: "h-20 w-20 text-xl",
  };

  const bgClass = {
    "score-excellent": "bg-score-excellent/15 text-score-excellent border-score-excellent/30",
    "score-good": "bg-score-good/15 text-score-good border-score-good/30",
    "score-moderate": "bg-score-moderate/15 text-score-moderate border-score-moderate/30",
    "score-poor": "bg-score-poor/15 text-score-poor border-score-poor/30",
  }[colorClass];

  return (
    <div
      className={`inline-flex items-center justify-center rounded-full border font-bold ${sizeClasses[size]} ${bgClass}`}
    >
      {score}{showPercent && "%"}
    </div>
  );
}

export function ScoreBar({ score, label }: { score: number; label: string }) {
  const colorClass = getScoreColor(score);
  const barColor = {
    "score-excellent": "bg-score-excellent",
    "score-good": "bg-score-good",
    "score-moderate": "bg-score-moderate",
    "score-poor": "bg-score-poor",
  }[colorClass];

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-foreground">{label}</span>
        <span className="font-bold text-foreground">{score}%</span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-secondary">
        <div
          className={`h-full rounded-full transition-all duration-700 ease-out ${barColor}`}
          style={{ width: `${score}%` }}
        />
      </div>
    </div>
  );
}

export function ReliabilityDot({ reliable }: { reliable: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div
        className={`h-3 w-3 rounded-full ${reliable ? "bg-score-excellent" : "bg-score-poor"}`}
      />
      <span className="text-sm text-muted-foreground">
        {reliable ? "Assured" : "Not Assured"}
      </span>
    </div>
  );
}
